#!/usr/bin/env python3
"""
scripts/orchestrator.py
Otak produksi jangka panjang RemenJawa:
1. Membaca antrean siap produksi dari Google Sheets tab 'Pipeline'.
2. Mencari referensi pakem lintas seluruh kategori di rag_knowledge/pakem_jawa_kb.json (RAG dinamis).
3. Memanggil Gemini dengan fallback multi-model untuk menyusun naskah & scene_plan Blender.
4. Menyusun aset visual dinamis dari pustaka assets_library/ (atau fallback netral jika belum tersedia).
5. Menghasilkan narasi TTS (.wav) + musik gamelan Slendro (-14 LUFS).
6. Menjalankan Blender Headless untuk merender Horizontal (16:9) & Vertical (9:16).
7. Mengunggah hasil ke Google Drive & memperbarui status Google Sheets.
"""

import asyncio
import base64
import json
import os
import requests
import shutil
import subprocess
import sys
from pathlib import Path

import edge_tts
import gspread
from google import genai
from google.genai import types
from google.oauth2.service_account import Credentials
from googleapiclient.discovery import build
from googleapiclient.http import MediaFileUpload

sys.path.insert(0, str(Path(__file__).resolve().parent))
from audio_wayang_mixer import build_wayang_audio  # noqa: E402

ROOT_DIR = Path(__file__).resolve().parent.parent
RAG_KB_PATH = ROOT_DIR / "rag_knowledge" / "pakem_jawa_kb.json"
ASSETS_LIBRARY_DIR = ROOT_DIR / "assets_library"
BLENDER_SCRIPT = ROOT_DIR / "blender_engine" / "render_wayang_scene.py"
WORK_DIR = ROOT_DIR / "build_wayang"

SUPPORTED_ASSET_EXTS = {".svg", ".png", ".jpg", ".jpeg", ".glb", ".gltf", ".blend"}

CANDIDATE_MODELS = [
    "gemini-3.5-flash-lite",
    "gemini-3.1-flash-lite",
    "gemini-3.8-flash",
    "gemini-3.6-flash",
    "gemini-3-flash",
    "gemini-4-hydrogen",
]


def get_google_clients():
    creds_json = os.environ.get("GOOGLE_CREDENTIALS_JSON", "").strip()
    if not creds_json:
        raise RuntimeError("Secret GOOGLE_CREDENTIALS_JSON belum diatur di GitHub Secrets.")
    info = json.loads(creds_json)
    scopes = [
        "https://www.googleapis.com/auth/spreadsheets",
        "https://www.googleapis.com/auth/drive",
    ]
    creds = Credentials.from_service_account_info(info, scopes=scopes)
    gc = gspread.authorize(creds)
    drive = build("drive", "v3", credentials=creds)
    return gc, drive


def retrieve_rag_context(topic: str, primary_character: str = "") -> str:
    """Mencari referensi pakem secara dinamis dari SELURUH kategori di pakem_jawa_kb.json."""
    if not RAG_KB_PATH.exists():
        return "{}"

    kb = json.loads(RAG_KB_PATH.read_text(encoding="utf-8"))
    search_text = f"{topic} {primary_character}".lower()
    matched = {"tradition": kb.get("metadata", {}).get("tradition", "Pedalangan Jawa")}

    for category, section in kb.items():
        if category == "metadata" or not isinstance(section, dict):
            continue
        for key, val in section.items():
            if not isinstance(val, dict):
                continue
            aliases = [key.lower()] + [str(n).lower() for n in val.get("nama_lain", [])]
            if any(alias and alias in search_text for alias in aliases):
                matched[f"{category}.{key}"] = val

    # Jika tidak ada nama yang cocok secara spesifik, kirim daftar kunci kategori yang tersedia
    if len(matched) == 1:
        matched["kategori_tersedia"] = {
            cat: list(sec.keys())
            for cat, sec in kb.items()
            if cat != "metadata" and isinstance(sec, dict)
        }
    return json.dumps(matched, ensure_ascii=False, indent=2)


def generate_wayang_script(
    client: genai.Client,
    ep_id: str,
    topic: str,
    primary_character: str,
    rag_context: str,
) -> dict:
    """Memanggil Gemini dengan fallback multi-model untuk naskah, metadata, dan rencana adegan."""
    prompt = f"""
Kamu adalah penulis naskah dokumenter budaya & sutradara visual pewayangan Jawa untuk channel YouTube & Instagram RemenJawa.
Buat naskah orisinal yang mendalam, hangat, dan mudah dipahami audiens modern berdasarkan referensi pakem berikut:

REFERENSI PAKEM (RAG):
{rag_context}

EPISODE ID: {ep_id}
TOPIK / LAKON: {topic}
TOKOH UTAMA: {primary_character or "Sesuai topik"}

ATURAN MONETISASI & KUALITAS:
- Sertakan analisis nilai filosofi (sanepa), psikologi karakter, dan pelajaran hidup modern agar 100% lolos kebijakan konten orisinal YouTube & Instagram.
- Gunakan Bahasa Indonesia yang berwibawa dan hangat, diselingi istilah/petuah Jawa autentik beserta artinya.
- Buat 1 naskah video panjang/utama (durasi ~60-90 detik untuk batch awal) dan 1 naskah pendek (YouTube Shorts / Reels ~25-35 detik).

Keluarkan HANYA JSON valid dengan struktur persis berikut:
{{
  "episode_id": "{ep_id}",
  "primary_character": "{primary_character}",
  "long": {{
    "title": "Judul YouTube menarik maksimal 70 karakter",
    "description": "Deskripsi lengkap dengan ringkasan filosofi dan tagar relevan",
    "tags": ["wayang kulit", "filosofi jawa", "remenjawa"],
    "narration_text": "Teks narasi utuh dengan tanda baca alami untuk jeda suara.",
    "scenes": [
      {{
        "scene_id": "01",
        "asset_hint": "nama_tokoh_atau_objek_tanpa_spasi",
        "lighting": "blencong_hangat",
        "camera_motion": "slow_zoom_in",
        "narration_beat": "Ringkasan adegan singkat"
      }}
    ]
  }},
  "short": {{
    "title": "Judul YouTube Shorts / Reels #Shorts",
    "narration_text": "Teks narasi padat 25-35 detik."
  }}
}}
"""
    last_error = None
    for model_name in CANDIDATE_MODELS:
        try:
            print(f"Mencoba model Gemini: {model_name}")
            resp = client.models.generate_content(
                model=model_name,
                contents=prompt,
                config=types.GenerateContentConfig(response_mime_type="application/json"),
            )
            return json.loads(resp.text)
        except Exception as e:
            print(f"Model {model_name} gagal ({e}), mencoba model cadangan...")
            last_error = e

    raise RuntimeError(f"Semua model Gemini gagal: {last_error}")


async def synthesize_tts_mp3(text: str, mp3_path: Path, voice: str = "id-ID-ArdiNeural"):
    communicate = edge_tts.Communicate(text, voice=voice, rate="-4%", pitch="-3Hz")
    await communicate.save(str(mp3_path))


def mp3_to_wav(mp3_path: Path, wav_path: Path):
    subprocess.run(
        ["ffmpeg", "-y", "-i", str(mp3_path), "-ar", "44100", "-ac", "1", str(wav_path)],
        check=True,
    )


def prepare_episode_assets(assets_dir: Path, script_data: dict, primary_character: str):
    """
    Mengumpulkan aset dinamis dari pustaka jangka panjang assets_library/ (semua subfolder)
    berdasarkan Tokoh_Utama dan scene_plan dari Gemini.
    """
    assets_dir.mkdir(parents=True, exist_ok=True)
    keywords = set()
    if primary_character:
        for part in primary_character.lower().replace(",", " ").split():
            keywords.add(part.strip())

    for scene in script_data.get("long", {}).get("scenes", []):
        hint = str(scene.get("asset_hint", "")).lower().strip()
        if hint:
            keywords.add(hint)

    matched_files = []
    if ASSETS_LIBRARY_DIR.exists():
        for f in sorted(ASSETS_LIBRARY_DIR.rglob("*")):
            if f.is_file() and f.suffix.lower() in SUPPORTED_ASSET_EXTS:
                stem_lower = f.stem.lower()
                if not keywords or any(k in stem_lower for k in keywords):
                    matched_files.append(f)

    # Salin semua aset yang cocok ke folder build episode
    for idx, src in enumerate(matched_files, start=1):
        dst = assets_dir / f"{idx:02d}_{src.name}"
        shutil.copy2(src, dst)

    # Jika pustaka assets_library belum memiliki aset yang cocok, buat placeholder SVG netral
    # agar render Blender tetap berjalan tanpa gagal.
    if not any(assets_dir.iterdir()):
        placeholder = assets_dir / "01_placeholder_siluet.svg"
        svg_content = """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 200 320">
  <path d="M100 10 C135 75, 175 150, 180 255 L145 285 L55 285 L20 255 C25 150, 65 75, 100 10 Z"
        fill="#d4af37" stroke="#8a6d1b" stroke-width="4"/>
  <rect x="85" y="285" width="30" height="25" fill="#8a6d1b"/>
</svg>"""
        placeholder.write_text(svg_content, encoding="utf-8")
        print("Catatan: Belum ada aset cocok di assets_library/, memakai placeholder sementara.")
    else:
        print(f"Berhasil memuat {len(matched_files)} aset dinamis dari assets_library/.")


def ensure_drive_folder(drive, parent_id: str, folder_name: str) -> str:
    query = (
        f"'{parent_id}' in parents and name = '{folder_name}' "
        "and mimeType = 'application/vnd.google-apps.folder' and trashed = false"
    )
    res = drive.files().list(q=query, fields="files(id, name)").execute()
    files = res.get("files", [])
    if files:
        return files[0]["id"]
    meta = {
        "name": folder_name,
        "mimeType": "application/vnd.google-apps.folder",
        "parents": [parent_id],
    }
    created = drive.files().create(body=meta, fields="id").execute()
    return created["id"]


def upload_to_drive(drive, folder_id: str, local_path: Path, mime_type: str, subfolder_name: str = ""):
    webhook_url = os.environ.get("GDRIVE_UPLOAD_WEBHOOK_URL", "").strip()
    if webhook_url:
        payload = {
            "folder_id": os.environ.get("GOOGLE_DRIVE_FOLDER_ID", "").strip(),
            "subfolder_name": subfolder_name,
            "file_name": local_path.name,
            "mime_type": mime_type,
            "file_base64": base64.b64encode(local_path.read_bytes()).decode("utf-8"),
        }
        resp = requests.post(webhook_url, json=payload, timeout=600)
        resp.raise_for_status()
        result = resp.json()
        if result.get("status") != "ok":
            raise RuntimeError(f"Upload via Apps Script gagal: {result}")
        print(f"Berhasil unggah via Apps Script: {local_path.name} -> {result.get('url')}")
        return

    meta = {"name": local_path.name, "parents": [folder_id]}
    media = MediaFileUpload(str(local_path), mimetype=mime_type, resumable=True)
    drive.files().create(body=meta, media_body=media, fields="id").execute()


def main():
    sheet_id = os.environ.get("GOOGLE_SHEET_ID", "").strip()
    drive_root_id = os.environ.get("GOOGLE_DRIVE_FOLDER_ID", "").strip()
    gemini_key = os.environ.get("GEMINI_API_KEY", "").strip()
    tab_name = os.environ.get("WAYANG_SHEET_TAB", "Pipeline").strip()

    if not all([sheet_id, drive_root_id, gemini_key]):
        raise RuntimeError("Pastikan GOOGLE_SHEET_ID, GOOGLE_DRIVE_FOLDER_ID, dan GEMINI_API_KEY sudah terisi.")

    gc, drive = get_google_clients()
    sh = gc.open_by_key(sheet_id)
    try:
        ws = sh.worksheet(tab_name)
    except gspread.WorksheetNotFound:
        ws = sh.sheet1

    records = ws.get_all_records()
    headers = ws.row_values(1)
    status_col = headers.index("Status_Gate") + 1 if "Status_Gate" in headers else None

    target_row_idx = None
    target_row = None
    for idx, row in enumerate(records, start=2):
        st = str(row.get("Status_Gate", "")).strip().upper()
        if st in {"", "IDEA", "READY_TO_RENDER", "DRAFT"}:
            target_row_idx = idx
            target_row = row
            break

    if not target_row:
        print("Tidak ada baris antrean baru di Google Sheets.")
        return

    ep_id = str(target_row.get("ID_Konten") or f"WAY-{target_row_idx:03d}").strip()
    topic = str(target_row.get("Topik_Masalah") or "").strip()
    primary_character = str(target_row.get("Tokoh_Utama") or "").strip()
    print(f"Memproses Episode {ep_id} | Tokoh: {primary_character} | Topik: {topic}")

    ep_dir = WORK_DIR / ep_id
    assets_dir = ep_dir / "assets"

    # 1. RAG dinamis + Generate Naskah & Scene Plan
    rag_ctx = retrieve_rag_context(topic, primary_character)
    gemini_client = genai.Client(api_key=gemini_key)
    script_data = generate_wayang_script(gemini_client, ep_id, topic, primary_character, rag_ctx)

    ep_dir.mkdir(parents=True, exist_ok=True)
    script_json_path = ep_dir / f"scripts_{ep_id}.json"
    script_json_path.write_text(json.dumps(script_data, ensure_ascii=False, indent=2), encoding="utf-8")

    # 2. Kumpulkan aset dinamis dari assets_library/
    prepare_episode_assets(assets_dir, script_data, primary_character)

    # 3. Render Video Utama (Horizontal 16:9) & Short (Vertical 9:16) via Blender Headless
    blender_bin = os.environ.get("BLENDER_BIN", "blender")
    ep_drive_id = ensure_drive_folder(drive, drive_root_id, ep_id)
    upload_to_drive(drive, ep_drive_id, script_json_path, "application/json", subfolder_name=ep_id)

    for variant, orient in [("L", "horizontal"), ("S1", "vertical")]:
        node = script_data["long"] if variant == "L" else script_data["short"]
        nar_text = node["narration_text"]

        raw_mp3 = ep_dir / f"{ep_id}-{variant}_raw.mp3"
        raw_wav = ep_dir / f"{ep_id}-{variant}_raw.wav"
        mix_wav = ep_dir / f"{ep_id}-{variant}_mix.wav"
        out_mp4 = ep_dir / f"{ep_id}-{variant}.mp4"

        asyncio.run(synthesize_tts_mp3(nar_text, raw_mp3))
        mp3_to_wav(raw_mp3, raw_wav)
        build_wayang_audio(raw_wav, mix_wav)

        cmd = [
            blender_bin,
            "-b",
            "-P",
            str(BLENDER_SCRIPT),
            "--",
            "--timeline",
            str(script_json_path),
            "--timestamps",
            str(script_json_path),
            "--audio",
            str(mix_wav),
            "--assets-dir",
            str(assets_dir),
            "--format",
            orient,
            "--output",
            str(out_mp4),
        ]
        subprocess.run(cmd, check=True)
        upload_to_drive(drive, ep_drive_id, out_mp4, "video/mp4", subfolder_name=ep_id)

    if status_col:
        ws.update_cell(target_row_idx, status_col, "VIDEO_READY")
    print(f"Selesai merender dan mengunggah {ep_id} ke Google Drive!")


if __name__ == "__main__":
    main()

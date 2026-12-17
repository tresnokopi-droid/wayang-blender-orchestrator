#!/usr/bin/env python3
"""
scripts/orchestrator.py
Otak produksi otomatis RemenJawa:
1. Membaca baris berstatus siap produksi dari tab Google Sheets 'Wayang' (atau 'Pipeline').
2. Menyuntikkan konteks pakem & sanepa Jawa dari rag_knowledge/pakem_jawa_kb.json (RAG).
3. Memanggil Gemini untuk menyusun naskah & metadata YouTube orisinal.
4. Menghasilkan narasi TTS (.wav) + musik gamelan Slendro bebas hak cipta (-14 LUFS).
5. Menjalankan Blender Headless untuk merender animasi wayang 2.5D/3D + lampu blencong.
6. Mengunggah semua hasil (MP4, naskah JSON, metadata) ke Google Drive & memperbarui status Sheet.
"""

import asyncio
import json
import os
import re
import subprocess
import sys
from datetime import datetime, timezone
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
BLENDER_SCRIPT = ROOT_DIR / "blender_engine" / "render_wayang_scene.py"
WORK_DIR = ROOT_DIR / "build_wayang"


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


def retrieve_rag_context(topic: str) -> str:
    """Mencari referensi pakem tokoh & falsafah Jawa yang cocok dengan topik episode."""
    if not RAG_KB_PATH.exists():
        return "{}"
    kb = json.loads(RAG_KB_PATH.read_text(encoding="utf-8"))
    topic_lower = topic.lower()
    matched = {"tradition": kb.get("metadata", {}).get("tradition", "Pedalangan Jawa")}

    for category in ("punakawan", "konsep_falsafah"):
        section = kb.get(category, {})
        for key, val in section.items():
            names = [key] + [n.lower() for n in val.get("nama_lain", [])]
            if any(n in topic_lower for n in names):
                matched[key] = val

    # Jika belum ada kata kunci spesifik yang cocok, kirim ringkasan Punakawan
    if len(matched) == 1:
        matched["punakawan_ringkas"] = kb.get("punakawan", {})
    return json.dumps(matched, ensure_ascii=False, indent=2)


def generate_wayang_script(client: genai.Client, ep_id: str, topic: str, rag_context: str) -> dict:
    """Memanggil Gemini untuk menghasilkan naskah edukasi filosofi wayang + metadata YouTube."""
    prompt = f"""
Kamu adalah penulis naskah dokumenter budaya & filosofi pewayangan Jawa untuk channel YouTube RemenJawa.
Buat naskah orisinal yang mendalam, hangat, dan mudah dipahami audiens modern berdasarkan referensi pakem berikut:

REFERENSI PAKEM (RAG):
{rag_context}

EPISODE ID: {ep_id}
TOPIK / LAKON: {topic}

ATURAN MONETISASI & KUALITAS:
- JANGAN sekadar mendongeng ulang; sertakan analisis nilai filosofi (sanepa), psikologi karakter, dan pelajaran hidup modern agar 100% lolos kebijakan konten orisinal YouTube.
- Gunakan Bahasa Indonesia yang berwibawa dan hangat, diselingi istilah/petuah Jawa autentik beserta artinya.
- Buat 1 naskah video panjang/utama (durasi ~60-90 detik untuk batch awal agar render Blender cepat) dan 1 naskah YouTube Short (~25-35 detik).

Keluarkan HANYA JSON valid dengan struktur persis berikut:
{{
  "episode_id": "{ep_id}",
  "long": {{
    "title": "Judul YouTube menarik maksimal 70 karakter",
    "description": "Deskripsi YouTube lengkap dengan ringkasan filosofi dan tagar relevan",
    "tags": ["wayang kulit", "filosofi jawa", "punakawan", "remenjawa"],
    "narration_text": "Teks narasi utuh yang dibacakan narator dengan tanda baca alami untuk jeda suara.",
    "svg_theme": "gunungan_atau_tokoh"
  }},
  "short": {{
    "title": "Judul YouTube Shorts #Shorts",
    "narration_text": "Teks narasi padat 25-35 detik untuk YouTube Shorts."
  }}
}}
"""
    resp = client.models.generate_content(
        model="gemini-2.5-flash",
        contents=prompt,
        config=types.GenerateContentConfig(response_mime_type="application/json"),
    )
    return json.loads(resp.text)


async def synthesize_tts_mp3(text: str, mp3_path: Path, voice: str = "id-ID-ArdiNeural"):
    communicate = edge_tts.Communicate(text, voice=voice, rate="-4%", pitch="-3Hz")
    await communicate.save(str(mp3_path))


def mp3_to_wav(mp3_path: Path, wav_path: Path):
    subprocess.run(
        ["ffmpeg", "-y", "-i", str(mp3_path), "-ar", "44100", "-ac", "1", str(wav_path)],
        check=True,
    )


def generate_default_gunungan_svg(svg_path: Path):
    """Membuat file SVG siluet Gunungan (Kayon) jika belum ada aset khusus di episode."""
    svg_content = """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 200 320">
  <path d="M100 10 C135 75, 175 150, 180 255 L145 285 L55 285 L20 255 C25 150, 65 75, 100 10 Z"
        fill="#d4af37" stroke="#8a6d1b" stroke-width="4"/>
  <rect x="85" y="285" width="30" height="25" fill="#8a6d1b"/>
</svg>"""
    svg_path.parent.mkdir(parents=True, exist_ok=True)
    svg_path.write_text(svg_content, encoding="utf-8")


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


def upload_to_drive(drive, folder_id: str, local_path: Path, mime_type: str):
    meta = {"name": local_path.name, "parents": [folder_id]}
    media = MediaFileUpload(str(local_path), mimetype=mime_type, resumable=True)
    drive.files().create(body=meta, media_body=media, fields="id").execute()


def main():
    sheet_id = os.environ.get("GOOGLE_SHEET_ID", "").strip()
    drive_root_id = os.environ.get("GOOGLE_DRIVE_FOLDER_ID", "").strip()
    gemini_key = os.environ.get("GEMINI_API_KEY", "").strip()
    tab_name = os.environ.get("WAYANG_SHEET_TAB", "Wayang").strip()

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

    ep_id = str(target_row.get("ID_Konten") or f"WYG-{target_row_idx:03d}").strip()
    topic = str(target_row.get("Topik_Masalah") or "Filosofi Punakawan Semar dan Petruk").strip()
    print(f"Memproses Episode {ep_id}: {topic}")

    ep_dir = WORK_DIR / ep_id
    assets_dir = ep_dir / "assets"
    assets_dir.mkdir(parents=True, exist_ok=True)

    # 1. RAG + Generate Naskah
    rag_ctx = retrieve_rag_context(topic)
    gemini_client = genai.Client(api_key=gemini_key)
    script_data = generate_wayang_script(gemini_client, ep_id, topic, rag_ctx)

    script_json_path = ep_dir / f"scripts_{ep_id}.json"
    script_json_path.write_text(json.dumps(script_data, ensure_ascii=False, indent=2), encoding="utf-8")

    # 2. Siapkan aset SVG default jika belum ada SVG/PNG
    generate_default_gunungan_svg(assets_dir / "01_gunungan.svg")

    # 3. Render Video Utama (Horizontal 16:9) & Short (Vertical 9:16) via Blender Headless
    blender_bin = os.environ.get("BLENDER_BIN", "blender")
    ep_drive_id = ensure_drive_folder(drive, drive_root_id, ep_id)
    upload_to_drive(drive, ep_drive_id, script_json_path, "application/json")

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
        upload_to_drive(drive, ep_drive_id, out_mp4, "video/mp4")

    if status_col:
        ws.update_cell(target_row_idx, status_col, "VIDEO_READY")
    print(f"Selesai merender dan mengunggah {ep_id} ke Google Drive!")


if __name__ == "__main__":
    main()

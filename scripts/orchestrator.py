#!/usr/bin/env python3
"""
scripts/orchestrator.py
Otak produksi RemenJawa (versi terpadu):
1. Antrean dari Google Sheet tab 'Pipeline' (atau dari GitHub Issue lewat enqueue_issue.py).
2. RAG pakem + Gemini -> naskah, rencana adegan (visual_type: wayang3d | image | clip | title).
3. Suara: edge-tts + gamelan Slendro (-14 LUFS).
4. Aset: perpustakaan (hero/clips dari Gemini app / Veo) + Kaggle GPU (SDXL-Turbo, LTX-Video) opsional.
5. 3D: Blender CPU headless, durasi pendek (cadangan kartu judul bila gagal).
6. Perakitan: Remotion + FFmpeg (cadangan: klip 3D Blender murni).
7. Unggah ke Drive, perbarui Sheet, komentar ke GitHub Issue.
"""

import asyncio
import base64
import json
import os
import shutil
import subprocess
import sys
import traceback
from pathlib import Path

import edge_tts
import gspread
import requests
from google import genai
from google.genai import types
from google.oauth2.service_account import Credentials
from googleapiclient.discovery import build
from googleapiclient.http import MediaFileUpload

sys.path.insert(0, str(Path(__file__).resolve().parent))
from assemble import assemble_variant, make_thumbnail  # noqa: E402
from audio_wayang_mixer import build_wayang_audio  # noqa: E402
from gh_issue import comment as issue_comment  # noqa: E402
from kaggle_runner import plan_asset_jobs, run_kaggle_job  # noqa: E402

ROOT_DIR = Path(__file__).resolve().parent.parent
RAG_KB_PATH = ROOT_DIR / "rag_knowledge" / "pakem_jawa_kb.json"
ASSETS_LIBRARY_DIR = ROOT_DIR / "assets_library"
HERO_DIR = ASSETS_LIBRARY_DIR / "hero"
CLIPS_DIR = ASSETS_LIBRARY_DIR / "clips"
BLENDER_SCRIPT = ROOT_DIR / "blender_engine" / "render_wayang_scene.py"
WORK_DIR = ROOT_DIR / "build_wayang"

STATE = {}
MAX_IMAGES = int(os.environ.get("MAX_IMAGES", "6"))
MAX_CLIPS = int(os.environ.get("MAX_CLIPS", "2"))
VALID_VISUALS = {"wayang3d", "image", "clip", "title"}
SUPPORTED_ASSET_EXTS = {".svg", ".png", ".jpg", ".jpeg", ".glb", ".gltf", ".blend"}

DEFAULT_MODELS = [
    "gemini-3.5-flash-lite",
    "gemini-3.1-flash-lite",
    "gemini-3.8-flash",
    "gemini-3.6-flash",
    "gemini-3-flash",
    "gemini-4-hydrogen",
]
# Ganti lewat Secret/Variable GEMINI_MODELS (dipisah koma) bila nama model berubah
CANDIDATE_MODELS = [m.strip() for m in os.environ.get("GEMINI_MODELS", "").split(",") if m.strip()] or DEFAULT_MODELS


# ----------------------------------------------------------------------------- Google / Sheet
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
    return gspread.authorize(creds), build("drive", "v3", credentials=creds)


def set_cell(ws, headers, row_idx, name, value):
    """Tulis ke kolom berdasarkan nama header; diam bila kolom tidak ada."""
    if name in headers:
        ws.update_cell(row_idx, headers.index(name) + 1, value)


# ----------------------------------------------------------------------------- RAG + Gemini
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

    if len(matched) == 1:
        matched["kategori_tersedia"] = {
            cat: list(sec.keys())
            for cat, sec in kb.items()
            if cat != "metadata" and isinstance(sec, dict)
        }
    return json.dumps(matched, ensure_ascii=False, indent=2)


def generate_wayang_script(client, ep_id, topic, primary_character, rag_context) -> dict:
    prompt = f"""
Kamu adalah penulis naskah dokumenter budaya & sutradara visual pewayangan Jawa untuk channel YouTube & Instagram RemenJawa.
Buat naskah orisinal yang mendalam, hangat, dan mudah dipahami audiens modern berdasarkan referensi pakem berikut.
Jangan menambah fakta pakem di luar referensi; bila tidak yakin, nyatakan secara umum.

REFERENSI PAKEM (RAG):
{rag_context}

EPISODE ID: {ep_id}
TOPIK / LAKON: {topic}
TOKOH UTAMA: {primary_character or "Sesuai topik"}

ATURAN KUALITAS:
- Sertakan analisis nilai filosofi (sanepa), psikologi karakter, dan pelajaran hidup modern.
- Bahasa Indonesia yang berwibawa dan hangat, diselingi petuah Jawa autentik beserta artinya.
- 1 naskah utama (~60-90 detik) dan 1 naskah pendek (Shorts/Reels ~25-35 detik).

ATURAN ADEGAN (naskah utama, 6 sampai 10 adegan):
- visual_type salah satu: "wayang3d" (panggung 3D, default), "image" (ilustrasi statis), "clip" (klip gerak AI), "title".
- Maksimum {MAX_CLIPS} adegan "clip" (hanya momen kunci) dan {MAX_IMAGES} adegan "image"; sisanya "wayang3d".
- Untuk "image"/"clip" isi visual_prompt dalam Bahasa Inggris (deskripsi visual singkat, tanpa teks di gambar).
- caption: teks layar maksimal 8 kata.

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
        "visual_type": "wayang3d",
        "asset_hint": "nama_tokoh_atau_objek_tanpa_spasi",
        "visual_prompt": "",
        "caption": "teks layar singkat",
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


def normalize_script(data: dict, ep_id: str) -> dict:
    """Pastikan skema aman dan batasi jumlah adegan image/clip demi kuota gratis."""
    long_ = data.setdefault("long", {})
    long_.setdefault("title", ep_id)
    long_.setdefault("narration_text", "")
    data.setdefault("short", {"title": long_["title"], "narration_text": long_["narration_text"][:400]})
    scenes = long_.get("scenes") or [{"scene_id": "01", "visual_type": "wayang3d"}]
    images = clips = 0
    for i, sc in enumerate(scenes, start=1):
        sc["scene_id"] = str(sc.get("scene_id") or f"{i:02d}")
        vt = str(sc.get("visual_type", "wayang3d")).lower()
        if vt not in VALID_VISUALS:
            vt = "wayang3d"
        if vt in {"image", "clip"} and not str(sc.get("visual_prompt", "")).strip():
            vt = "wayang3d"
        if vt == "clip":
            clips += 1
            if clips > MAX_CLIPS:
                vt = "image" if images < MAX_IMAGES else "wayang3d"
        if vt == "image":
            images += 1
            if images > MAX_IMAGES:
                vt = "wayang3d"
        sc["visual_type"] = vt
    long_["scenes"] = scenes
    return data


# ----------------------------------------------------------------------------- Suara
async def synthesize_tts_mp3(text: str, mp3_path: Path, voice: str = "id-ID-ArdiNeural"):
    communicate = edge_tts.Communicate(text, voice=voice, rate="-4%", pitch="-3Hz")
    await communicate.save(str(mp3_path))


def mp3_to_wav(mp3_path: Path, wav_path: Path):
    subprocess.run(
        ["ffmpeg", "-y", "-i", str(mp3_path), "-ar", "44100", "-ac", "1", str(wav_path)],
        check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )


# ----------------------------------------------------------------------------- Aset
def prepare_episode_assets(assets_dir: Path, script_data: dict, primary_character: str):
    """Kumpulkan aset siluet (SVG/PNG/GLB) untuk Blender dari assets_library/ (kecuali hero/clips)."""
    assets_dir.mkdir(parents=True, exist_ok=True)
    keywords = set()
    if primary_character:
        for part in primary_character.lower().replace(",", " ").split():
            keywords.add(part.strip())
    for scene in script_data.get("long", {}).get("scenes", []):
        hint = str(scene.get("asset_hint", "")).lower().strip()
        if hint:
            keywords.add(hint)

    matched = []
    if ASSETS_LIBRARY_DIR.exists():
        for f in sorted(ASSETS_LIBRARY_DIR.rglob("*")):
            if HERO_DIR in f.parents or CLIPS_DIR in f.parents:
                continue
            if f.is_file() and f.suffix.lower() in SUPPORTED_ASSET_EXTS:
                if not keywords or any(k in f.stem.lower() for k in keywords):
                    matched.append(f)
    for idx, src in enumerate(matched, start=1):
        shutil.copy2(src, assets_dir / f"{idx:02d}_{src.name}")

    if not any(assets_dir.iterdir()):
        (assets_dir / "01_placeholder_siluet.svg").write_text(
            """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 200 320">
  <path d="M100 10 C135 75, 175 150, 180 255 L145 285 L55 285 L20 255 C25 150, 65 75, 100 10 Z"
        fill="#d4af37" stroke="#8a6d1b" stroke-width="4"/>
  <rect x="85" y="285" width="30" height="25" fill="#8a6d1b"/>
</svg>""", encoding="utf-8")
        print("Catatan: belum ada aset siluet cocok; memakai placeholder.")
    else:
        print(f"Memuat {len(matched)} aset siluet dari assets_library/.")


def has_hero(hint: str) -> bool:
    from assemble import IMAGE_EXTS, find_by_hint
    return find_by_hint(HERO_DIR, hint, IMAGE_EXTS) is not None


def render_blender_base(script_json: Path, wav: Path, assets_dir: Path, orient: str, out_mp4: Path):
    """Render 3D pendek (CPU). Gagal -> None agar perakitan memakai sumber lain."""
    if os.environ.get("SKIP_BLENDER", "").strip() in {"1", "true", "yes"}:
        return None
    cmd = [
        os.environ.get("BLENDER_BIN", "blender"), "-b", "-P", str(BLENDER_SCRIPT), "--",
        "--timeline", str(script_json), "--timestamps", str(script_json),
        "--audio", str(wav), "--assets-dir", str(assets_dir),
        "--format", orient, "--output", str(out_mp4),
    ]
    try:
        subprocess.run(cmd, check=True)
        return out_mp4 if out_mp4.exists() else None
    except Exception as e:
        print(f"Peringatan: render Blender gagal ({e}); lanjut tanpa klip 3D.")
        return None


# ----------------------------------------------------------------------------- Drive
def ensure_drive_folder(drive, parent_id: str, folder_name: str) -> str:
    query = (
        f"'{parent_id}' in parents and name = '{folder_name}' "
        "and mimeType = 'application/vnd.google-apps.folder' and trashed = false"
    )
    files = drive.files().list(q=query, fields="files(id, name)").execute().get("files", [])
    if files:
        return files[0]["id"]
    meta = {"name": folder_name, "mimeType": "application/vnd.google-apps.folder", "parents": [parent_id]}
    return drive.files().create(body=meta, fields="id").execute()["id"]


def upload_to_drive(drive, folder_id: str, local_path: Path, mime_type: str, subfolder_name: str = ""):
    """Unggah via Apps Script webhook bila ada (menghindari kuota service account). Kembalikan URL."""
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
        return result.get("url")

    meta = {"name": local_path.name, "parents": [folder_id]}
    media = MediaFileUpload(str(local_path), mimetype=mime_type, resumable=True)
    created = drive.files().create(body=meta, media_body=media, fields="id,webViewLink").execute()
    return created.get("webViewLink")


# ----------------------------------------------------------------------------- Utama
def pick_target_row(records):
    for idx, row in enumerate(records, start=2):
        st = str(row.get("Status_Gate", "")).strip().upper()
        has_topic = bool(str(row.get("Topik_Masalah", "")).strip())
        if has_topic and st in {"", "IDEA", "READY_TO_RENDER", "DRAFT"}:
            return idx, row
    return None, None


# ----------------------------------------------------------------------------- Utama
APPROVED_VALUES = {"ACC", "DISETUJUI", "APPROVED", "YES", "YA"}


def pick_target_row(records):
    """Pilih baris antrean berdasarkan Status_Gate dan Human_ACC."""
    for idx, row in enumerate(records, start=2):
        has_topic = bool(str(row.get("Topik_Masalah", "")).strip())
        if not has_topic:
            continue

        st = str(row.get("Status_Gate", "")).strip().upper()
        acc = str(row.get("Human_ACC", "")).strip().upper()

        # 1. Mode riset & storyboard saja (butuh Human_ACC = Disetujui/ACC)
        if st in {"GATE_01_INIT", "GATE_02_RESEARCH"} and acc in APPROVED_VALUES:
            return idx, row, "RESEARCH_ONLY"

        # 2. Mode render penuh (lama & baru)
        if st in {"", "IDEA", "DRAFT", "READY_TO_RENDER", "GATE_05_RENDER"}:
            if st == "GATE_05_RENDER" and acc not in APPROVED_VALUES:
                continue
            return idx, row, "FULL_RENDER"

    return None, None, None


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
    row_idx, row, mode = pick_target_row(records)
    if not row:
        print("Tidak ada baris antrean baru di Google Sheets.")
        return

    ep_id = str(row.get("ID_Konten") or f"WAY-{row_idx:03d}").strip()
    topic = str(row.get("Topik_Masalah") or "").strip()
    character = str(row.get("Tokoh_Utama") or "").strip()
    issue_no = str(row.get("Issue_No") or "").strip()
    print(f"Memproses Episode {ep_id} [{mode}] | Tokoh: {character} | Topik: {topic}")

    STATE.update(ws=ws, headers=headers, row=row_idx, issue=issue_no, ep=ep_id)
    set_cell(ws, headers, row_idx, "Status_Gate", "RESEARCHING" if mode == "RESEARCH_ONLY" else "RENDERING")
    set_cell(ws, headers, row_idx, "Error", "")
    issue_comment(issue_no, f"Mulai memproses **{ep_id}** (mode: `{mode}`).")

    ep_dir = WORK_DIR / ep_id
    assets_dir = ep_dir / "assets"
    ep_dir.mkdir(parents=True, exist_ok=True)

    # 1. RAG + naskah + rencana adegan (storyboard)
    rag_ctx = retrieve_rag_context(topic, character)
    client = genai.Client(api_key=gemini_key)
    script_data = normalize_script(generate_wayang_script(client, ep_id, topic, character, rag_ctx), ep_id)
    script_json = ep_dir / f"scripts_{ep_id}.json"
    script_json.write_text(json.dumps(script_data, ensure_ascii=False, indent=2), encoding="utf-8")

    ep_drive_id = ensure_drive_folder(drive, drive_root_id, ep_id)
    script_url = upload_to_drive(drive, ep_drive_id, script_json, "application/json", subfolder_name=ep_id)
    set_cell(ws, headers, row_idx, "Link_Storyboard_JSON", script_url or "")

    # Berhenti di sini kalau mode hanya riset & storyboard
    if mode == "RESEARCH_ONLY":
        set_cell(ws, headers, row_idx, "Status_Gate", "GATE_03_ASSETS")
        set_cell(ws, headers, row_idx, "Human_ACC", "Menunggu")
        issue_comment(
            issue_no,
            f"Riset & storyboard **{ep_id}** selesai.\n- File JSON: {script_url or '(lihat Drive)'}\n- Status pindah ke `GATE_03_ASSETS` untuk persiapan aset.",
        )
        print(f"Mode RESEARCH_ONLY selesai untuk {ep_id}. Berhenti sebelum render.")
        return

    # 2. Aset: siluet 3D + generate GPU opsional di Kaggle
    prepare_episode_assets(assets_dir, script_data, character)
    long_scenes = script_data["long"]["scenes"]
    job = plan_asset_jobs(long_scenes, has_hero, MAX_IMAGES, MAX_CLIPS)
    gen = run_kaggle_job(job, ep_dir)
    ctx_common = {
        "hero_dir": HERO_DIR,
        "clips_dir": CLIPS_DIR,
        "kaggle_images": gen["images"],
        "kaggle_clips": gen["clips"],
    }

    urls = {}
    for variant, orient in [("L", "horizontal"), ("S1", "vertical")]:
        node = script_data["long"] if variant == "L" else script_data["short"]
        raw_mp3 = ep_dir / f"{ep_id}-{variant}_raw.mp3"
        raw_wav = ep_dir / f"{ep_id}-{variant}_raw.wav"
        mix_wav = ep_dir / f"{ep_id}-{variant}_mix.wav"
        base3d_mp4 = ep_dir / f"{ep_id}-{variant}_3d.mp4"
        out_mp4 = ep_dir / f"{ep_id}-{variant}.mp4"

        asyncio.run(synthesize_tts_mp3(node["narration_text"], raw_mp3))
        mp3_to_wav(raw_mp3, raw_wav)
        build_wayang_audio(raw_wav, mix_wav)

        base3d = render_blender_base(script_json, mix_wav, assets_dir, orient, base3d_mp4)
        scenes = node.get("scenes") or long_scenes
        ctx = dict(ctx_common, base3d=base3d)
        try:
            assemble_variant(ep_id, variant, orient, node, scenes, mix_wav, ctx, out_mp4)
        except Exception:
            traceback.print_exc()
            if base3d and base3d.exists():
                print("Perakitan Remotion gagal; memakai klip 3D Blender (beraudio) sebagai hasil.")
                shutil.copy2(base3d, out_mp4)
            else:
                raise

        thumb = ep_dir / f"{ep_id}-{variant}.jpg"
        make_thumbnail(out_mp4, thumb)
        urls[variant] = upload_to_drive(drive, ep_drive_id, out_mp4, "video/mp4", subfolder_name=ep_id)
        if thumb.exists():
            upload_to_drive(drive, ep_drive_id, thumb, "image/jpeg", subfolder_name=ep_id)

    set_cell(ws, headers, row_idx, "Output_URL", urls.get("L") or "")
    set_cell(ws, headers, row_idx, "Link_Hasil_Render", urls.get("L") or "")
    set_cell(ws, headers, row_idx, "Status_Gate", "VIDEO_READY")
    issue_comment(issue_no, f"**{ep_id}** selesai.\n\n- Video utama: {urls.get('L') or '(lihat Drive)'}\n- Short: {urls.get('S1') or '(lihat Drive)'}")
    print(f"Selesai merender dan mengunggah {ep_id} ke Google Drive!")


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        if STATE.get("ws"):
            try:
                set_cell(STATE["ws"], STATE["headers"], STATE["row"], "Status_Gate", "FAILED")
                set_cell(STATE["ws"], STATE["headers"], STATE["row"], "Error", repr(exc)[:300])
                issue_comment(STATE.get("issue"), f"**{STATE.get('ep')}** gagal: `{repr(exc)[:300]}`")
            except Exception:
                pass
        traceback.print_exc()
        sys.exit(1)

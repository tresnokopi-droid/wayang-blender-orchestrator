#!/usr/bin/env python3
"""Agen suara Warung Semar: naskah.json + storyboard.json -> ElevenLabs API.
Pakai:
  ELEVENLABS_API_KEY=xxx python3 run_suara.py --episode-id p01 --cek
  ELEVENLABS_API_KEY=xxx python3 run_suara.py --episode-id p01
  ELEVENLABS_API_KEY=xxx python3 run_suara.py --episode-id s01e01 --ulang
File keluar: audio/<episode-id>/shXX_tokoh.mp3
Yang sudah ada dilewati, supaya kredit tidak kebakar dua kali.
API key hanya dari environment / GitHub Secrets, jangan di-commit.
"""
import argparse, json, os, pathlib, sys, urllib.error, urllib.request

ROOT = pathlib.Path(__file__).resolve().parents[2]
BASE = "https://api.elevenlabs.io/v1"
SETTING = {
    "Semar": (0.65, 0.80, 0.20, 0.85), "Gareng": (0.45, 0.80, 0.35, 1.00),
    "Petruk": (0.50, 0.80, 0.30, 1.05), "Bagong": (0.35, 0.80, 0.55, 1.05),
    "Warga": (0.55, 0.80, 0.25, 0.95), "Mbok Waranggana": (0.70, 0.80, 0.30, 0.85),
}
ap = argparse.ArgumentParser()
ap.add_argument("--episode-id", required=True)
ap.add_argument("--cek", action="store_true", help="hanya hitung kredit, tidak generate")
ap.add_argument("--ulang", action="store_true", help="generate ulang walau file sudah ada")
a = ap.parse_args()

folder = next(iter(sorted((ROOT / "episodes").glob(f"{a.episode_id}-*"))), None)
if not folder:
    sys.exit(f"Folder episodes/{a.episode_id}-* tidak ditemukan")
naskah = json.loads((folder / "naskah.json").read_text(encoding="utf-8"))
dialog = naskah.get("dialog", [])
# shot per dialog dari storyboard bila ada, kalau tidak urut sh02...
shot_of = {}
sb = folder / "storyboard.json"
if sb.exists():
    for sh in json.loads(sb.read_text(encoding="utf-8")).get("shots", []):
        if isinstance(sh.get("dialog_index"), int):
            shot_of[sh["dialog_index"]] = sh.get("shot_id")
baris = []
for i, d in enumerate(dialog):
    shot = shot_of.get(i, f"sh{i+2:02d}")
    nama = f"{shot}_{d['tokoh'].lower().replace(' ', '_')}.mp3"
    baris.append((shot, d["tokoh"], d["dialog"], nama))
total_karakter = sum(len(t) for _, _, t, _ in baris)
print(f"{a.episode_id}: {len(baris)} baris, {total_karakter} karakter, sekitar {total_karakter} kredit")
for shot, tokoh, teks, nama in baris:
    print(f"  {nama:28} {len(teks):4} kar  {teks[:60]}")
if a.cek:
    print("Mode cek, tidak generate. Hilangkan --cek untuk jalan.")
    sys.exit(0)

KEY = os.environ.get("ELEVENLABS_API_KEY", "").strip()
if not KEY:
    sys.exit("ELEVENLABS_API_KEY belum ada di environment / GitHub Secrets")

def panggil(path, data=None):
    req = urllib.request.Request(BASE + path, method="POST" if data else "GET",
        data=json.dumps(data).encode() if data else None,
        headers={"xi-api-key": KEY, "Content-Type": "application/json", "Accept": "audio/mpeg"})
    try:
        with urllib.request.urlopen(req, timeout=120) as r:
            return r.read()
    except urllib.error.HTTPError as e:
        sys.exit(f"ElevenLabs error {e.code} di {path}: {e.read().decode(errors='ignore')[:400]}")

sub = json.loads(panggil("/user/subscription"))
sisa = sub.get("character_limit", 0) - sub.get("character_count", 0)
print(f"Kredit sisa {sisa}")
if sisa < total_karakter:
    sys.exit("Kredit tidak cukup untuk episode ini")
voices = json.loads(panggil("/voices")).get("voices", [])
peta = {}
for tokoh in {t for _, t, _, _ in baris}:
    PILIHAN = {"Semar": "semar v1"}
    target = PILIHAN.get(tokoh, tokoh)
    cocok = [v for v in voices if v.get("name", "").lower() == target.lower()] or \
            [v for v in voices if tokoh.lower() in v.get("name", "").lower()]
    if not cocok:
        sys.exit(f"Suara {tokoh} tidak ketemu di My Voices.")
    peta[tokoh] = cocok[0]["voice_id"]
    print(f"OK {tokoh} -> {cocok[0]['name']}")
keluar = ROOT / "audio" / a.episode_id
keluar.mkdir(parents=True, exist_ok=True)
dibuat = dilewati = 0
for shot, tokoh, teks, nama in baris:
    tujuan = keluar / nama
    if tujuan.exists() and not a.ulang:
        print(f"lewati {nama} (sudah ada)"); dilewati += 1; continue
    st, si, sty, spd = SETTING.get(tokoh, (0.5, 0.8, 0.3, 1.0))
    audio = panggil(f"/text-to-speech/{peta[tokoh]}", {
        "text": teks, "model_id": "eleven_multilingual_v2",
        "voice_settings": {"stability": st, "similarity_boost": si, "style": sty,
                           "speed": spd, "use_speaker_boost": True}})
    tujuan.write_bytes(audio); dibuat += 1
    print(f"{nama:28} {len(audio)//1024} KB")
print(f"Selesai: {dibuat} dibuat, {dilewati} dilewati, di {keluar}")

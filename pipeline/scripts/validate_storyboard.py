#!/usr/bin/env python3
"""Validator storyboard: cakupan dialog, durasi, beat visual, antawecana."""
import argparse
import json
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parents[2]
ap = argparse.ArgumentParser()
ap.add_argument("--episode-id", required=True)
a = ap.parse_args()

files = list((ROOT / "episodes").glob(f"{a.episode_id}-*/storyboard.json"))
if not files:
    sys.exit("storyboard.json tidak ditemukan")
folder = files[0].parent
d = json.loads(files[0].read_text(encoding="utf-8"))
shots = d.get("shots", [])

if not 22 <= len(shots) <= 28:
    sys.exit(f"Jumlah shot {len(shots)}, wajib 22-28")
total = sum(int(s.get("durasi_detik") or 0) for s in shots if isinstance(s, dict))
if not 100 <= total <= 120:
    sys.exit(f"Total durasi {total} detik, wajib 100-120")

beats = {s.get("beat") for s in shots}
wajib = {"gunungan_buka", "gara-gara", "flashback", "semar_masuk", "petak_peta", "gunungan_tutup"}
if wajib - beats:
    sys.exit(f"Beat visual wajib hilang: {sorted(wajib - beats)}")
if shots[0].get("beat") != "gunungan_buka":
    sys.exit("Shot pertama wajib gunungan_buka")
if shots[-1].get("beat") != "gunungan_tutup":
    sys.exit("Shot terakhir wajib gunungan_tutup")

# Setiap baris dialog tepat satu shot
naskah = json.loads((folder / "naskah.json").read_text(encoding="utf-8"))
dialog = naskah.get("dialog", [])
refs = [s.get("dialog_index") for s in shots if s.get("dialog_index") is not None]
if sorted(refs) != list(range(len(dialog))):
    sys.exit(f"Cakupan dialog salah. Shot merujuk {sorted(refs)}, naskah punya {len(dialog)} baris")
total_naskah = sum(int(x.get("durasi_detik") or 0) for x in dialog if isinstance(x, dict))
if abs(total - total_naskah) > 15:
    sys.exit(f"Durasi storyboard {total} jauh dari naskah {total_naskah}")

# Antawecana visual
semua = json.dumps(shots, ensure_ascii=False).lower()
for penanda in ["nggleleng", "pincang", "menunjuk"]:
    if penanda not in semua:
        sys.exit(f"Gerak khas hilang dari storyboard: {penanda}")
masuk = [s for s in shots if s.get("beat") == "semar_masuk"]
if not masuk or "lo le" not in json.dumps(masuk[0], ensure_ascii=False).lower():
    sys.exit("Shot semar_masuk wajib SFX Lo le lo le")
if masuk[0].get("dialog_index") is not None:
    sys.exit("semar_masuk tanpa dialog, Lo le lo le hanya SFX")
for s in shots:
    teks = json.dumps(s, ensure_ascii=False).lower()
    if "lo le" in teks and "blegegeg" in teks:
        sys.exit("Lo le lo le dan blegegeg tidak pernah satu shot")
if semua.count("kentut") > 1:
    sys.exit("Kentut Semar maksimal sekali")

for s in shots:
    if not re.fullmatch(r"[a-z]+_[a-z_]+", str(s.get("pose", ""))):
        sys.exit(f"Pose tidak berpola tokoh_pose: {s.get('shot_id')} {s.get('pose')}")
    if s.get("kamera") not in ("wide", "medium", "close_up", "insert"):
        sys.exit(f"Kamera tidak dikenal: {s.get('shot_id')} {s.get('kamera')}")

for terlarang in ["scenes", "render", "description", "tags"]:
    if terlarang in d:
        sys.exit(f"Agen melompat gate: {terlarang}")

print(f"Storyboard OK: {len(shots)} shot, {total} detik, {len(dialog)} dialog tercakup semua")

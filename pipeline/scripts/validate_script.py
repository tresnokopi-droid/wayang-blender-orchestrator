#!/usr/bin/env python3
"""Validator naskah: durasi, jumlah baris, beat wajib, Semar tidak kebanyakan bicara."""
import argparse, json, pathlib, sys
ROOT = pathlib.Path(__file__).resolve().parents[2]
ap = argparse.ArgumentParser(); ap.add_argument("--episode-id", required=True); a = ap.parse_args()
files = list((ROOT / "episodes").glob(f"{a.episode_id}-*/naskah.json"))
if not files: sys.exit("naskah.json tidak ditemukan")
d = json.loads(files[0].read_text(encoding="utf-8"))
dialog = d.get("dialog", [])
if not 18 <= len(dialog) <= 22: sys.exit(f"Jumlah baris dialog {len(dialog)}, wajib 18-22")
total = sum(x.get("durasi_detik", 0) for x in dialog)
if not 100 <= total <= 120: sys.exit(f"Total durasi {total} detik, wajib 100-120")
def norm_beat(v):
    v = str(v or "").strip().lower().replace(" ", "_")
    return {"gara_gara": "gara-gara", "goro-goro": "gara-gara", "goro_goro": "gara-gara",
            "garagara": "gara-gara", "gorogoro": "gara-gara",
            "warung": "warung_normal", "normal": "warung_normal"}.get(v, v)
beats = {norm_beat(x.get("beat")) for x in dialog}
wajib = {"warung_normal","hook","mitos","gara-gara","flashback","kritik","semar","penutup"}
if wajib - beats: sys.exit(f"Beat wajib hilang: {sorted(wajib-beats)}, ketemu: {sorted(beats)}")
def norm_pathet(v):
    v = str(v or "").strip().lower().replace("pathet_", "").replace("pathet ", "")
    return {"gara-gara": "nem", "goro-goro": "sanga", "goro_goro": "sanga"}.get(v, v)
pathet = {norm_pathet(x.get("pathet")) for x in dialog}
if not {"nem", "sanga", "manyura"} <= pathet:
    sys.exit(f"Pathet tidak lengkap, ketemu: {sorted(pathet)}, wajib ada nem, sanga, manyura")
semar = [x for x in dialog if x.get("tokoh") == "Semar"]
if len(semar) > 2: sys.exit(f"Semar bicara {len(semar)} baris, maksimal 2")
if any(norm_pathet(x.get("pathet")) != "manyura" for x in semar): sys.exit("Semar hanya boleh bicara di manyura")
for f in ["counter","parikan","tembang_penutup","petak_peta"]:
    if not d.get(f): sys.exit(f"Field wajib kosong: {f}")
for terlarang in ["scenes","narration_text","description","tags"]:
    if terlarang in d: sys.exit(f"Agen melompat gate: {terlarang}")
print(f"Naskah OK: {len(dialog)} baris, {total} detik, Semar {len(semar)} baris")

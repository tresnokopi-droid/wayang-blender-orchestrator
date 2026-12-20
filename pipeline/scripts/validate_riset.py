#!/usr/bin/env python3
"""Validator riset. Gagal kalau agen melompat gate atau fakta kosong."""
import argparse, json, pathlib, sys
ROOT = pathlib.Path(__file__).resolve().parents[2]
ap = argparse.ArgumentParser(); ap.add_argument("--episode-id", required=True); a = ap.parse_args()
files = list((ROOT / "episodes").glob(f"{a.episode_id}-*/riset.json"))
if not files:
    sys.exit(f"riset.json untuk {a.episode_id} tidak ditemukan")
d = json.loads(files[0].read_text(encoding="utf-8"))
wajib = ["episode_id","judul","fakta_inti","sumber","mitos_awal","kritik_sosial","parikan_awal","hook_bagong","petak_peta"]
for f in wajib:
    if f not in d or d[f] in ("", [], None):
        sys.exit(f"Field wajib kosong: {f}")
for terlarang in ["narration_text","scenes","long","short","description","tags"]:
    if terlarang in d:
        sys.exit(f"Agen melompat gate, field terlarang ada: {terlarang}")
if not isinstance(d["sumber"], list) or len(d["sumber"]) < 1:
    sys.exit("Sumber fakta minimal satu")
hook_words = len(str(d["hook_bagong"]).strip().split())
if hook_words > 10:
    sys.exit(f"Hook Bagong terlalu panjang ({hook_words} kata, maks 10 kata untuk ~4 detik)")
print("Riset OK:", files[0], "| fakta:", d["fakta_inti"][:80])

#!/usr/bin/env python3
"""Validator naskah dialog Punakawan."""
import argparse
import json
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[2]
ap = argparse.ArgumentParser()
ap.add_argument("--episode-id", required=True)
a = ap.parse_args()

files = list((ROOT / "episodes").glob(f"{a.episode_id}-*/script.json"))
if not files:
    sys.exit(f"script.json untuk {a.episode_id} tidak ditemukan")

d = json.loads(files[0].read_text(encoding="utf-8"))
for f in ["episode_id", "judul", "dialog", "tembang_penutup"]:
    if f not in d or d[f] in ("", [], None):
        sys.exit(f"Field wajib kosong: {f}")

for terlarang in ["narration_text", "scenes", "long", "short", "description", "tags", "visual_prompt"]:
    if terlarang in d:
        sys.exit(f"Agen melompat gate, field terlarang ada: {terlarang}")

dialog = d["dialog"]
if not isinstance(dialog, list) or len(dialog) < 6:
    sys.exit(f"Dialog terlalu pendek ({len(dialog)} baris, minimal 6)")

tokoh_ada = {str(x.get("tokoh", "")).strip().lower() for x in dialog}
wajib_tokoh = {"semar", "gareng", "petruk", "bagong"}
kurang = wajib_tokoh - tokoh_ada
if kurang:
    sys.exit(f"Tokoh wajib belum muncul: {sorted(kurang)}")

if str(dialog[0].get("tokoh", "")).strip().lower() != "bagong":
    sys.exit("Baris pertama dialog (hook) wajib diucapkan Bagong")

print("Script OK:", files[0], "| jumlah baris:", len(dialog))

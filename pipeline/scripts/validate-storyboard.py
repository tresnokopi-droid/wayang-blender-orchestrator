#!/usr/bin/env python3
"""Validator storyboard toleran skema.
Menerima fakta_inti / fakta / fakta_utama, shots / shot / adegan.
Kalau gagal, mencetak kunci yang ada di file supaya gampang dibetulkan.
"""
import json, pathlib, sys
files = sorted(pathlib.Path(".").rglob("*storyboard*.json"))
files = [f for f in files if ".git" not in f.parts and "schemas" not in f.parts and not f.name.endswith(".schema.json")]
if not files:
    print("Tidak ada file *storyboard*.json, dilewati."); sys.exit(0)
gagal = 0
for f in files:
    try:
        d = json.loads(f.read_text(encoding="utf-8"))
    except Exception as e:
        print(f"{f}: JSON rusak - {e}"); gagal += 1; continue
    if isinstance(d, list): d = {"shots": d}
    fakta = next((d[k] for k in ("fakta_inti","fakta","fakta_utama","inti_fakta") if d.get(k)), None)
    shots = next((d[k] for k in ("shots","shot","adegan","scenes") if isinstance(d.get(k), list)), None)
    if shots:
        print(f"{f}: {len(shots)} shot OK")
    else:
        gagal += 1
        print(f"{f}: BELUM SESUAI. fakta={'ada' if fakta else 'tidak ada'}, shots={'ada' if shots else 'tidak ada'}")
        print(f"  kunci di file: {sorted(d.keys())}")
sys.exit(1 if gagal else 0)

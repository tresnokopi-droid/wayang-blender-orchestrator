#!/usr/bin/env python3
"""Validator naskah: durasi, jumlah baris, beat wajib, Semar tidak kebanyakan bicara."""
import argparse, json, pathlib, sys
ROOT = pathlib.Path(__file__).resolve().parents[2]
ap = argparse.ArgumentParser(); ap.add_argument("--episode-id", required=True); a = ap.parse_args()
files = list((ROOT / "episodes").glob(f"{a.episode_id}-*/naskah.json"))
if not files: sys.exit("naskah.json tidak ditemukan")
d = json.loads(files[0].read_text(encoding="utf-8"))
dialog = d.get("dialog", [])
perkenalan = a.episode_id.lower().startswith("p0")
lo,hi = (9,9) if perkenalan else (18,22)
if not lo <= len(dialog) <= hi: sys.exit(f"Jumlah baris dialog {len(dialog)}, wajib {lo}-{hi}")
total = sum(x.get("durasi_detik", 0) for x in dialog)
dlo,dhi = (40,55) if perkenalan else (100,120)
if not dlo <= total <= dhi: sys.exit(f"Total durasi {total} detik, wajib {dlo}-{dhi}")
def norm_beat(v):
    v = str(v or "").strip().lower().replace(" ", "_")
    return {"gara_gara": "gara-gara", "goro-goro": "gara-gara", "goro_goro": "gara-gara",
            "garagara": "gara-gara", "gorogoro": "gara-gara",
            "warung": "warung_normal", "normal": "warung_normal"}.get(v, v)
beats = {norm_beat(x.get("beat")) for x in dialog}
wajib = {"warung_normal","hook","tamu","semar","penutup"} if perkenalan else {"warung_normal","hook","mitos","gara-gara","flashback","kritik","semar","penutup"}
if wajib - beats: sys.exit(f"Beat wajib hilang: {sorted(wajib-beats)}, ketemu: {sorted(beats)}")
def norm_pathet(v):
    v = str(v or "").strip().lower().replace("pathet_", "").replace("pathet ", "")
    return {"gara-gara": "nem", "goro-goro": "sanga", "goro_goro": "sanga"}.get(v, v)
pathet = {norm_pathet(x.get("pathet")) for x in dialog}
wajib_pathet = {"nem", "manyura"} if perkenalan else {"nem", "sanga", "manyura"}
if not wajib_pathet <= pathet:
    sys.exit(f"Pathet tidak lengkap, ketemu: {sorted(pathet)}, wajib ada {sorted(wajib_pathet)}")
semar = [x for x in dialog if x.get("tokoh") == "Semar"]
if len(semar) > (1 if perkenalan else 2): sys.exit(f"Semar bicara {len(semar)} baris, maksimal {1 if perkenalan else 2}")
if any(norm_pathet(x.get("pathet")) != "manyura" for x in semar): sys.exit("Semar hanya boleh bicara di manyura")
for f in (["tembang_penutup"] if perkenalan else ["counter","parikan","tembang_penutup","petak_peta"]):
    if not d.get(f): sys.exit(f"Field wajib kosong: {f}")
for terlarang in ["scenes","narration_text","description","tags"]:
    if terlarang in d: sys.exit(f"Agen melompat gate: {terlarang}")
teks = " ".join(x.get("dialog","") for x in dialog).lower()
for terlarang in [" kang ", "nduk", "anak prabu"]:
    if terlarang in " " + teks + " ": sys.exit(f"Pakem panggilan dilanggar: {terlarang.strip()}")
for x in dialog:
    d = x.get("dialog","").lower()
    if "lo le" in d and "blegegeg" in d: sys.exit("Lo le lo le dan blegegeg tidak pernah satu baris")
for x in dialog:
    if "nggih, nggih" in x.get("dialog","").lower() or "nggih-nggih" in x.get("dialog","").lower():
        sys.exit("Gareng nggih-nggih bukan pakem, hapus dari dialog")
for x in dialog:
    d=x.get("dialog","").lower()
    if x.get("tokoh")=="Gareng" and d.startswith("lha"):
        sys.exit("Gareng membuka dengan lha, itu penanda Petruk")
    for kata in ["data ","prosedur","termometer","peso","pisau"]:
        if kata in d: sys.exit(f"Kata terlarang di dialog: {kata.strip()}")
if dialog and d.get("tembang_penutup","").strip().lower() not in dialog[-1].get("dialog","").lower():
    sys.exit("Tembang penutup tidak sama dengan dialog baris terakhir")
print(f"Naskah OK: {len(dialog)} baris, {total} detik, Semar {len(semar)} baris")

#!/usr/bin/env python3
"""Validator storyboard: cakupan dialog, durasi, beat visual, antawecana."""
import argparse, json, pathlib, re, sys
ROOT = pathlib.Path(__file__).resolve().parents[2]
ap = argparse.ArgumentParser(); ap.add_argument("--episode-id", default=None); a = ap.parse_args()
if not a.episode_id:
    import os
    a.episode_id = os.environ.get("EPISODE_ID")
if not a.episode_id:
    kandidat = sorted((ROOT / "episodes").glob("*/storyboard.json"), key=lambda p: p.stat().st_mtime)
    if not kandidat: sys.exit("storyboard.json tidak ditemukan dan --episode-id tidak diberikan")
    a.episode_id = kandidat[-1].parent.name.split("-")[0]
    print(f"episode-id tidak diberikan, memakai {a.episode_id} dari {kandidat[-1].parent.name}")
files = list((ROOT / "episodes").glob(f"{a.episode_id}-*/storyboard.json"))
if not files: sys.exit("storyboard.json tidak ditemukan")
folder = files[0].parent
d = json.loads(files[0].read_text(encoding="utf-8"))
shots = d.get("shots", [])
perkenalan = a.episode_id.lower().startswith("p0")
lo,hi = (10,13) if perkenalan else (22,28)
if not lo <= len(shots) <= hi: sys.exit(f"Jumlah shot {len(shots)}, wajib {lo}-{hi}")
total = sum(s.get("durasi_detik", 0) for s in shots)
dlo,dhi = (45,60) if perkenalan else (100,120)
if not dlo <= total <= dhi: sys.exit(f"Total durasi {total} detik, wajib {dlo}-{dhi}")
beats = {s.get("beat") for s in shots}
wajib = {"gunungan_buka","semar_masuk","gunungan_tutup"} if perkenalan else {"gunungan_buka","gara-gara","flashback","semar_masuk","petak_peta","gunungan_tutup"}
if wajib - beats: sys.exit(f"Beat visual wajib hilang: {sorted(wajib-beats)}")
if shots[0].get("beat") != "gunungan_buka": sys.exit("Shot pertama wajib gunungan_buka")
if shots[-1].get("beat") != "gunungan_tutup": sys.exit("Shot terakhir wajib gunungan_tutup")
# Setiap baris dialog tepat satu shot
naskah = json.loads((folder / "naskah.json").read_text(encoding="utf-8"))
dialog = naskah.get("dialog", [])
refs = [s.get("dialog_index") for s in shots if s.get("dialog_index") is not None]
if sorted(refs) != list(range(len(dialog))):
    sys.exit(f"Cakupan dialog salah. Shot merujuk {sorted(refs)}, naskah punya {len(dialog)} baris")
total_naskah = sum(x.get("durasi_detik", 0) for x in dialog)
if abs(total - total_naskah) > 10: sys.exit(f"Durasi storyboard {total} jauh dari naskah {total_naskah}")
# Antawecana visual
semua = json.dumps(shots, ensure_ascii=False).lower()
for penanda in ["nggleleng", "pincang", "menunjuk"]:
    if penanda not in semua: sys.exit(f"Gerak khas hilang dari storyboard: {penanda}")
masuk = [s for s in shots if s.get("beat") == "semar_masuk"]
if not masuk or "lo le" not in json.dumps(masuk[0], ensure_ascii=False).lower():
    sys.exit("Shot semar_masuk wajib SFX Lo le lo le")
if masuk[0].get("dialog_index") is not None: sys.exit("semar_masuk tanpa dialog, Lo le lo le hanya SFX")
for s in shots:
    teks = json.dumps(s, ensure_ascii=False).lower()
    if "lo le" in teks and "blegegeg" in teks:
        sys.exit("Lo le lo le dan blegegeg tidak pernah satu shot")
if semua.count("kentut") > 1: sys.exit("Kentut Semar maksimal sekali")
for s in shots:
    if not re.fullmatch(r"[a-z]+_[a-z_]+", str(s.get("pose",""))):
        sys.exit(f"Pose tidak berpola tokoh_pose: {s.get('shot_id')} {s.get('pose')}")
    if s.get("kamera") not in ("wide","medium","close_up","insert"):
        sys.exit(f"Kamera tidak dikenal: {s.get('shot_id')} {s.get('kamera')}")
for s in shots:
    teks = json.dumps(s, ensure_ascii=False).lower()
    if "hidung" in teks and any(k in teks for k in ["bergerak","dianimasikan","goyang","memanjang"]):
        sys.exit(f"Hidung Petruk tidak dianimasikan: {s.get('shot_id')}")
    if "bagong" in teks and "kuncung" in teks:
        sys.exit(f"Bagong tidak berkuncung, kuncung hanya Semar: {s.get('shot_id')}")
for terlarang in ["scenes","render","description","tags"]:
    if terlarang in d: sys.exit(f"Agen melompat gate: {terlarang}")
# Koreografi dan musik wajib dari riset
if "hidung" in semua and ("hidung menunjuk" in semua or "hidung bergerak" in semua):
    sys.exit("Hidung Petruk kaku, tidak dianimasikan")
if "fade" in semua: sys.exit("Tokoh masuk disabet dari sisi kelir, tidak fade")
musik_shot = {s.get("musik") for s in shots}
for wajib_musik in (["ayak_manyura"] if perkenalan else ["goro_goro", "ayak_manyura"]):
    if wajib_musik not in musik_shot: sys.exit(f"Musik wajib hilang: {wajib_musik}")
if not musik_shot & {"talu", "ayak_nem"}: sys.exit("Pembuka wajib talu atau ayak_nem")
if not perkenalan and not d.get("laras"): sys.exit("Laras dari riset belum masuk storyboard")
dialog_shot = [s for s in shots if s.get("dialog_index") is not None]
if sum(1 for s in dialog_shot if s.get("tangan_memimpin")) < len(dialog_shot) // 2:
    sys.exit("tangan_memimpin kosong di kebanyakan shot dialog, dua tangan belum dirancang")
if not any(s.get("keprak") for s in shots): sys.exit("Keprak/dhodhog dari riset belum dipakai")
print(f"Storyboard OK: {len(shots)} shot, {total} detik, {len(dialog)} dialog tercakup semua")

#!/usr/bin/env python3
"""Validator naskah v2: struktur, durasi, dan kunci editorial."""
import argparse, json, pathlib, re, sys
ROOT = pathlib.Path(__file__).resolve().parents[2]
ap = argparse.ArgumentParser(); ap.add_argument("--episode-id", required=True); a = ap.parse_args()
files = list((ROOT / "episodes").glob(f"{a.episode_id}-*/naskah.json"))
if not files: sys.exit("naskah.json tidak ditemukan")
d = json.loads(files[0].read_text(encoding="utf-8"))
dialog = d.get("dialog", [])
if not 18 <= len(dialog) <= 24: sys.exit(f"Jumlah baris dialog {len(dialog)}, wajib 18-24")
total = sum(x.get("durasi_detik", 0) for x in dialog)
if not 100 <= total <= 120: sys.exit(f"Total durasi {total} detik, wajib 100-120")
beats = {x.get("beat") for x in dialog}
wajib = {"warung_normal","tamu","hook","mitos","gara-gara","flashback","kritik","semar","parikan","penutup"}
if wajib - beats: sys.exit(f"Beat wajib hilang: {sorted(wajib-beats)}")
if {x.get("pathet") for x in dialog} != {"nem","sanga","manyura"}: sys.exit("Pathet tidak lengkap")
semar = [x for x in dialog if x.get("tokoh") == "Semar"]
if len(semar) > 2: sys.exit(f"Semar bicara {len(semar)} baris, maksimal 2")
if any(x.get("pathet") != "manyura" for x in semar): sys.exit("Semar hanya boleh bicara di manyura")
if any("parikan" in x.get("beat","") for x in semar): sys.exit("Parikan bukan diucapkan Semar, wajib Gareng")
parikan = [x for x in dialog if x.get("beat") == "parikan"]
if not parikan or parikan[0].get("tokoh") != "Gareng": sys.exit("Beat parikan wajib tokoh Gareng")
# Hook persis dari riset
riset_files = list((ROOT / "episodes").glob(f"{a.episode_id}-*/riset.json"))
if riset_files:
    riset = json.loads(riset_files[0].read_text(encoding="utf-8"))
    hook_riset = riset.get("hook_bagong","").strip()
    hook = [x for x in dialog if x.get("beat") == "hook" and x.get("tokoh") == "Bagong"]
    if not hook: sys.exit("Hook Bagong tidak ada")
    if hook[0].get("dialog","").strip() != hook_riset:
        sys.exit(f"Hook berubah dari riset. Wajib persis: {hook_riset}")
    # Counter angka hanya bila ada di riset
    counter = str(d.get("counter",""))
    angka = re.findall(r"\d+", counter)
    if angka and not any(n in json.dumps(riset) for n in angka):
        sys.exit(f"Counter mengarang angka {angka}, tidak ada di riset. Pakai 'Jutaan tahun lalu'")
# Bagong meniru, bukan ceramah
kritik_bagong = [x for x in dialog if x.get("beat") == "kritik" and x.get("tokoh") == "Bagong"]
if not kritik_bagong: sys.exit("Bagong beat kritik tidak ada")
if "meniru" not in str(kritik_bagong[0].get("register","")):
    sys.exit("Bagong kritik wajib register meniru_penguasa")
if any("meniru" in str(x.get("register","")) for x in dialog if x.get("tokoh") != "Bagong"):
    sys.exit("Register meniru hanya milik Bagong")
# Warga tamu
tamu = [x for x in dialog if x.get("beat") == "tamu"]
if not tamu or tamu[0].get("tokoh") not in ("Warga","Tamu"): sys.exit("Beat tamu wajib tokoh Warga/Tamu")
if tamu[0].get("pathet") != "nem": sys.exit("Tamu wajib muncul di pathet nem")
for f in ["counter","parikan","tembang_penutup","petak_peta"]:
    if not d.get(f): sys.exit(f"Field wajib kosong: {f}")
for terlarang in ["scenes","narration_text","description","tags"]:
    if terlarang in d: sys.exit(f"Agen melompat gate: {terlarang}")
print(f"Naskah OK v2: {len(dialog)} baris, {total} detik, hook persis riset, Bagong meniru")

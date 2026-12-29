#!/usr/bin/env python3
"""Runner agen storyboard-stage.
Pakai: python run_storyboard_stage.py episodes/p02/storyboard-stage.json
Memvalidasi data stage per shot. Koreografi hanya boleh membaca file
yang lolos validasi ini, tidak boleh menebak posisi sendiri.
"""
import json, sys, pathlib

PAKEM = {  # blocking campur, jangan diubah tanpa mengubah koreo
 "semar": (-4.7,-1.7), "gareng": (-2.1,2.9), "petruk": (0.7,-1.7),
 "bagong": (3.7,3.0), "warga": (5.6,3.2)}

def validasi(path):
    data = json.loads(pathlib.Path(path).read_text(encoding="utf-8"))
    salah = []
    for sh in data.get("shots", []):
        sid = sh.get("shot_id","?")
        for t in sh.get("tokoh_tampil", []):
            if t not in sh.get("posisi", {}):
                salah.append(f"{sid}: {t} tampil tapi tidak ada posisinya")
        p = sh.get("pembicara")
        if p and p not in sh.get("tokoh_tampil", []):
            salah.append(f"{sid}: pembicara {p} tidak tampil")
        kam = sh.get("kamera", {})
        if kam.get("awal") != "tengah_blocking":
            salah.append(f"{sid}: kamera awal harus tengah_blocking")
        if kam.get("transisi_detik", 9) > 0.9:
            salah.append(f"{sid}: transisi kamera >0.9 detik, pembicara keburu ganti shot")
        if p and kam.get("jenis") in ("medium","close_up") and not kam.get("dof"):
            salah.append(f"{sid}: shot pembicara wajib DOF")
        for nama, pos in sh.get("posisi", {}).items():
            if pos.get("duduk"):
                cocok = [pr for pr in sh.get("properti",[]) if pr["nama"]==pos["duduk"]]
                if not cocok:
                    salah.append(f"{sid}: {nama} duduk di {pos['duduk']} tapi properti tidak ada")
                elif abs(cocok[0]["x"]-pos["x"]) > 0.4 or abs(cocok[0]["z"]-pos["z"]) > 0.4:
                    salah.append(f"{sid}: properti duduk {nama} tidak persis di bawah badannya")
        for a in sh.get("aset", []):
            if "tas" in a["file"] and a.get("lebar",9) > 0.35:
                salah.append(f"{sid}: tas lebar {a['lebar']} kebesaran, maksimal 0.35")
    for s in salah: print("[FAIL]", s)
    print("HASIL:", "SIAP KOREO" if not salah else f"PERBAIKI DULU ({len(salah)} salah)")
    return 0 if not salah else 1

if __name__ == "__main__":
    sys.exit(validasi(sys.argv[1]) if len(sys.argv)>1 else print(__doc__) or 2)

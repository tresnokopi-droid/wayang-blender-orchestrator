#!/usr/bin/env python3
"""Buat folder episode dari template root. Contoh: python3 scripts/generate_episode.py ep01 "Judul Lakon" "Caption" """
import pathlib,sys,shutil
root=pathlib.Path(__file__).resolve().parent.parent
slug,judul,caption=sys.argv[1],sys.argv[2],sys.argv[3]
out=root/'compositions'/slug; out.mkdir(parents=True,exist_ok=True)
html=(root/'index.html').read_text().replace('contoh-wayang',slug).replace('ARJUNA vs BIMA',judul)
html=html.replace('Gunungan membuka <b>kelir</b>',caption).replace('assets/','../../assets/')
(out/'index.html').write_text(html); print(out/'index.html')

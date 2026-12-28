#!/usr/bin/env python3
"""
Validator YPP Warung Semar v2
Pakai:
  python validator_ypp.py storyboard.json
  python validator_ypp.py script.txt --prev prev_episode.txt
Format storyboard.json (fleksibel, semua opsional):
{
  "judul": "...", "hook": "...", "thumbnail_text": "...",
  "topik_sensitif": false, "disclaimer": false,
  "referensi": ["..."], "analisis_orisinal": "...",
  "blocking": "belakang_meja", "pembuka": "Gareng",
  "shots": [{"durasi": 6, "dialog": "..."}],
  "altered_content_label": false, "visual_realistis": false
}
"""
import json, sys, re, pathlib

SHOCK = ["terbongkar","rahasia besar","wajib tahu","mengejutkan","viral parah","100% berhasil"]
EXPERT = ["sebagai dokter","sebagai konsultan keuangan","nasihat medis","jaminan sembuh","pasti untung"]

def load(p):
    t = pathlib.Path(p).read_text(encoding="utf-8", errors="ignore")
    try: return json.loads(t), t
    except: return {}, t

def check(path, prev=None):
    data, text = load(path)
    low = text.lower()
    hasil = []
    def add(nama, ok, pesan): hasil.append((nama, ok, pesan))

    # 1 Orisinal
    add("1 Analisis Orisinal", bool(data.get("analisis_orisinal") or data.get("referensi")),
        "Isi analisis_orisinal / referensi di storyboard")
    # 2 Variasi + editing aktif
    shots = data.get("shots", [])
    lama = [s for s in shots if s.get("durasi", s.get("durasi_detik",0)) > 8 and not s.get("editing")]
    add("2a Editing 5-8dtk", not lama, f"{len(lama)} shot >8dtk tanpa cut/zoom/SFX")
    if prev:
        _, ptext = load(prev)
        kata = lambda s: set(re.findall(r"\w+", s.lower()))
        sim = len(kata(text)&kata(ptext)) / max(1,len(kata(text)|kata(ptext)))
        add("2b Variasi vs episode lalu", sim < 0.65, f"Kemiripan teks {sim:.0%} (target <65%)")
    else:
        add("2b Variasi vs episode lalu", bool(data.get("blocking") and data.get("pembuka")),
            "Isi blocking & pembuka, atau pakai --prev")
    # 3 Shock bait
    judul = (data.get("judul","")+" "+data.get("thumbnail_text","")).lower()
    shock = [w for w in SHOCK if w in judul]
    add("3 Anti Shock Bait", not shock, f"Kata berisiko di judul: {shock}" if shock else "OK")
    # 4 Fake expert
    expert = [w for w in EXPERT if w in low]
    sensitif = data.get("topik_sensitif", False)
    ok4 = not expert and (not sensitif or (data.get("disclaimer") and data.get("referensi")))
    add("4 Bukan Fake Expert", ok4, "Topik sensitif wajib disclaimer+referensi" if sensitif else str(expert or "OK"))
    # 5 Disclosure
    realistis = data.get("visual_realistis", False)
    add("5 Disclosure AI", (not realistis) or data.get("altered_content_label", False),
        "Visual realistis wajib label Altered Content" if realistis else "Non-realistis: opsional")
    # Punakawan
    add("Punakawan: tanpa Kang", "kang gareng" not in low and "kang petruk" not in low, "Adik panggil nama saja")
    add("Punakawan: lole+blegegeg", not ("lo le" in low and "blegegeg" in low and abs(low.find("lo le")-low.find("blegegeg"))<40),
        "Jangan gabung lo le lo le + blegegeg berdekatan")


    # 2c Editing aktif nyata: shot panjang wajib ada editing, shot dialog wajib teks/SFX
    tanpa_edit=[s.get("id","?") for s in shots if s.get("durasi",0)>8 and not s.get("editing")]
    add("2c Shot panjang ada editing", not tanpa_edit, f"Shot >8dtk tanpa editing: {tanpa_edit}" if tanpa_edit else "OK")
    # 3b Hook terbayar: kata kunci hook muncul di dialog 60 detik pertama
    hook=data.get("hook","").lower()
    kata_hook=[w for w in re.findall(r"\w+",hook) if len(w)>3]
    t=0;awal=""
    for s in shots:
        if t<60: awal+=" "+str(s.get("dialog","")).lower()
        t+=s.get("durasi",0)
    kena=[w for w in kata_hook if w in awal]
    add("3b Hook terbayar <60dtk", bool(kata_hook) and len(kena)>=max(1,len(kata_hook)//2),
        f"Kata hook kena di awal: {kena}" if kena else "Hook tidak muncul di dialog awal")
    # 6 Konsistensi masuk tokoh: Semar tidak dialog sebelum shot masuknya
    masuk=data.get("masuk_tokoh",{})
    bocor=[]
    for i,s in enumerate(shots):
        for tokoh,shot_masuk in masuk.items():
            if tokoh.lower() in str(s.get("dialog","")).lower().split(":")[0] and i+1<shot_masuk:
                bocor.append(f"{tokoh} dialog di shot {i+1}, masuknya shot {shot_masuk}")
    add("6 Konsistensi masuk tokoh", not bocor, "; ".join(bocor) if bocor else "OK")
    # 7 Analisis orisinal tidak asal isi
    ao=data.get("analisis_orisinal","")
    add("7 Analisis orisinal cukup", len(ao)>=80, f"{len(ao)} karakter (target >=80)")
    # 8 Referensi minimal satu sumber nyata
    add("8 Referensi ada", len(data.get("referensi",[]))>=1, f"{len(data.get('referensi',[]))} referensi")
    for nama, ok, pesan in hasil:
        print(f"[{'PASS' if ok else 'FAIL'}] {nama}: {pesan}")
    lolos = all(o for _,o,_ in hasil)
    print("\nHASIL:", "SIAP RENDER" if lolos else "PERBAIKI DULU")
    return 0 if lolos else 1

if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    prev = sys.argv[sys.argv.index("--prev")+1] if "--prev" in sys.argv else None
    sys.exit(check(args[0], prev) if args else print(__doc__) or 2)

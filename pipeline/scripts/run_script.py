#!/usr/bin/env python3
"""Agen 02-penulis Warung Semar. Riset jadi naskah 110 detik, bukan storyboard."""
import argparse, json, os, pathlib, re, sys, urllib.error, urllib.request
ROOT = pathlib.Path(__file__).resolve().parents[2]
def read(rel, limit=12000):
    p = ROOT / rel
    return p.read_text(encoding="utf-8")[:limit] if p.exists() else ""
def slug(t): return re.sub(r"[^a-z0-9]+", "-", t.lower()).strip("-")
ap = argparse.ArgumentParser(); ap.add_argument("--episode-id", required=True); ap.add_argument("--judul", required=True); ap.add_argument("--mode", choices=["musim","perkenalan"], default=None); a = ap.parse_args()
a.mode = a.mode or ("perkenalan" if a.episode_id.lower().startswith("p0") else "musim")
folder = ROOT / "episodes" / f"{a.episode_id}-{slug(a.judul)}"
folder.mkdir(parents=True, exist_ok=True)
riset_file = folder / "riset.json"
if a.mode == "perkenalan":
    brief = folder / "brief.md"
    riset = brief.read_text(encoding="utf-8") if brief.exists() else f"Episode perkenalan {a.episode_id} {a.judul}. Tanpa fenomena, tanpa riset."
elif not riset_file.exists():
    sys.exit(f"riset.json tidak ditemukan di {folder}, jalankan workflow riset dulu")
else:
    riset = riset_file.read_text(encoding="utf-8")
bible = read("BIBLE.md")
antawecana = read("docs/antawecana-punakawan.md")
literasi = read("docs/literasi-punakawan.md", 4000)
contract = read("pipeline/agents/episode/02-penulis.md")
if not contract:
    for p in (ROOT / "pipeline/agents").rglob("02-penulis*"):
        contract = p.read_text(encoding="utf-8")[:12000]; break
key = os.environ.get("GEMINI_API_KEY") or sys.exit("GEMINI_API_KEY belum ada di GitHub Secrets")
MODELS=[m.strip() for m in os.environ.get("GEMINI_MODELS","").split(",") if m.strip()] or \
 ([os.environ["GEMINI_MODEL"]] if os.environ.get("GEMINI_MODEL") else []) + \
 ["gemini-3.5-flash-lite","gemini-3.1-flash-lite","gemini-3.8-flash",
  "gemini-3.6-flash","gemini-3-flash","gemini-2.5-flash-lite"]
MODELS=list(dict.fromkeys(MODELS))
KERANGKA_PERKENALAN=[("nem","warung_normal","Gareng",5),("nem","warung_normal","Petruk",5),("nem","hook","Bagong",5),("nem","tamu","Warga",6),("nem","tanya","Gareng",5),("nem","tanya","Petruk",6),("nem","hook","Bagong",5),("manyura","semar","Semar",5),("manyura","penutup","Mbok Waranggana",4)]
mode_teks=("MODE PERKENALAN: TEPAT 9 baris, total 46 detik, kerangka urut: "+"; ".join(f"{i+1}. {x[0]} {x[1]} {x[2]} {x[3]}d" for i,x in enumerate(KERANGKA_PERKENALAN))+". Tanpa fenomena/flashback/kritik/counter/parikan/petak peta/blegegeg/kentut. Semar tepat 1 baris. counter dan parikan kosong, petak_peta 0. Kerangka 18 baris di bawah ABAIKAN.") if a.mode=="perkenalan" else "MODE MUSIM: ikuti kerangka 18 baris."
prompt = f"""Kamu agen 02-penulis Warung Semar. Ubah riset jadi naskah episode 110 detik.
{mode_teks}
DILARANG membuat storyboard, scenes, shot list, judul YouTube, deskripsi, tags.

=== BIBLE ===
{bible}
=== LITERASI PUNAKAWAN (pakem mengikat) ===
{literasi}
=== ANTAWECANA PUNAKAWAN ===
{antawecana}
=== KONTRAK AGEN PENULIS ===
{contract}
=== RISET (satu-satunya sumber fakta) ===
{riset}

KERANGKA 18 BARIS TERKUNCI. Keluarkan TEPAT 18 baris dialog, urut persis
seperti ini. Pathet, beat, tokoh, durasi sudah ditentukan, kamu hanya
mengisi register dan dialog. DILARANG meringkas, menggabung, atau
mengurangi baris. Kurang dari 18 baris = ditolak.
1. nem warung_normal Gareng 5d
2. nem tamu Warga 8d
3. nem hook Bagong 5d
4. nem mitos Gareng 6d
5. nem mitos Petruk 5d
6. nem gara-gara Bagong 7d
7. nem gara-gara Gareng 5d
8. sanga flashback Petruk 8d
9. sanga flashback Gareng 6d
10. sanga flashback Petruk 6d
11. sanga kritik Bagong 10d register meniru_penguasa
12. sanga kritik Gareng 5d
13. sanga kritik Petruk 5d
14. manyura semar Semar 6d dialog persis "HHMMM... Blegegeg Ugeg Ugeg Sakdulito Mhell Mhell."
15. manyura semar Semar 5d
16. manyura parikan Gareng 5d parikan persis dari riset
17. manyura penutup Mbok Waranggana 5d tembang larik pertama
18. manyura penutup Mbok Waranggana 3d tembang larik kedua

Struktur wajib, urut:
1. pathet_nem: warung normal, tamu/warga membawa masalah, Bagong hook persis dari riset, Gareng mitos, Petruk membela versi resmi
2. gara-gara: kekacauan pendek, ditandai beat gara-gara
3. pathet_sanga: perjalanan/flashback ke masa fakta terjadi, counter angka berjalan, Bagong MENIRU penguasa/developer menyuruh pasrah, Petruk membela izin/resmi, Gareng bertanya polos sederhana
4. pathet_manyura: Semar meredakan maksimal 2 baris, parikan dari riset, tembang penutup suara Mbok Waranggana, petak peta menyala, gunungan tutup

Aturan:
- TEPAT 18 baris dialog sesuai kerangka, total durasi 105 detik
- Bahasa 70% Indonesia, 25% ngoko, 5% krama pura-pura
- Fakta inti tidak dibocorkan Petruk sebagai ceramah textbook di awal
- Semar bicara paling sedikit, hanya di manyura
- Kritik menyerang keadaan, tanpa nama orang nyata
- Ciri khas ucapan tokoh (lha/lho Petruk, wah Bagong) maksimal dipakai 2 kali per tokoh, jangan di setiap baris. Gareng TIDAK punya penanda "nggih, nggih", itu bukan pakem, DILARANG
- Baris flashback pertama adalah adegan atau penjelasan yang diucapkan tokoh, DILARANG berupa sitasi sumber, nama lembaga, atau tahun publikasi
- Di beat kritik, Petruk WAJIB membela versi resmi/izin/pembangunan, tidak ikut menyerang; yang menyerang hanya Bagong meniru penguasa dan pertanyaan polos Gareng
- Counter memakai angka spesifik HANYA bila angka itu ada di riset, contoh "45 juta tahun lalu"
- Tembang penutup dua baris harus satu kalimat utuh yang nyambung, baris kedua tidak boleh menggantung
- DILARANG memakai kata: Berdasarkan, Badan Geologi, ESDM, Kementerian, data lapangan, formasi, Amdal, Kanjeng. Itu bahasa laporan, bukan dialog warung
- Baris 8 flashback Petruk WAJIB menggambarkan adegan masa lalu, contoh arahnya: biyen panggonan iki dhasar segara jero. Bukan menyebut sumber
- Baris 10 flashback Petruk WAJIB menjelaskan sebabnya dengan kata sederhana: lempeng bumi obah, dhasar segara keangkat munggah alon-alon nganti dadi bukit/gunung, fosile melu munggah. Tanpa penjelasan ini episode gagal
- Baris 13 kritik Petruk WAJIB membela izin resmi, arahnya: pembangunan wis ana izine, wis sesuai aturan. DILARANG mengkritik Amdal atau pengawasan
- Warga memanggil Punakawan pakai nama atau "Mas", dilarang Kanjeng, Gusti, Raden

KUNCI KERAS, melanggar satu saja naskah ditolak validator:
- Counter: DILARANG mengarang angka tahun. Pakai angka hanya bila ada di riset beserta sumbernya. Bila riset tidak menyebut angka, counter wajib persis "Jutaan tahun lalu".
- Hook: baris Bagong beat hook wajib memakai hook_bagong dari riset PERSIS kata per kata.
- Kritik: Bagong beat kritik wajib MENIRU penguasa/developer/mandor menyuruh rakyat pasrah, register "meniru_penguasa". Register meniru hanya milik Bagong.
- Tamu: pathet nem wajib satu baris tokoh "Warga" beat "tamu" membawa masalah atau benda temuan.
- Parikan: diucapkan Gareng di manyura beat "parikan", BUKAN Semar.
- Tembang penutup: minimal dua larik, menyebut bumi atau segara, dinyanyikan Mbok Waranggana.
- Antawecana Semar: "Lo le lo le" dan "Blegegeg Ugeg Ugeg Sakdulito Mhell Mhell" TIDAK PERNAH jadi satu rangkaian. Lo le lo le gumaman sendiri di momen terpisah. Blegegeg wajib didahului gumaman berat "HHMMM" seperti orang ngedhen: "HHMMM... Blegegeg Ugeg Ugeg Sakdulito Mhell Mhell." Bukan mblegedug.
- Panggilan: "nduk" hanya untuk anak perempuan, "anak prabu" hanya untuk Pandawa/keturunan raja. Keduanya dilarang di Warung Semar. Semar memanggil anaknya "le".
- Struktur keluarga: Semar ayah, Gareng anak pertama, Petruk anak kedua, Bagong anak ragil. Adik memanggil kakak SELALU pakai nama, TIDAK PERNAH "Kang". Kakak memanggil adik juga pakai nama.
- Pakem Gareng: swara sengau, alon, takon polos lan ati-ati, ora ngawur. Pembuka Gareng langsung nyebut kahanan warung, tanpa "nggih, nggih". Petruk "lho/lha", Bagong nggleleng. Kentut Semar maksimal sekali.

Kembalikan HANYA JSON valid:
{{
  "episode_id": "{a.episode_id}",
  "judul": "{a.judul}",
  "total_durasi_detik": 110,
  "counter": "teks counter angka, contoh: 15 juta tahun lalu",
  "parikan": "parikan persis dari riset",
  "tembang_penutup": "tembang penutup Mbok Waranggana",
  "petak_peta": 1,
  "dialog": [
    {{"pathet": "nem", "beat": "warung_normal", "tokoh": "Bagong", "register": "heboh", "dialog": "...", "durasi_detik": 4}}
  ]
}}
beat yang wajib ada: warung_normal, tamu, hook, mitos, gara-gara, flashback, kritik, semar, parikan, penutup."""
# PROMPT PERKENALAN BERSIH: tanpa kerangka musim yang bertabrakan
if a.mode=="perkenalan":
    prompt=f"""Kamu agen 02-penulis Warung Semar, mode perkenalan short.
{mode_teks}
=== BIBLE ===
{bible}
=== LITERASI PUNAKAWAN (pakem mengikat) ===
{literasi}
=== ANTAWECANA PUNAKAWAN ===
{antawecana}
=== BAHAN ===
{riset}
Aturan: bahasa warung, adik memanggil kakak pakai nama tidak pernah Kang,
Semar memanggil anak le, penanda khas maksimal 2 kali per tokoh,
Bagong hook lucu ceplas-ceplos, Warga sopan pakai Mas. Gareng swara sengau alon takon polos, DILARANG membuka dengan "nggih, nggih", itu bukan pakem.
Kembalikan HANYA JSON valid:
{{"episode_id":"{a.episode_id}","judul":"{a.judul}","total_durasi_detik":46,
"counter":"","parikan":"","tembang_penutup":"larik tembang Mbok Waranggana","petak_peta":0,
"dialog":[{{"pathet":"nem","beat":"warung_normal","tokoh":"Gareng","register":"...","dialog":"...","durasi_detik":5}}]}}
Dialog TEPAT 9 baris sesuai kerangka mode perkenalan di atas. Bukan 18."""
(folder / "prompt_penulis.md").write_text(prompt, encoding="utf-8")
print("Prompt disimpan ke", folder / "prompt_penulis.md")
hasil=None; last_err=None
for model in MODELS:
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={key}"
    body = json.dumps({"contents": [{"parts": [{"text": prompt}]}], "generationConfig": {"responseMimeType": "application/json", "temperature": 0.6}}).encode()
    req = urllib.request.Request(url, data=body, headers={"Content-Type": "application/json"})
    try:
        print(f"Mencoba model Gemini: {model}")
        with urllib.request.urlopen(req, timeout=120) as r:
            data = json.loads(r.read())
        teks = data["candidates"][0]["content"]["parts"][0]["text"].strip()
        teks = re.sub(r"^```(?:json)?\s*|\s*```$", "", teks)
        hasil = json.loads(teks)
        print(f"Berhasil dengan model: {model}")
        break
    except Exception as e:
        print(f"Model {model} gagal ({e}), lanjut ke model cadangan...")
        last_err = e
if hasil is None:
    sys.exit(f"Semua model Gemini gagal: {last_err}")
KERANGKA=[("nem","warung_normal","Gareng",5),("nem","tamu","Warga",8),
("nem","hook","Bagong",5),("nem","mitos","Gareng",6),("nem","mitos","Petruk",5),
("nem","gara-gara","Bagong",7),("nem","gara-gara","Gareng",5),
("sanga","flashback","Petruk",8),("sanga","flashback","Gareng",6),
("sanga","flashback","Petruk",6),("sanga","kritik","Bagong",10),
("sanga","kritik","Gareng",5),("sanga","kritik","Petruk",5),
("manyura","semar","Semar",6),("manyura","semar","Semar",5),
("manyura","parikan","Gareng",5),("manyura","penutup","Mbok Waranggana",5),
("manyura","penutup","Mbok Waranggana",3)]
if a.mode=="perkenalan": KERANGKA=KERANGKA_PERKENALAN; hasil.update(counter="",parikan="",petak_peta=0)
dialog=hasil.get("dialog",[])
if len(dialog)>len(KERANGKA):
    sisa=list(dialog); terpilih=[]
    for _,_,tokoh,_ in KERANGKA:
        cocok=next((d for d in sisa if d.get("tokoh")==tokoh), None)
        if cocok is None: break
        terpilih.append(cocok); sisa.remove(cocok)
    if len(terpilih)==len(KERANGKA):
        print(f"Model mengeluarkan {len(dialog)} baris, dipetik {len(KERANGKA)} sesuai kerangka")
        dialog=terpilih; hasil["dialog"]=dialog
if len(dialog)!=len(KERANGKA):
    sys.exit(f"Penulis mengeluarkan {len(dialog)} baris, wajib tepat {len(KERANGKA)}. Jalankan ulang workflow penulis")
# BERSIHKAN PENANDA SALAH TOKOH
for baris in dialog:
    teks=str(baris.get("dialog","")).strip()
    if baris.get("tokoh")=="Gareng":
        teks=re.sub(r"^(lha|lho)(,|\s)+", "", teks, flags=re.I)
        teks=re.sub(r"^nggih,?\s*nggih(,|\.)*\s*", "", teks, flags=re.I)
        teks=teks[:1].upper()+teks[1:] if teks else teks
    baris["dialog"]=teks
for baris,(pathet,beat,tokoh,durasi) in zip(dialog,KERANGKA):
    baris.update(pathet=pathet,beat=beat,tokoh=tokoh,durasi_detik=durasi)
hasil["total_durasi_detik"]=sum(k[3] for k in KERANGKA)
hasil["mode"]=a.mode
hasil["format_output"]=[{"jenis":"short","rasio":"9:16"}] if a.mode=="perkenalan" else [{"jenis":"panjang","rasio":"16:9"},{"jenis":"short","rasio":"9:16","sumber":"potongan versi panjang"}]
(folder / "naskah.json").write_text(json.dumps(hasil, indent=2, ensure_ascii=False), encoding="utf-8")
lines = [f"# Naskah {a.episode_id}: {a.judul}", "", f"Counter: {hasil.get('counter','')}", ""]
pathet = None
for d in hasil.get("dialog", []):
    if d.get("pathet") != pathet:
        pathet = d.get("pathet"); lines += [f"## pathet_{pathet}", ""]
    lines.append(f"- **{d.get('tokoh')}** *({d.get('register')}, {d.get('beat')}, {d.get('durasi_detik')}d)*: {d.get('dialog')}")
lines += ["", "## Parikan", hasil.get("parikan",""), "", "## Tembang Penutup", hasil.get("tembang_penutup",""), "", f"Petak peta: {hasil.get('petak_peta','')}"]
(folder / "naskah.md").write_text("\n".join(lines), encoding="utf-8")
print("Naskah ditulis ke", folder)

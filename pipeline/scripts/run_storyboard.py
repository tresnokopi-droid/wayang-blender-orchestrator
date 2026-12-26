#!/usr/bin/env python3
"""Agen 03-storyboard Warung Semar. Naskah jadi shot list, bukan render."""
import argparse, json, os, pathlib, re, sys, urllib.error, urllib.request
ROOT = pathlib.Path(__file__).resolve().parents[2]
def read(rel, limit=12000):
    p = ROOT / rel
    return p.read_text(encoding="utf-8")[:limit] if p.exists() else ""
def slug(t): return re.sub(r"[^a-z0-9]+", "-", t.lower()).strip("-")
ap = argparse.ArgumentParser(); ap.add_argument("--episode-id", required=True); ap.add_argument("--judul", required=True); a = ap.parse_args()
a.mode = "perkenalan" if a.episode_id.lower().startswith("p0") else "musim"
folder = ROOT / "episodes" / f"{a.episode_id}-{slug(a.judul)}"
naskah_file = folder / "naskah.json"
if not naskah_file.exists():
    sys.exit(f"naskah.json tidak ditemukan di {folder}, jalankan workflow penulis dulu")
naskah = naskah_file.read_text(encoding="utf-8")
riset_file = folder / "riset.json"
if not riset_file.exists():
    sys.exit(f"riset.json tidak ditemukan di {folder}, jalankan workflow riset dulu")
riset = json.loads(riset_file.read_text(encoding="utf-8"))
koreografi = json.dumps(riset.get("koreografi", {}), ensure_ascii=False, indent=2)
musik_riset = json.dumps(riset.get("musik", {}), ensure_ascii=False, indent=2)
if koreografi == "{}" or musik_riset == "{}":
    sys.exit("riset.json belum punya blok koreografi/musik, jalankan ulang agen riset")
bible = read("BIBLE.md")
antawecana = read("docs/antawecana-punakawan.md")
palette = read("palette.json", 4000)
key = os.environ.get("GEMINI_API_KEY") or sys.exit("GEMINI_API_KEY belum ada di GitHub Secrets")
MODELS=[m.strip() for m in os.environ.get("GEMINI_MODELS","").split(",") if m.strip()] or \
 ([os.environ["GEMINI_MODEL"]] if os.environ.get("GEMINI_MODEL") and os.environ["GEMINI_MODEL"]!="gemini-2.5-flash" else []) + \
 ["gemini-3.5-flash-lite","gemini-3.1-flash-lite","gemini-3.8-flash",
  "gemini-3.6-flash","gemini-3-flash","gemini-2.5-flash-lite"]
MODELS=list(dict.fromkeys(MODELS))
prompt = f"""Kamu agen 03-storyboard Warung Semar. Ubah naskah jadi shot list visual.
DILARANG mengubah dialog, menambah dialog, membuat render, judul YouTube, deskripsi, tags.
Dialog hanya dirujuk lewat dialog_index, urut dari 0 sesuai naskah.

=== BIBLE ===
{bible}
=== ANTAWECANA PUNAKAWAN ===
{antawecana}
=== PALETTE ===
{palette}
=== KOREOGRAFI DARI RISET (satu-satunya sumber gerak) ===
{koreografi}
=== MUSIK DARI RISET (satu-satunya sumber musik) ===
{musik_riset}
=== NASKAH (satu-satunya sumber dialog) ===
{naskah}

Struktur shot wajib, urut:
1. gunungan_buka: gunungan membuka, kelir warung muncul, tanpa dialog
2. pathet nem: warung normal berlayer, Warga masuk membawa masalah, hook Bagong close-up
3. gara-gara: kekacauan visual pendek, warung goyang, barang jatuh, Bagong jatuh atau salto
4. pathet sanga flashback: layer berubah jadi masa fakta, counter overlay berjalan, perjalanan visual bukan ceramah
5. kritik: Bagong meniru penguasa, pose dan kostum bayangan penguasa, Petruk membela resmi
6. semar_masuk: Semar masuk pelan dan duduk, SFX gumaman "Lo le lo le" TANPA dialog, terpisah dari blegegeg
7. pathet manyura: Semar HHMMM blegegeg, kentut SFX maksimal sekali, parikan Gareng, tembang Mbok Waranggana
8. petak_peta: satu petak peta Nusantara menyala
9. gunungan_tutup: gunungan menutup, tanpa dialog

Aturan:
- Total 22 sampai 28 shot, total durasi 100 sampai 120 detik, sama dengan total naskah kurang lebih 5 detik
- Setiap baris dialog naskah dirujuk tepat satu shot, tidak ada yang hilang, tidak ada yang dobel
- Shot tanpa dialog hanya untuk gunungan_buka, gara-gara visual, flashback visual, semar_masuk, petak_peta, gunungan_tutup. dialog_index diisi null
- Pose memakai pola tokoh_pose, contoh semar_duduk, gareng_pincang_masuk, petruk_menunjuk, bagong_nggleleng, bagong_meniru_penguasa, warga_membawa_fosil
- Gerak WAJIB diambil dari blok koreografi riset: solah per tokoh, dua_tangan, gara_gara, momen_khas. DILARANG mengarang gerak di luar riset
- Tokoh masuk dan keluar disabet dari sisi kelir lalu ditancap, TIDAK fade. Sebut sisi masuknya di gerak
- Dua lengan bergerak: isi tangan_memimpin dan tangan_pendamping per shot dari dua_tangan riset
- Hidung Petruk kaku ikut kepala, TIDAK dianimasikan, jangan tulis gerak hidung
- Keprak dan dhodhog dari riset diisi ke field keprak pada shot masuk, kaget, dan ganti pathet, selain itu kosong
- "Lo le lo le" dan blegegeg TIDAK PERNAH satu shot. Lo le lo le di shot semar_masuk sebagai sfx. Blegegeg di shot dialog Semar, didahului HHMMM, kentut sebagai sfx terpisah di shot yang sama atau sesudahnya
- Kamera sederhana: wide, medium, close_up, insert. Satu gerak kamera per shot: diam, pan_kiri, pan_kanan, zoom_in, zoom_out, goyang_gara_gara
- Layer latar disebut eksplisit: kelir, warung, pohon, bukit, segara_purba, peta, gunungan
- Musik WAJIB dari blok musik riset, sebut jenis gendhingnya persis: talu, ayak_nem, srepeg_nem, sampak, goro_goro, srepeg_sanga, ada_ada, ladrang_manyura, tembang_penutup, ayak_manyura
- gunungan_buka memakai talu lalu ayak_nem, gara-gara memakai goro_goro, gunungan_tutup memakai ayak_manyura
- Sulukan pathetan riset masuk field sfx pada shot pertama tiap pathet

Kembalikan HANYA JSON valid:
{{
  "episode_id": "{a.episode_id}",
  "judul": "{a.judul}",
  "total_durasi_detik": 110, "laras": "dari riset",
  "shots": [
    {{"shot_id": "sh01", "pathet": "nem", "beat": "gunungan_buka", "dialog_index": null,
      "tokoh": [], "pose": "gunungan_terbuka", "gerak": "...", "ekspresi": "...",
      "latar": ["kelir", "gunungan"], "kamera": "wide", "gerak_kamera": "zoom_out",
      "musik": "talu", "sfx": "", "overlay": "", "durasi_detik": 3,
      "tangan_memimpin": "", "tangan_pendamping": "", "keprak": ""}}
  ]
}}
beat visual wajib ada: gunungan_buka, gara-gara, flashback, semar_masuk, petak_peta, gunungan_tutup."""
if a.mode == "perkenalan":
    prompt = f"""Kamu agen 03-storyboard Warung Semar, mode perkenalan short 9:16.
=== NASKAH ===
{naskah}
=== KOREOGRAFI ===
{koreografi}
=== MUSIK ===
{musik_riset}
TEPAT 12 shot urut: sh01 gunungan_buka tanpa dialog, sh02-sh10 sembilan shot dialog dialog_index 0-8 urut, sh11 semar_masuk tanpa dialog sfx Lo le lo le, sh12 gunungan_tutup tanpa dialog.
Tanpa gara-gara, flashback, kritik, petak_peta, blegegeg, kentut.
Tokoh masuk disabet dari sisi kelir, DILARANG fade. Pose pola tokoh_pose.
Gerak khas: Gareng pincang cekot, Petruk menunjuk tangan hidung kaku, Bagong nggleleng.
Latar hanya token: kelir, warung, pohon, gunungan.
Musik: talu, srepeg_nem, ladrang_manyura, tembang_penutup, ayak_manyura. Tanpa goro_goro.
Setiap shot dialog isi tangan_memimpin dan tangan_pendamping, keprak minimal satu shot.
Tokoh utama di tengah frame aman crop vertikal 9:16.
Kembalikan HANYA JSON valid dengan field episode_id, judul, total_durasi_detik 51, laras slendro, shots berisi shot_id, pathet, beat, dialog_index, tokoh, pose, gerak, ekspresi, latar, kamera, gerak_kamera, musik, sfx, overlay, durasi_detik, tangan_memimpin, tangan_pendamping, keprak."""
# PANGKAS SHOT PERKENALAN
if a.mode == "perkenalan" and len(hasil.get("shots", [])) > 13:
    shots_lama = hasil["shots"]; simpan = []
    for i, sh in enumerate(shots_lama):
        if i == 0 or i == len(shots_lama) - 1 or sh.get("dialog_index") is not None or sh.get("beat") == "semar_masuk":
            simpan.append(sh)
    terlihat = set(); bersih = []
    for sh in simpan:
        idx = sh.get("dialog_index")
        if idx is not None:
            if idx in terlihat: continue
            terlihat.add(idx)
        bersih.append(sh)
    hasil["shots"] = bersih[:13]
    for i, sh in enumerate(hasil["shots"], 1): sh["shot_id"] = f"sh{i:02d}"
    print(f"Shot dipangkas {len(shots_lama)} -> {len(hasil['shots'])}")
if a.mode == "perkenalan":
    dialog_tmp = json.loads(naskah).get("dialog", [])
    for sh in hasil.get("shots", []):
        idx = sh.get("dialog_index")
        if isinstance(idx, int) and 0 <= idx < len(dialog_tmp):
            sh["durasi_detik"] = dialog_tmp[idx].get("durasi_detik", 5)
        elif sh.get("beat") == "semar_masuk":
            sh["durasi_detik"] = 3
        else:
            sh["durasi_detik"] = 2
    hasil["total_durasi_detik"] = sum(sh.get("durasi_detik", 0) for sh in hasil.get("shots", []))
(folder / "prompt_storyboard.md").write_text(prompt, encoding="utf-8")
print("Prompt disimpan ke", folder / "prompt_storyboard.md")
hasil=None; last_err=None
for model in MODELS:
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={key}"
    body = json.dumps({"contents": [{"parts": [{"text": prompt}]}], "generationConfig": {"responseMimeType": "application/json", "temperature": 0.5}}).encode()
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
(folder / "storyboard.json").write_text(json.dumps(hasil, indent=2, ensure_ascii=False), encoding="utf-8")
naskah_data = json.loads(naskah)
dialog = naskah_data.get("dialog", [])
lines = [f"# Storyboard {a.episode_id}: {a.judul}", ""]
for s in hasil.get("shots", []):
    idx = s.get("dialog_index")
    teks = ""
    if isinstance(idx, int) and 0 <= idx < len(dialog):
        d = dialog[idx]; teks = f" | {d.get('tokoh')}: {d.get('dialog')}"
    lines.append(f"- **{s.get('shot_id')}** *({s.get('pathet')}, {s.get('beat')}, {s.get('durasi_detik')}d, {s.get('kamera')}/{s.get('gerak_kamera')})* pose={s.get('pose')} latar={','.join(s.get('latar',[]))} musik={s.get('musik')} sfx={s.get('sfx')}{teks}")
    lines.append(f"  gerak: {s.get('gerak','')}")
    if s.get('tangan_memimpin') or s.get('keprak'):
        lines.append(f"  tangan: {s.get('tangan_memimpin','')} | pendamping: {s.get('tangan_pendamping','')} | keprak: {s.get('keprak','')}")
(folder / "storyboard.md").write_text("\n".join(lines), encoding="utf-8")
print("Storyboard ditulis ke", folder)

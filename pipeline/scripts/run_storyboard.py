#!/usr/bin/env python3
"""Agen 03-storyboard Warung Semar. Naskah jadi shot list, bukan render."""
import argparse, json, os, pathlib, re, sys, urllib.request
ROOT = pathlib.Path(__file__).resolve().parents[2]
def read(rel, limit=12000):
    p = ROOT / rel
    return p.read_text(encoding="utf-8")[:limit] if p.exists() else ""
def slug(t): return re.sub(r"[^a-z0-9]+", "-", t.lower()).strip("-")
ap = argparse.ArgumentParser(); ap.add_argument("--episode-id", required=True); ap.add_argument("--judul", required=True); a = ap.parse_args()
folder = ROOT / "episodes" / f"{a.episode_id}-{slug(a.judul)}"
naskah_file = folder / "naskah.json"
if not naskah_file.exists():
    sys.exit(f"naskah.json tidak ditemukan di {folder}, jalankan workflow penulis dulu")
naskah = naskah_file.read_text(encoding="utf-8")
bible = read("BIBLE.md")
antawecana = read("docs/antawecana-punakawan.md")
palette = read("palette.json", 4000)
key = os.environ.get("GEMINI_API_KEY") or sys.exit("GEMINI_API_KEY belum ada di GitHub Secrets")
model = os.environ.get("GEMINI_MODEL", "gemini-2.5-flash")
prompt = f"""Kamu agen 03-storyboard Warung Semar. Ubah naskah jadi shot list visual.
DILARANG mengubah dialog, menambah dialog, membuat render, judul YouTube, deskripsi, tags.
Dialog hanya dirujuk lewat dialog_index, urut dari 0 sesuai naskah.

=== BIBLE ===
{bible}
=== ANTAWECANA PUNAKAWAN ===
{antawecana}
=== PALETTE ===
{palette}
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
- Gerak khas wajib terlihat: Gareng pincang dan tangan cekot, Petruk hidung menunjuk, Bagong nggleleng, Semar duduk berat tangan di perut
- "Lo le lo le" dan blegegeg TIDAK PERNAH satu shot. Lo le lo le di shot semar_masuk sebagai sfx. Blegegeg di shot dialog Semar, didahului HHMMM, kentut sebagai sfx terpisah di shot yang sama atau sesudahnya
- Kamera sederhana: wide, medium, close_up, insert. Satu gerak kamera per shot: diam, pan_kiri, pan_kanan, zoom_in, zoom_out, goyang_gara_gara
- Layer latar disebut eksplisit: kelir, warung, pohon, bukit, segara_purba, peta, gunungan
- Musik per pathet: nem, sanga, manyura, gara_gara, tembang_penutup

Kembalikan HANYA JSON valid:
{{
  "episode_id": "{a.episode_id}",
  "judul": "{a.judul}",
  "total_durasi_detik": 110,
  "shots": [
    {{"shot_id": "sh01", "pathet": "nem", "beat": "gunungan_buka", "dialog_index": null,
      "tokoh": [], "pose": "gunungan_terbuka", "gerak": "...", "ekspresi": "...",
      "latar": ["kelir", "gunungan"], "kamera": "wide", "gerak_kamera": "zoom_out",
      "musik": "nem", "sfx": "", "overlay": "", "durasi_detik": 3}}
  ]
}}
beat visual wajib ada: gunungan_buka, gara-gara, flashback, semar_masuk, petak_peta, gunungan_tutup."""
url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={key}"
body = json.dumps({"contents": [{"parts": [{"text": prompt}]}], "generationConfig": {"responseMimeType": "application/json", "temperature": 0.5}}).encode()
req = urllib.request.Request(url, data=body, headers={"Content-Type": "application/json"})
with urllib.request.urlopen(req, timeout=120) as r:
    data = json.loads(r.read())
hasil = json.loads(data["candidates"][0]["content"]["parts"][0]["text"])
# Kunci durasi: dialog ikut naskah persis, visual dapat sisa jatah
naskah_data = json.loads(naskah)
dialog_naskah = naskah_data.get("dialog", [])
shots = hasil.get("shots", [])
for sh in shots:
    idx = sh.get("dialog_index")
    if isinstance(idx, int) and 0 <= idx < len(dialog_naskah):
        sh["durasi_detik"] = dialog_naskah[idx].get("durasi_detik", 5)
visual = [sh for sh in shots if sh.get("dialog_index") is None]
total_dialog = sum(x.get("durasi_detik", 0) for x in dialog_naskah)
jatah_visual = max(len(visual), 115 - total_dialog)
if visual:
    bobot = [max(1, sh.get("durasi_detik", 2)) for sh in visual]
    skala = jatah_visual / sum(bobot)
    sisa = jatah_visual
    for i, sh in enumerate(visual):
        if i == len(visual) - 1:
            sh["durasi_detik"] = max(1, sisa)
        else:
            sh["durasi_detik"] = max(1, round(bobot[i] * skala))
            sisa -= sh["durasi_detik"]
hasil["total_durasi_detik"] = sum(sh.get("durasi_detik", 0) for sh in shots)
print(f"Durasi dikunci: dialog {total_dialog}d + visual {jatah_visual}d = {hasil['total_durasi_detik']}d, {len(shots)} shot")
(folder / "storyboard.json").write_text(json.dumps(hasil, indent=2, ensure_ascii=False), encoding="utf-8")
dialog = naskah_data.get("dialog", [])
lines = [f"# Storyboard {a.episode_id}: {a.judul}", ""]
for s in hasil.get("shots", []):
    idx = s.get("dialog_index")
    teks = ""
    if isinstance(idx, int) and 0 <= idx < len(dialog):
        d = dialog[idx]; teks = f" | {d.get('tokoh')}: {d.get('dialog')}"
    lines.append(f"- **{s.get('shot_id')}** *({s.get('pathet')}, {s.get('beat')}, {s.get('durasi_detik')}d, {s.get('kamera')}/{s.get('gerak_kamera')})* pose={s.get('pose')} latar={','.join(s.get('latar',[]))} musik={s.get('musik')} sfx={s.get('sfx')}{teks}")
    lines.append(f"  gerak: {s.get('gerak','')}")
(folder / "storyboard.md").write_text("\n".join(lines), encoding="utf-8")
print("Storyboard ditulis ke", folder)

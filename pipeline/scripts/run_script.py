#!/usr/bin/env python3
"""Agen 02-penulis Warung Semar. Riset jadi naskah 110 detik, bukan storyboard."""
import argparse, json, os, pathlib, re, sys, urllib.request
ROOT = pathlib.Path(__file__).resolve().parents[2]
def read(rel, limit=12000):
    p = ROOT / rel
    return p.read_text(encoding="utf-8")[:limit] if p.exists() else ""
def slug(t): return re.sub(r"[^a-z0-9]+", "-", t.lower()).strip("-")
ap = argparse.ArgumentParser(); ap.add_argument("--episode-id", required=True); ap.add_argument("--judul", required=True); a = ap.parse_args()
folder = ROOT / "episodes" / f"{a.episode_id}-{slug(a.judul)}"
riset_file = folder / "riset.json"
if not riset_file.exists():
    sys.exit(f"riset.json tidak ditemukan di {folder}, jalankan workflow riset dulu")
riset = riset_file.read_text(encoding="utf-8")
bible = read("BIBLE.md")
contract = read("pipeline/agents/episode/02-penulis.md")
if not contract:
    for p in (ROOT / "pipeline/agents").rglob("02-penulis*"):
        contract = p.read_text(encoding="utf-8")[:12000]; break
key = os.environ.get("GEMINI_API_KEY") or sys.exit("GEMINI_API_KEY belum ada di GitHub Secrets")
model = os.environ.get("GEMINI_MODEL", "gemini-2.5-flash")
prompt = f"""Kamu agen 02-penulis Warung Semar. Ubah riset jadi naskah episode 110 detik.
DILARANG membuat storyboard, scenes, shot list, judul YouTube, deskripsi, tags.

=== BIBLE ===
{bible}
=== KONTRAK AGEN PENULIS ===
{contract}
=== RISET (satu-satunya sumber fakta) ===
{riset}

Struktur wajib, urut:
1. pathet_nem: warung normal, tamu/warga membawa masalah, Bagong hook persis dari riset, Gareng mitos, Petruk membela versi resmi
2. gara-gara: kekacauan pendek, ditandai beat gara-gara
3. pathet_sanga: perjalanan/flashback ke masa fakta terjadi, counter angka berjalan, Bagong MENIRU penguasa/developer menyuruh pasrah, Petruk membela izin/resmi, Gareng bertanya polos sederhana
4. pathet_manyura: Semar meredakan maksimal 2 baris, parikan dari riset, tembang penutup suara Mbok Waranggana, petak peta menyala, gunungan tutup

Aturan:
- Total 18 sampai 22 baris dialog, total durasi 100 sampai 120 detik
- Bahasa 70% Indonesia, 25% ngoko, 5% krama pura-pura
- Fakta inti tidak dibocorkan Petruk sebagai ceramah textbook di awal
- Semar bicara paling sedikit, hanya di manyura
- Kritik menyerang keadaan, tanpa nama orang nyata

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
beat yang wajib ada: warung_normal, hook, mitos, gara-gara, flashback, kritik, semar, penutup."""
url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={key}"
body = json.dumps({"contents": [{"parts": [{"text": prompt}]}], "generationConfig": {"responseMimeType": "application/json", "temperature": 0.6}}).encode()
req = urllib.request.Request(url, data=body, headers={"Content-Type": "application/json"})
with urllib.request.urlopen(req, timeout=120) as r:
    data = json.loads(r.read())
hasil = json.loads(data["candidates"][0]["content"]["parts"][0]["text"])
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

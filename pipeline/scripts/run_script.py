#!/usr/bin/env python3
"""Agen 02-penulis Warung Semar. Riset jadi naskah 110 detik, bukan storyboard."""
import argparse
import json
import os
import pathlib
import re
import sys
import urllib.error
import urllib.request

ROOT = pathlib.Path(__file__).resolve().parents[2]

# Diurutkan dari kuota RPM/RPD terbesar pada Free Tier AI Studio
DEFAULT_MODELS = [
    "gemini-3.5-flash-lite",
    "gemini-3.1-flash-lite",
    "gemini-3.8-flash",
    "gemini-3.6-flash",
    "gemini-3-flash",
    "gemini-2.5-flash-lite",
]


def read(rel, limit=12000):
    p = ROOT / rel
    return p.read_text(encoding="utf-8")[:limit] if p.exists() else ""


def slug(t):
    return re.sub(r"[^a-z0-9]+", "-", t.lower()).strip("-")


def clean_json_text(text: str) -> str:
    t = text.strip()
    if t.startswith("```"):
        t = re.sub(r"^```(?:json)?\s*", "", t, flags=re.IGNORECASE)
        t = re.sub(r"\s*```$", "", t)
    return t.strip()


def call_gemini_with_fallback(prompt: str, key: str, models: list[str]) -> dict:
    last_err = None
    for model in models:
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={key}"
        body = json.dumps({
            "contents": [{"parts": [{"text": prompt}]}],
            "generationConfig": {
                "responseMimeType": "application/json",
                "temperature": 0.6,
            },
        }).encode("utf-8")
        req = urllib.request.Request(url, data=body, headers={"Content-Type": "application/json"})
        try:
            print(f"Mencoba model Gemini: {model}")
            with urllib.request.urlopen(req, timeout=120) as r:
                data = json.loads(r.read().decode("utf-8"))
            raw_text = data["candidates"][0]["content"]["parts"][0]["text"]
            parsed = json.loads(clean_json_text(raw_text))
            if isinstance(parsed, list) and parsed and isinstance(parsed[0], dict):
                parsed = parsed[0]
            if not isinstance(parsed, dict):
                raise ValueError("Format JSON Gemini bukan object/dict")
            print(f"Berhasil dengan model: {model}")
            return parsed
        except (urllib.error.HTTPError, urllib.error.URLError, KeyError, IndexError, json.JSONDecodeError, ValueError) as e:
            print(f"Model {model} gagal ({e}), lanjut ke model cadangan...")
            last_err = e
    raise RuntimeError(f"Semua model Gemini gagal: {last_err}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--episode-id", required=True)
    ap.add_argument("--judul", required=True)
    a = ap.parse_args()

    folder = ROOT / "episodes" / f"{a.episode_id}-{slug(a.judul)}"
    riset_file = folder / "riset.json"
    if not riset_file.exists():
        sys.exit(f"riset.json tidak ditemukan di {folder}, jalankan workflow riset dulu")

    riset = riset_file.read_text(encoding="utf-8")
    bible = read("BIBLE.md")
    antawecana = read("docs/antawecana-punakawan.md")
    contract = read("pipeline/agents/episode/02-penulis.md")
    if not contract:
        for p in (ROOT / "pipeline/agents").rglob("02-penulis*"):
            contract = p.read_text(encoding="utf-8")[:12000]
            break

    key = os.environ.get("GEMINI_API_KEY", "").strip()
    if not key:
        sys.exit("GEMINI_API_KEY belum ada di GitHub Secrets")

    env_models = os.environ.get("GEMINI_MODELS", "").strip()
    models = [m.strip() for m in env_models.split(",") if m.strip()] if env_models else DEFAULT_MODELS

    prompt = f"""Kamu agen 02-penulis Warung Semar. Ubah riset jadi naskah episode 110 detik.
DILARANG membuat storyboard, scenes, shot list, judul YouTube, deskripsi, tags.

=== BIBLE ===
{bible}
=== ANTAWECANA PUNAKAWAN ===
{antawecana}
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
- Total WAJIB 18 sampai 24 baris dialog, total durasi 100 sampai 120 detik
- Bahasa 70% Indonesia, 25% ngoko, 5% krama pura-pura
- Fakta inti tidak dibocorkan Petruk sebagai ceramah textbook di awal
- Semar bicara paling sedikit, hanya di manyura
- Kritik menyerang keadaan, tanpa nama orang nyata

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
- Penanda khas satu per tokoh: Gareng "nggih, nggih", Petruk "lho/lha", Bagong nggleleng. Kentut Semar maksimal sekali.

Kembalikan HANYA JSON valid:
{{
  "episode_id": "{a.episode_id}",
  "judul": "{a.judul}",
  "total_durasi_detik": 110,
  "counter": "teks counter angka, atau Jutaan tahun lalu bila riset tidak menyebut angka",
  "parikan": "parikan persis dari riset",
  "tembang_penutup": "tembang penutup Mbok Waranggana",
  "petak_peta": 1,
  "dialog": [
    {{"pathet": "nem", "beat": "warung_normal", "tokoh": "Bagong", "register": "heboh", "dialog": "...", "durasi_detik": 4}}
  ]
}}
beat yang wajib ada: warung_normal, tamu, hook, mitos, gara-gara, flashback, kritik, semar, parikan, penutup."""

    hasil = call_gemini_with_fallback(prompt, key, models)
    for attempt in range(2):
        dialog_list = hasil.get("dialog", [])
        jml = len(dialog_list)
        total_durasi = sum(int(x.get("durasi_detik") or 0) for x in dialog_list if isinstance(x, dict))
        if 18 <= jml <= 24 and 100 <= total_durasi <= 120:
            break
        print(f"Dialog {jml} baris ({total_durasi} detik), meminta revisi otomatis ke-{attempt + 1}...")
        revisi_prompt = (
            f"Berikut draf JSON naskah yang kamu buat:\n{json.dumps(hasil, ensure_ascii=False)}\n\n"
            f"Masalah: jumlah elemen 'dialog' sekarang {jml} baris (wajib 18-24) dan total durasi_detik "
            f"sekarang {total_durasi} detik (wajib 100-120 detik). "
            f"Sesuaikan durasi_detik tiap baris (dan/atau jumlah baris) sehingga totalnya tepat 105-115 detik "
            f"dan jumlah baris 18-24, tanpa melanggar KUNCI KERAS (counter, hook_bagong persis, "
            f"Bagong kritik register meniru_penguasa, Warga beat tamu di nem, parikan milik Gareng di manyura, "
            f"Semar maksimal 2 baris di manyura dengan 'HHMMM... Blegegeg Ugeg Ugeg Sakdulito Mhell Mhell.' tanpa 'lo le', "
            f"tanpa kata 'Kang'/'nduk'/'anak prabu'/'mblegedug')."
        )
        hasil = call_gemini_with_fallback(revisi_prompt, key, models)

    (folder / "naskah.json").write_text(json.dumps(hasil, indent=2, ensure_ascii=False), encoding="utf-8")
    lines = [f"# Naskah {a.episode_id}: {a.judul}", "", f"Counter: {hasil.get('counter','')}", ""]
    pathet = None
    for d in hasil.get("dialog", []):
        if d.get("pathet") != pathet:
            pathet = d.get("pathet")
            lines += [f"## pathet_{pathet}", ""]
        lines.append(f"- **{d.get('tokoh')}** *({d.get('register')}, {d.get('beat')}, {d.get('durasi_detik')}d)*: {d.get('dialog')}")
    lines += [
        "",
        "## Parikan",
        hasil.get("parikan", ""),
        "",
        "## Tembang Penutup",
        hasil.get("tembang_penutup", ""),
        "",
        f"Petak peta: {hasil.get('petak_peta','')}",
    ]
    (folder / "naskah.md").write_text("\n".join(lines), encoding="utf-8")
    print("Naskah ditulis ke", folder)


if __name__ == "__main__":
    main()

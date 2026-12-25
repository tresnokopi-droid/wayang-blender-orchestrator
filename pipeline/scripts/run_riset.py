#!/usr/bin/env python3
"""Agen 01-riset Warung Semar. Hanya riset, bukan naskah, bukan storyboard.

Riset keluar tiga blok: fakta, koreografi sabet wayang sebenarnya,
dan musik gamelan per pathet. Storyboard memakai blok itu, tidak mengarang.
"""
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
    "gemini-3.5-flash-lite",  # 15 RPM | 250K TPM | 500 RPD
    "gemini-3.1-flash-lite",  # 15 RPM | 250K TPM | 500 RPD
    "gemini-3.8-flash",       # 5 RPM  | 250K TPM | 20 RPD
    "gemini-3.6-flash",       # 5 RPM  | 250K TPM | 20 RPD
    "gemini-3-flash",         # 5 RPM  | 250K TPM | 20 RPD
    "gemini-2.5-flash-lite",  # 10 RPM | 250K TPM | 20 RPD
]


def read(rel, limit=12000):
    p = ROOT / rel
    return p.read_text(encoding="utf-8")[:limit] if p.exists() else f"[{rel} tidak ditemukan]"


def slug(text):
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")


def clean_json_text(text: str) -> str:
    """Bersihkan pembungkus markdown ```json ... ``` bila ada."""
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
                "temperature": 0.4,
            },
        }).encode("utf-8")
        req = urllib.request.Request(url, data=body, headers={"Content-Type": "application/json"})
        try:
            print(f"Mencoba model Gemini: {model}")
            with urllib.request.urlopen(req, timeout=120) as r:
                data = json.loads(r.read().decode("utf-8"))
            raw_text = data["candidates"][0]["content"]["parts"][0]["text"]
            parsed = json.loads(clean_json_text(raw_text))
            print(f"Berhasil dengan model: {model}")
            return parsed
        except (urllib.error.HTTPError, urllib.error.URLError, KeyError, IndexError, json.JSONDecodeError) as e:
            print(f"Model {model} gagal ({e}), lanjut ke model cadangan...")
            last_err = e
    raise RuntimeError(f"Semua model Gemini gagal: {last_err}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--episode-id", required=True)
    ap.add_argument("--judul", required=True)
    ap.add_argument("--topik", required=True)
    ap.add_argument("--fakta-awal", required=True)
    a = ap.parse_args()

    key = os.environ.get("GEMINI_API_KEY", "").strip()
    if not key:
        sys.exit("GEMINI_API_KEY belum ada di GitHub Secrets")

    # Bisa di-override via GitHub Variable GEMINI_MODELS (pisahkan koma)
    env_models = os.environ.get("GEMINI_MODELS", "").strip()
    if env_models:
        models = [m.strip() for m in env_models.split(",") if m.strip()]
    else:
        single = os.environ.get("GEMINI_MODEL", "").strip()
        models = ([single] + [m for m in DEFAULT_MODELS if m != single]) if single else DEFAULT_MODELS

    bible = read("BIBLE.md")
    antawecana = read("docs/antawecana-punakawan.md", 6000)
    literasi = read("docs/literasi-punakawan.md", 4000)
    outline = read("docs/musim-01-outline.md")
    contract = read("pipeline/agents/episode/01-riset.md")
    if "tidak ditemukan" in contract:
        for p in (ROOT / "pipeline/agents").rglob("01-riset*"):
            contract = p.read_text(encoding="utf-8")[:12000]
            break
    # acuan sabet dan musik bila sudah ada di repo
    acuan_koreo = read("docs/koreografi-sabet.md")
    acuan_musik = read("docs/musik-gamelan.md")

    prompt = f"""Kamu agen 01-riset Warung Semar. Tugasmu HANYA riset satu episode.
DILARANG membuat narasi, naskah dialog lengkap, storyboard, scenes,
judul YouTube, deskripsi, tags, atau metadata publish. Itu gate lain.

=== BIBLE ===
{bible}
=== LITERASI PUNAKAWAN (pakem mengikat) ===
{literasi}
=== ANTAWECANA PUNAKAWAN ===
{antawecana}

=== OUTLINE MUSIM ===
{outline}

=== KONTRAK AGEN RISET ===
{contract}

=== ACUAN KOREOGRAFI SABET ===
{acuan_koreo}

=== ACUAN MUSIK GAMELAN ===
{acuan_musik}

=== EPISODE ===
episode_id: {a.episode_id}
judul: {a.judul}
topik: {a.topik}
fakta_awal dari tracker: {a.fakta_awal}

Struktur kritik wajib: Bagong meniru penguasa, Petruk membela versi resmi,
Gareng bertanya polos, Semar mengembalikan ke rakyat kecil.
Kritik menyerang keadaan, tidak menyebut nama orang nyata.

ATURAN KETAT (WAJIB DIIKUTI):
1. SUMBER: Dilarang mengarang judul buku atau jurnal generik. Sebutkan lokasi/formasi geologi nyata yang terdokumentasi beserta nama lembaganya (mis. Badan Geologi, BRIN, Museum Geologi, dll.), tahun/periode, atau referensi spesifik yang bisa diverifikasi.
2. PARIKAN: Wajib 2 baris (sampiran & isi) dengan rima akhir yang cocok (pola a-a atau a-b-a-b). Sampiran bertema warung/kopi/keseharian, isi nyambung ke topik episode.
3. HOOK BAGONG: Maksimal 8 kata (durasi ucap ~3-4 detik). Lucu, nyeleneh, ceplas-ceplos. DILARANG membocorkan penjelasan fakta ilmiahnya di hook (itu tugas Petruk/Semar nanti).
4. KOREOGRAFI: Riset sabet wayang kulit sebenarnya, bukan gerak kartun.
   - Tokoh masuk dan keluar disabet dari sisi kelir lalu ditancap, TIDAK fade.
   - Dua lengan digerakkan dua cempurit: sebut tangan mana yang memimpin
     dan tangan satunya melakukan apa, per momen.
   - Solah per watak: Gareng pincang, tangan cekot, mata juling;
     Petruk lincah, hidung panjang kaku ikut kepala, TIDAK dianimasikan sendiri; Bagong nggleleng,
     badan bulat bergoyang; Semar berat, pelan, tangan di perut.
   - Sebut isyarat keprak dan dhodhog untuk menandai masuk, kaget,
     dan pergantian adegan.
   - Gara-gara memakai jogedan dan gerak panik, bukan sekadar goyang layar.
5. MUSIK: Riset gamelan pakeliran per pathet, sebut jenis gendhingnya,
   BUKAN judul rekaman dalang tertentu (hak cipta). Urutan wajib:
   talu pembuka, ayak-ayak nem, srepeg nem, sampak untuk tegang,
   goro-goro penanda masuk sanga, srepeg sanga, ada-ada dialog panas,
   ladrang atau ketawang manyura, tembang waranggana,
   ayak-ayak manyura penutup. Sulukan pathetan di tiap pergantian pathet.
   Laras sebut pelog atau slendro beserta alasannya untuk episode ini.

Kembalikan HANYA JSON valid, tanpa markdown, dengan field persis ini:
{{
  "episode_id": "{a.episode_id}",
  "judul": "{a.judul}",
  "fakta_inti": "satu fakta inti saja",
  "sumber": ["Nama lembaga/formasi/dokumen nyata + lokasi + tahun/tautan bila ada"],
  "mitos_awal": "mitos atau anggapan salah di awal episode",
  "kritik_sosial": "satu kritik keadaan, tanpa nama orang nyata",
  "parikan_awal": "baris 1 sampiran (warung/kopi), baris 2 isi (nyambung topik & berima)",
  "hook_bagong": "maksimal 8 kata, tanpa bocoran fakta",
  "petak_peta": 1,
  "koreografi": {{
    "masuk_keluar": "cara tokoh masuk dari sisi kelir dan ditancap, urutan siapa dulu",
    "dua_tangan": "tangan memimpin dan tangan pendamping per momen utama",
    "solah": {{
      "Gareng": "solah khas Gareng di episode ini",
      "Petruk": "solah khas Petruk di episode ini",
      "Bagong": "solah khas Bagong, termasuk saat meniru penguasa",
      "Semar": "solah khas Semar saat masuk manyura"
    }},
    "gara_gara": "jogedan dan gerak panik saat gara-gara",
    "keprak_dhodhog": ["isyarat ketukan dan momen pakainya"],
    "momen_khas": ["momen gerak khusus episode ini, mis. menunjuk lapisan tanah"]
  }},
  "musik": {{
    "laras": "pelog atau slendro + alasan",
    "pembuka": "gendhing talu dan ayak-ayak nem, suasana dan durasi kasar",
    "nem": "srepeg nem dan sampak, kapan dipakai",
    "goro_goro": "musik goro-goro penanda sanga, suasana dan durasi kasar",
    "sanga": "srepeg sanga dan ada-ada, kapan dipakai",
    "manyura": "ladrang/ketawang dan tembang waranggana",
    "penutup": "ayak-ayak manyura saat gunungan tutup",
    "sulukan": ["pathetan nem/sanga/manyura dan momennya"],
    "sfx": ["keprak, dhodhog, angin kelir, dan sfx khas episode ini"]
  }}
}}"""

    hasil = call_gemini_with_fallback(prompt, key, models)

    # blok baru wajib ada, kalau kosong riset dianggap gagal gate
    for blok, isi in (("koreografi", ("masuk_keluar", "dua_tangan", "solah", "gara_gara")),
                      ("musik", ("laras", "pembuka", "goro_goro", "penutup"))):
        data = hasil.get(blok)
        if not isinstance(data, dict) or any(not data.get(k) for k in isi):
            sys.exit(f"Blok {blok} kosong atau tidak lengkap, riset ditolak")

    folder = ROOT / "episodes" / f"{a.episode_id}-{slug(a.judul)}"
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "riset.json").write_text(json.dumps(hasil, indent=2, ensure_ascii=False), encoding="utf-8")
    kor = hasil.get("koreografi", {})
    solah = kor.get("solah", {})
    mus = hasil.get("musik", {})
    md = f"""# Riset {a.episode_id}: {a.judul}

## Fakta inti
{hasil.get('fakta_inti','')}

## Sumber
""" + "\n".join(f"- {s}" for s in hasil.get("sumber", [])) + f"""

## Mitos awal
{hasil.get('mitos_awal','')}

## Kritik sosial
{hasil.get('kritik_sosial','')}

## Parikan awal
{hasil.get('parikan_awal','')}

## Hook Bagong
{hasil.get('hook_bagong','')}

## Petak peta
{hasil.get('petak_peta','')}

## Koreografi sabet
- Masuk/keluar: {kor.get('masuk_keluar','')}
- Dua tangan: {kor.get('dua_tangan','')}
- Gara-gara: {kor.get('gara_gara','')}

### Solah per tokoh
""" + "\n".join(f"- **{t}**: {solah.get(t,'')}" for t in ("Gareng", "Petruk", "Bagong", "Semar")) + """

### Keprak dan dhodhog
""" + "\n".join(f"- {s}" for s in kor.get("keprak_dhodhog", [])) + """

### Momen khas
""" + "\n".join(f"- {s}" for s in kor.get("momen_khas", [])) + f"""

## Musik gamelan
- Laras: {mus.get('laras','')}
- Pembuka: {mus.get('pembuka','')}
- Nem: {mus.get('nem','')}
- Goro-goro: {mus.get('goro_goro','')}
- Sanga: {mus.get('sanga','')}
- Manyura: {mus.get('manyura','')}
- Penutup: {mus.get('penutup','')}

### Sulukan
""" + "\n".join(f"- {s}" for s in mus.get("sulukan", [])) + """

### SFX
""" + "\n".join(f"- {s}" for s in mus.get("sfx", [])) + "\n"
    (folder / "riset.md").write_text(md, encoding="utf-8")
    print("Riset ditulis ke", folder)


if __name__ == "__main__":
    main()

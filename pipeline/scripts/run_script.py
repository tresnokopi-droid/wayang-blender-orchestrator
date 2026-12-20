#!/usr/bin/env python3
"""Agen 02-script Warung Semar. Membaca riset.json -> naskah dialog Punakawan."""
import argparse
import json
import os
import pathlib
import re
import sys
import urllib.error
import urllib.request

ROOT = pathlib.Path(__file__).resolve().parents[2]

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
    return p.read_text(encoding="utf-8")[:limit] if p.exists() else f"[{rel} tidak ditemukan]"


def clean_json_text(text: str) -> str:
    t = text.strip()
    if t.startswith("```"):
        t = re.sub(r"^```(?:json)?\s*", "", t, flags=re.IGNORECASE)
        t = re.sub(r"\s*```$", "", t)
    return t.strip()


def call_gemini_with_fallback(prompt: str, key: str, models: list[str]) -> dict:
    last_err = None
    for model in models:
        #!/usr/bin/env python3
"""Agen 02-script Warung Semar. Membaca riset.json -> naskah dialog Punakawan."""
import argparse
import json
import os
import pathlib
import re
import sys
import urllib.error
import urllib.request

ROOT = pathlib.Path(__file__).resolve().parents[2]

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
    return p.read_text(encoding="utf-8")[:limit] if p.exists() else f"[{rel} tidak ditemukan]"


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
            print(f"Berhasil dengan model: {model}")
            return parsed
        except (urllib.error.HTTPError, urllib.error.URLError, KeyError, IndexError, json.JSONDecodeError) as e:
            print(f"Model {model} gagal ({e}), lanjut ke model cadangan...")
            last_err = e
    raise RuntimeError(f"Semua model Gemini gagal: {last_err}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--episode-id", required=True)
    a = ap.parse_args()

    key = os.environ.get("GEMINI_API_KEY", "").strip()
    if not key:
        sys.exit("GEMINI_API_KEY belum ada di GitHub Secrets")

    env_models = os.environ.get("GEMINI_MODELS", "").strip()
    models = [m.strip() for m in env_models.split(",") if m.strip()] if env_models else DEFAULT_MODELS

    files = list((ROOT / "episodes").glob(f"{a.episode_id}-*/riset.json"))
    if not files:
        sys.exit(f"riset.json untuk {a.episode_id} tidak ditemukan")
    folder = files[0].parent
    riset = json.loads(files[0].read_text(encoding="utf-8"))

    bible = read("BIBLE.md")
    contract = read("pipeline/agents/episode/02-script.md")
    if "tidak ditemukan" in contract:
        for p in (ROOT / "pipeline/agents").rglob("02-script*"):
            contract = p.read_text(encoding="utf-8")[:12000]
            break

    prompt = f"""Kamu agen 02-script Warung Semar. Tugasmu HANYA menulis naskah dialog Punakawan berdasarkan riset.json.
DILARANG membuat storyboard visual, prompt gambar/video, metadata YouTube (judul/deskripsi/tags). Itu gate lain.

=== BIBLE ===
{bible}

=== KONTRAK AGEN SCRIPT ===
{contract}

=== RISET (WAJIB DIIKUTI) ===
{json.dumps(riset, ensure_ascii=False, indent=2)}

ATURAN WAJIB:
1. Gunakan struktur babak: pathet_nem (hook & mitos awal), pathet_sanga (gara-gara, debat, fakta inti & kritik sosial), pathet_manyura (resolusi, parikan/tembang penutup).
2. Wajib ada 4 tokoh: Bagong (hook 4 detik pertama, nyeleneh, meniru penguasa), Gareng (tanya polos), Petruk (membela versi resmi / jelaskan fakta), Semar (meredakan & kembalikan ke rakyat kecil).
3. Baris pertama dialog di pathet_nem WAJIB dari Bagong menggunakan hook_bagong dari riset.json.
4. Sertakan parikan_awal dari riset.json di dalam dialog.
5. Jangan melenceng dari fakta_inti dan kritik_sosial di riset.json.

Kembalikan HANYA JSON valid tanpa markdown dengan struktur persis:
{{
  "episode_id": "{riset['episode_id']}",
  "judul": "{riset['judul']}",
  "durasi_target_detik": 90,
  "petak_peta": {riset.get('petak_peta', 1)},
  "dialog": [
    {{
      "line": 1,
      "babak": "pathet_nem",
      "tokoh": "Bagong",
      "teks": "...",
      "nada": "heboh/polos/resmi/tenang",
      "catatan": "opsional"
    }}
  ],
  "tembang_penutup": "1-2 baris penutup"
}}"""

    hasil = call_gemini_with_fallback(prompt, key, models)
    (folder / "script.json").write_text(json.dumps(hasil, indent=2, ensure_ascii=False), encoding="utf-8")

    lines_md = [f"# Naskah {hasil.get('episode_id')}: {hasil.get('judul')}\n"]
    cur_babak = None
    for d in hasil.get("dialog", []):
        if d.get("babak") != cur_babak:
            cur_babak = d.get("babak")
            lines_md.append(f"\n## {cur_babak}\n")
        lines_md.append(f"- **{d.get('tokoh')}** *({d.get('nada','')})*: {d.get('teks')}")
    lines_md.append(f"\n## Tembang Penutup\n{hasil.get('tembang_penutup','')}\n")
    (folder / "script.md").write_text("\n".join(lines_md), encoding="utf-8")
    print("Naskah ditulis ke", folder)


if __name__ == "__main__":
    main()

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
            print(f"Berhasil dengan model: {model}")
            return parsed
        except (urllib.error.HTTPError, urllib.error.URLError, KeyError, IndexError, json.JSONDecodeError) as e:
            print(f"Model {model} gagal ({e}), lanjut ke model cadangan...")
            last_err = e
    raise RuntimeError(f"Semua model Gemini gagal: {last_err}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--episode-id", required=True)
    a = ap.parse_args()

    key = os.environ.get("GEMINI_API_KEY", "").strip()
    if not key:
        sys.exit("GEMINI_API_KEY belum ada di GitHub Secrets")

    env_models = os.environ.get("GEMINI_MODELS", "").strip()
    models = [m.strip() for m in env_models.split(",") if m.strip()] if env_models else DEFAULT_MODELS

    files = list((ROOT / "episodes").glob(f"{a.episode_id}-*/riset.json"))
    if not files:
        sys.exit(f"riset.json untuk {a.episode_id} tidak ditemukan")
    folder = files[0].parent
    riset = json.loads(files[0].read_text(encoding="utf-8"))

    bible = read("BIBLE.md")
    contract = read("pipeline/agents/episode/02-script.md")
    if "tidak ditemukan" in contract:
        for p in (ROOT / "pipeline/agents").rglob("02-script*"):
            contract = p.read_text(encoding="utf-8")[:12000]
            break

    prompt = f"""Kamu agen 02-script Warung Semar. Tugasmu HANYA menulis naskah dialog Punakawan berdasarkan riset.json.
DILARANG membuat storyboard visual, prompt gambar/video, metadata YouTube (judul/deskripsi/tags). Itu gate lain.

=== BIBLE ===
{bible}

=== KONTRAK AGEN SCRIPT ===
{contract}

=== RISET (WAJIB DIIKUTI) ===
{json.dumps(riset, ensure_ascii=False, indent=2)}

ATURAN WAJIB:
1. Gunakan struktur babak: pathet_nem (hook & mitos awal), pathet_sanga (gara-gara, debat, fakta inti & kritik sosial), pathet_manyura (resolusi, parikan/tembang penutup).
2. Wajib ada 4 tokoh: Bagong (hook 4 detik pertama, nyeleneh, meniru penguasa), Gareng (tanya polos), Petruk (membela versi resmi / jelaskan fakta), Semar (meredakan & kembalikan ke rakyat kecil).
3. Baris pertama dialog di pathet_nem WAJIB dari Bagong menggunakan hook_bagong dari riset.json.
4. Sertakan parikan_awal dari riset.json di dalam dialog.
5. Jangan melenceng dari fakta_inti dan kritik_sosial di riset.json.

Kembalikan HANYA JSON valid tanpa markdown dengan struktur persis:
{{
  "episode_id": "{riset['episode_id']}",
  "judul": "{riset['judul']}",
  "durasi_target_detik": 90,
  "petak_peta": {riset.get('petak_peta', 1)},
  "dialog": [
    {{
      "line": 1,
      "babak": "pathet_nem",
      "tokoh": "Bagong",
      "teks": "...",
      "nada": "heboh/polos/resmi/tenang",
      "catatan": "opsional"
    }}
  ],
  "tembang_penutup": "1-2 baris penutup"
}}"""

    hasil = call_gemini_with_fallback(prompt, key, models)
    (folder / "script.json").write_text(json.dumps(hasil, indent=2, ensure_ascii=False), encoding="utf-8")

    lines_md = [f"# Naskah {hasil.get('episode_id')}: {hasil.get('judul')}\n"]
    cur_babak = None
    for d in hasil.get("dialog", []):
        if d.get("babak") != cur_babak:
            cur_babak = d.get("babak")
            lines_md.append(f"\n## {cur_babak}\n")
        lines_md.append(f"- **{d.get('tokoh')}** *({d.get('nada','')})*: {d.get('teks')}")
    lines_md.append(f"\n## Tembang Penutup\n{hasil.get('tembang_penutup','')}\n")
    (folder / "script.md").write_text("\n".join(lines_md), encoding="utf-8")
    print("Naskah ditulis ke", folder)


if __name__ == "__main__":
    main()

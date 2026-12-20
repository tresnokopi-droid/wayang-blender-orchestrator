#!/usr/bin/env python3
"""Agen 03-storyboard Warung Semar. Naskah jadi shot list, bukan render."""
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
                "temperature": 0.5,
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
    naskah_file = folder / "naskah.json"
    if not naskah_file.exists():
        sys.exit(f"naskah.json tidak ditemukan di {folder}, jalankan workflow penulis dulu")

    naskah = naskah_file.read_text(encoding="utf-8")
    naskah_data = json.loads(naskah)
    dialog = naskah_data.get("dialog", [])
    jml_dialog = len(dialog)

    bible = read("BIBLE.md")
    antawecana = read("docs/antawecana-punakawan.md")
    palette = read("palette.json", 4000)

    key = os.environ.get("GEMINI_API_KEY", "").strip()
    if not key:
        sys.exit("GEMINI_API_KEY belum ada di GitHub Secrets")

    env_models = os.environ.get("GEMINI_MODELS", "").strip()
    models = [m.strip() for m in env_models.split(",") if m.strip()] if env_models else DEFAULT_MODELS

    prompt = f"""Kamu agen 03-storyboard Warung Semar. Ubah naskah jadi shot list visual.
DILARANG mengubah dialog, menambah dialog, membuat render, judul YouTube, deskripsi, tags.
Dialog hanya dirujuk lewat dialog_index, urut dari 0 sampai {jml_dialog - 1} sesuai naskah.

=== BIBLE ===
{bible}
=== ANTAWECANA PUNAKAWAN ===
{antawecana}
=== PALETTE ===
{palette}
=== NASKAH (satu-satunya sumber dialog, total {jml_dialog} baris: index 0..{jml_dialog - 1}) ===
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
- Setiap baris dialog naskah (0 sampai {jml_dialog - 1}) dirujuk tepat satu shot, tidak ada yang hilang, tidak ada yang dobel
- Shot tanpa dialog hanya untuk gunungan_buka, gara-gara visual, flashback visual, semar_masuk, petak_peta, gunungan_tutup. dialog_index diisi null
- Pose memakai pola tokoh_pose (huruf kecil dan garis bawah saja), contoh: gunungan_terbuka, semar_duduk, gareng_pincang_masuk, petruk_menunjuk, bagong_nggleleng, bagong_meniru_penguasa, warga_membawa_fosil
- Gerak khas wajib terlihat: Gareng pincang dan tangan cekot, Petruk hidung menunjuk, Bagong nggleleng, Semar duduk berat tangan di perut
- "Lo le lo le" dan blegegeg TIDAK PERNAH satu shot. Lo le lo le di shot semar_masuk sebagai sfx. Blegegeg di shot dialog Semar, didahului HHMMM, kentut sebagai sfx maksimal sekali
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

    hasil = call_gemini_with_fallback(prompt, key, models)
    for attempt in range(2):
        shots = hasil.get("shots", [])
        jml_shot = len(shots)
        total_durasi = sum(int(s.get("durasi_detik") or 0) for s in shots if isinstance(s, dict))
        refs = [s.get("dialog_index") for s in shots if isinstance(s, dict) and s.get("dialog_index") is not None]
        if 22 <= jml_shot <= 28 and 100 <= total_durasi <= 120 and sorted(refs) == list(range(jml_dialog)):
            break
        print(f"Storyboard {jml_shot} shot ({total_durasi}d), refs={len(refs)}/{jml_dialog}. Revisi otomatis ke-{attempt + 1}...")
        revisi_prompt = (
            f"Berikut draf JSON storyboard yang kamu buat:\n{json.dumps(hasil, ensure_ascii=False)}\n\n"
            f"Masalah: jumlah shot sekarang {jml_shot} (wajib 22-28), total durasi {total_durasi} detik (wajib 100-120), "
            f"dan dialog_index yang dirujuk sekarang {sorted(refs)} padahal wajib TEPAT 0 sampai {jml_dialog - 1} masing-masing satu kali. "
            f"Perbaiki draf tersebut tanpa melanggar aturan (shot pertama gunungan_buka, terakhir gunungan_tutup, "
            f"semar_masuk tanpa dialog dengan sfx 'Lo le lo le' terpisah dari blegegeg, kentut maksimal sekali, "
            f"gerak khas nggleleng/pincang/menunjuk ada, pose pola tokoh_pose huruf kecil)."
        )
        hasil = call_gemini_with_fallback(revisi_prompt, key, models)

    (folder / "storyboard.json").write_text(json.dumps(hasil, indent=2, ensure_ascii=False), encoding="utf-8")
    lines = [f"# Storyboard {a.episode_id}: {a.judul}", ""]
    for s in hasil.get("shots", []):
        idx = s.get("dialog_index")
        teks = ""
        if isinstance(idx, int) and 0 <= idx < len(dialog):
            d = dialog[idx]
            teks = f" | {d.get('tokoh')}: {d.get('dialog')}"
        lines.append(
            f"- **{s.get('shot_id')}** *({s.get('pathet')}, {s.get('beat')}, {s.get('durasi_detik')}d, "
            f"{s.get('kamera')}/{s.get('gerak_kamera')})* pose={s.get('pose')} latar={','.join(s.get('latar',[]))} "
            f"musik={s.get('musik')} sfx={s.get('sfx')}{teks}"
        )
        lines.append(f"  gerak: {s.get('gerak','')}")
    (folder / "storyboard.md").write_text("\n".join(lines), encoding="utf-8")
    print("Storyboard ditulis ke", folder)


if __name__ == "__main__":
    main()

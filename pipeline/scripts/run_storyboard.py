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

VALID_LATAR = {"kelir", "warung", "pohon", "bukit", "segara_purba", "peta", "gunungan"}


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
    counter_teks = str(naskah_data.get("counter", "Jutaan tahun lalu"))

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
=== PALETTE (HANYA REFERENSI WARNA, DILARANG DIMASUKKAN KE FIELD latar) ===
{palette}
=== NASKAH (satu-satunya sumber dialog, total {jml_dialog} baris: index 0..{jml_dialog - 1}) ===
{naskah}

Struktur shot wajib, urut:
1. gunungan_buka: gunungan membuka, kelir warung muncul, tanpa dialog (2-3 detik)
2. pathet nem: warung normal berlayer, Warga masuk membawa masalah, hook Bagong close-up
3. gara-gara: kekacauan visual pendek, warung goyang, barang jatuh, Bagong jatuh atau salto
4. pathet sanga flashback: layer berubah jadi segara_purba/masa fakta, overlay counter "{counter_teks}" WAJIB muncul di SEMUA shot flashback, visual menampilkan perjalanan (ikan hidup berenang, lalu lapisan tanah/batu terangkat menjadi gunung/bukit)
5. kritik: ada transisi balik dari flashback ke warung; Bagong meniru penguasa dengan pose WAJIB "bagong_meniru_penguasa", Petruk membela resmi
6. semar_masuk: Semar masuk pelan dan duduk, SFX gumaman "Lo le lo le" TANPA dialog, terpisah dari blegegeg (2-3 detik)
7. pathet manyura: Semar HHMMM blegegeg (gerak: menunduk lalu menatap tenang, BUKAN menatap tajam), kentut SFX maksimal sekali, parikan Gareng, tembang Mbok Waranggana (warung wide, semua Punakawan diam mendengarkan, BUKAN kelir_warung kosong)
8. petak_peta: satu petak peta Nusantara menyala (2-3 detik)
9. gunungan_tutup: gunungan menutup, tanpa dialog (2-3 detik)

KUNCI KERAS (melanggar satu saja ditolak validator):
- Total 22 sampai 28 shot, total durasi 100 sampai 120 detik
- Shot dialog (dialog_index != null) WAJIB memiliki durasi_detik PERSIS SAMA dengan durasi_detik baris dialog di naskah.json. Jangan dipadatkan atau dipotong!
- Shot tanpa dialog (gunungan_buka, gara-gara visual, flashback visual, semar_masuk, petak_peta, gunungan_tutup) dibuat ringkas (2-3 detik) agar total durasi tetap <= 120 detik
- Setiap baris dialog naskah (0 sampai {jml_dialog - 1}) dirujuk tepat satu shot, tidak ada yang hilang, tidak ada yang dobel
- Semua shot dengan beat "flashback" WAJIB mengisi field "overlay" dengan teks counter (contoh: "{counter_teks}")
- Shot beat "kritik" dengan tokoh Bagong WAJIB memakai pose "bagong_meniru_penguasa"
- Field "latar" HANYA BOLEH berisi nama layer dari daftar sah: kelir, warung, pohon, bukit, segara_purba, peta, gunungan. DILARANG KERAS memasukkan nama warna palette seperti emas_gunungan, daun_sage, tanah_kayu, lumpur_bahaya, langit_pucat ke dalam "latar"!
- Variasi pose agar tidak terasa diam: jangan ulang pose yang sama terus. Gunakan pose tokoh_pose huruf kecil dan garis bawah saja, contoh: gareng_pincang_duduk, gareng_berpikir, gareng_panik, petruk_menunjuk, petruk_menyangkal, bagong_nggleleng, bagong_salto, bagong_meniru_penguasa, semar_duduk, punakawan_diam_mendengarkan
- Gerak khas wajib terlihat: Gareng pincang dan tangan cekot, Petruk hidung menunjuk, Bagong nggleleng, Semar duduk berat tangan di perut menunduk lalu menatap tenang
- "Lo le lo le" dan blegegeg TIDAK PERNAH satu shot. Lo le lo le di shot semar_masuk sebagai sfx. Blegegeg di shot dialog Semar, didahului HHMMM, kentut sebagai sfx maksimal sekali
- Kamera sederhana: wide, medium, close_up, insert. Satu gerak kamera per shot: diam, pan_kiri, pan_kanan, zoom_in, zoom_out, goyang_gara_gara
- Musik per pathet: nem, sanga, manyura, gara_gara, tembang_penutup

Kembalikan HANYA JSON valid:
{{
  "episode_id": "{a.episode_id}",
  "judul": "{a.judul}",
  "total_durasi_detik": 115,
  "shots": [
    {{"shot_id": "sh01", "pathet": "nem", "beat": "gunungan_buka", "dialog_index": null,
      "tokoh": [], "pose": "gunungan_terbuka", "gerak": "...", "ekspresi": "...",
      "latar": ["kelir", "gunungan"], "kamera": "wide", "gerak_kamera": "zoom_out",
      "musik": "nem", "sfx": "", "overlay": "", "durasi_detik": 2}}
  ]
}}
beat visual wajib ada: gunungan_buka, gara-gara, flashback, semar_masuk, petak_peta, gunungan_tutup."""

    hasil = call_gemini_with_fallback(prompt, key, models)
    for attempt in range(2):
        shots = hasil.get("shots", [])
        jml_shot = len(shots)
        total_durasi = sum(int(s.get("durasi_detik") or 0) for s in shots if isinstance(s, dict))
        refs = [s.get("dialog_index") for s in shots if isinstance(s, dict) and s.get("dialog_index") is not None]
        masalah = []
        if not (22 <= jml_shot <= 28):
            masalah.append(f"jumlah shot {jml_shot} (wajib 22-28)")
        if not (100 <= total_durasi <= 120):
            masalah.append(f"total durasi {total_durasi} detik (wajib 100-120)")
        if sorted(refs) != list(range(jml_dialog)):
            masalah.append(f"dialog_index dirujuk {sorted(refs)}, wajib tepat 0..{jml_dialog - 1}")
        for s in shots:
            if not isinstance(s, dict):
                continue
            idx = s.get("dialog_index")
            if isinstance(idx, int) and 0 <= idx < jml_dialog:
                d_wajib = int(dialog[idx].get("durasi_detik") or 0)
                if int(s.get("durasi_detik") or 0) != d_wajib:
                    masalah.append(f"{s.get('shot_id')} dialog_index={idx} durasi wajib {d_wajib}d")
            if s.get("beat") == "flashback" and not str(s.get("overlay", "")).strip():
                masalah.append(f"{s.get('shot_id')} flashback wajib overlay counter '{counter_teks}'")
            if s.get("beat") == "kritik" and "Bagong" in (s.get("tokoh") or []) and s.get("pose") != "bagong_meniru_penguasa":
                masalah.append(f"{s.get('shot_id')} kritik Bagong wajib pose 'bagong_meniru_penguasa'")
            latar_list = s.get("latar") or []
            bad_latar = [l for l in latar_list if l not in VALID_LATAR]
            if bad_latar:
                masalah.append(f"{s.get('shot_id')} latar tidak sah {bad_latar}")
        if not masalah:
            break
        print(f"Revisi otomatis ke-{attempt + 1} karena: " + "; ".join(masalah[:6]))
        revisi_prompt = (
            f"Berikut draf JSON storyboard yang kamu buat:\n{json.dumps(hasil, ensure_ascii=False)}\n\n"
            f"Perbaiki SEMUA masalah berikut:\n- " + "\n- ".join(masalah) + "\n\n"
            f"Tetap patuhi: shot dialog durasi_detik persis sama dengan naskah, "
            f"shot flashback wajib overlay counter '{counter_teks}', "
            f"beat kritik Bagong wajib pose 'bagong_meniru_penguasa', "
            f"latar HANYA dari {sorted(VALID_LATAR)} (tanpa token warna palette), "
            f"shot pertama gunungan_buka, terakhir gunungan_tutup, "
            f"semar_masuk tanpa dialog SFX 'Lo le lo le' terpisah dari blegegeg, "
            f"Semar menunduk lalu menatap tenang, tembang penutup Punakawan diam mendengarkan, "
            f"kentut maksimal sekali, total durasi 100-120 detik."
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
        ov = f" overlay={s.get('overlay')}" if s.get("overlay") else ""
        lines.append(
            f"- **{s.get('shot_id')}** *({s.get('pathet')}, {s.get('beat')}, {s.get('durasi_detik')}d, "
            f"{s.get('kamera')}/{s.get('gerak_kamera')})* pose={s.get('pose')} latar={','.join(s.get('latar',[]))} "
            f"musik={s.get('musik')} sfx={s.get('sfx')}{ov}{teks}"
        )
        lines.append(f"  gerak: {s.get('gerak','')}")
    (folder / "storyboard.md").write_text("\n".join(lines), encoding="utf-8")
    print("Storyboard ditulis ke", folder)


if __name__ == "__main__":
    main()

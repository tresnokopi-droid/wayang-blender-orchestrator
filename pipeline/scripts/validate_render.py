#!/usr/bin/env python3
"""Validasi file render: ada, ukuran masuk akal, durasi + resolusi via ffprobe."""
import argparse, json, pathlib, subprocess, sys

ap = argparse.ArgumentParser()
ap.add_argument("--episode-id", required=True)
args = ap.parse_args()

folder = pathlib.Path("episodes") / args.episode_id / "render"
files = sorted(folder.glob("*-render.*")) if folder.exists() else []
if not files:
    sys.exit(f"GAGAL: tidak ada file render di {folder}")
f = files[-1]
size = f.stat().st_size
print(f"File: {f} ({size/1048576:.1f} MB)")
assert size > 500_000, "GAGAL: file terlalu kecil, render kemungkinan kosong"

try:
    out = subprocess.run(
        ["ffprobe", "-v", "quiet", "-print_format", "json",
         "-show_format", "-show_streams", str(f)],
        capture_output=True, text=True, timeout=60)
    data = json.loads(out.stdout)
    dur = float(data["format"]["duration"])
    v = next(s for s in data["streams"] if s["codec_type"] == "video")
    a = [s for s in data["streams"] if s["codec_type"] == "audio"]
    print(f"Durasi {dur:.1f}s | video {v['width']}x{v['height']} {v['codec_name']} "
          f"| audio {'ada' if a else 'TIDAK ADA'}")
    assert dur > 20, "GAGAL: durasi terlalu pendek"
    assert v["height"] > v["width"], "GAGAL: bukan vertikal 9:16"
    assert a, "GAGAL: tidak ada trek audio"
except FileNotFoundError:
    print("ffprobe tidak ada, validasi ukuran saja")
print("RENDER OK")

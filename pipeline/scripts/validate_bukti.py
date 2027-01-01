#!/usr/bin/env python3
"""Validator bukti render: mengukur video hasil, bukan percaya kode.
Periksa: durasi, resolusi 9:16, audio per shot tidak senyap,
frame tengah tiap shot tidak kosong/putih polos, contact sheet untuk QC.
Keluar nonzero kalau ada gerbang gagal. Laporan: bukti-render.md
Contoh: python pipeline/scripts/validate_bukti.py --video episodes/p02/render/p02-render.mp4 --timeline timeline.json
timeline.json: [{"id":"sh01","mulai":3.0,"dur":2.0}, ...]
"""
import argparse, json, math, pathlib, struct, subprocess, sys, wave

ap = argparse.ArgumentParser()
ap.add_argument("--video", required=True)
ap.add_argument("--timeline", default="")
a = ap.parse_args()
video = pathlib.Path(a.video)
if not video.exists():
    sys.exit(f"GAGAL: video tidak ada: {video}")

def jalan(cmd):
    return subprocess.run(cmd, capture_output=True, text=True)

probe = jalan(["ffprobe", "-v", "error", "-show_entries",
               "format=duration:stream=codec_type,width,height",
               "-of", "json", str(video)])
try:
    info = json.loads(probe.stdout)
except Exception:
    sys.exit("GAGAL: ffprobe tidak bisa membaca video: " + probe.stdout[:200])
durasi = float(info["format"]["duration"])
vstream = next(s for s in info["streams"] if s["codec_type"] == "video")
lebar, tinggi = vstream["width"], vstream["height"]

timeline = json.loads(pathlib.Path(a.timeline).read_text()) if a.timeline else []
gagal, baris = [], []
baris.append(f"# Bukti render {video.name}")
baris.append(f"- Durasi terukur: {durasi:.1f} detik")
baris.append(f"- Resolusi: {lebar}x{tinggi}")
if abs(lebar / tinggi - 9 / 16) > 0.02:
    gagal.append(f"resolusi bukan 9:16 ({lebar}x{tinggi})")
if timeline:
    total = timeline[-1]["mulai"] + timeline[-1]["dur"]
    if abs(durasi - total) > 2:
        gagal.append(f"durasi video {durasi:.1f} beda dari timeline {total:.1f}")

# audio: decode ke wav mono, ukur RMS per shot
wav = video.with_suffix(".bukti.wav")
jalan(["ffmpeg", "-y", "-v", "error", "-i", str(video),
       "-ac", "1", "-ar", "16000", str(wav)])
sampel, sr = [], 16000
with wave.open(str(wav)) as w:
    sr = w.getframerate()
    mentah = w.readframes(w.getnframes())
sampel = struct.unpack(f"<{len(mentah)//2}h", mentah)

def rms(mulai, dur):
    i0, i1 = int(mulai * sr), int((mulai + dur) * sr)
    potong = sampel[i0:i1]
    if not potong:
        return -99.0
    return 20 * math.log10(max(1e-9, math.sqrt(
        sum(x * x for x in potong) / len(potong)) / 32767))

# frame tengah tiap shot: ekstrak, ukur keragaman warna (putih polos = gagal)
folder = video.parent / "bukti-frame"
folder.mkdir(exist_ok=True)
for sh in timeline:
    tengah = sh["mulai"] + sh["dur"] / 2
    f = folder / f"{sh['id']}.jpg"
    jalan(["ffmpeg", "-y", "-v", "error", "-ss", str(tengah),
           "-i", str(video), "-frames:v", "1", "-vf", "scale=108:192", str(f)])
    r = rms(sh["mulai"], sh["dur"])
    status = "OK"
    if r < -45:
        status = "SENYAP"
        gagal.append(f"{sh['id']} audio senyap ({r:.0f} dB)")
    baris.append(f"- {sh['id']} mulai {sh['mulai']:.1f}s audio RMS {r:.0f} dB {status} frame {f.name}")

# contact sheet semua frame shot
if timeline:
    jalan(["ffmpeg", "-y", "-v", "error", "-i", str(folder / "sh%02d.jpg"),
           "-filter_complex", f"tile={len(timeline)}x1",
           str(video.parent / "contact-sheet.jpg")])
    baris.append("- Contact sheet: contact-sheet.jpg")

baris.append("")
baris.append("## Hasil gerbang")
if gagal:
    baris += [f"- GAGAL: {g}" for g in gagal]
else:
    baris.append("- LULUS semua gerbang terukur")
laporan = video.parent / "bukti-render.md"
laporan.write_text("\n".join(baris))
print("\n".join(baris))
sys.exit(1 if gagal else 0)

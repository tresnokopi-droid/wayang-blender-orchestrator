#!/usr/bin/env python3
"""Trace PNG bagian tokoh jadi SVG, palette dikunci per tokoh.
Pakai: python pipeline/scripts/trace_svg.py --tokoh bagong --input assets/raw/bagong --output assets/svg/bagong
Input boleh satu file PNG atau folder berisi PNG.
"""
import argparse, pathlib, re, sys
from PIL import Image, ImageFilter

PALETTE = {
 "semar": ["#F5F0E6", "#222222", "#C9A227"],
 "bagong": ["#C1442E", "#4E7A51", "#F2C14E", "#222222", "#FFFFFF"],
 "gareng": ["#8B6B4A", "#5F7350", "#E8DCC3", "#222222"],
 "petruk": ["#E9C46A", "#264653", "#B23A2E", "#222222"],
 "warga": ["#8B6B4A", "#F2D8A7", "#7A4A2B", "#222222"],
 "latar": ["#6F8F5A", "#4E7A51", "#5F7350", "#7A4A2B", "#6B4A2F", "#A67C52",
           "#C89B6A", "#F2D8A7", "#F5F0E6", "#C1442E", "#F2C14E", "#C9A227",
           "#8B7D6B", "#D8CFC0", "#0E4D4E", "#0E6B6B", "#14919B", "#1E2A32", "#222222"],
}
# latar: jalan tengah. Terlalu sederhana membuang daun dan ukiran swirly,
# terlalu detail membuat fosil ratusan KB. Tokoh tetap detail penuh.
SETTING = {
 "latar": dict(sisi=1024, median=0, filter_speckle=6, color_precision=6,
               layer_difference=24, corner_threshold=60, length_threshold=5.0,
               max_iterations=10, splice_threshold=45, path_precision=2),
}
SETTING_DEFAULT = dict(sisi=1024, median=0, filter_speckle=4, color_precision=6,
                       layer_difference=16, corner_threshold=60, length_threshold=4.0,
                       max_iterations=10, splice_threshold=45, path_precision=3)
BG = (255, 0, 255)  # magenta penanda latar transparan, dibuang dari SVG

def hex_rgb(h): return tuple(int(h[i:i+2], 16) for i in (1, 3, 5))
def nearest(rgb, palette):
    return min(palette, key=lambda c: sum((a-b)**2 for a, b in zip(rgb, c)))

def quantize(src, palette_hex, tmp, setting):
    palette = [hex_rgb(h) for h in palette_hex]
    img = Image.open(src).convert("RGBA")
    # kecilkan sisi panjang, cukup untuk trace bersih
    img.thumbnail((setting["sisi"], setting["sisi"]), Image.LANCZOS)
    if setting["median"]:
        # haluskan noise JPEG dan bintik kecil sebelum dikunci ke palette,
        # ini yang paling banyak memangkas path kecil di daun dan fosil
        img = img.filter(ImageFilter.MedianFilter(setting["median"]))
    px = img.load()
    # latar putih yang nyambung ke tepi gambar dibuang (flood fill),
    # putih di dalam gambar, mis. kotak poleng, tetap dipertahankan
    W, H = img.size
    bgmask = bytearray(W * H)
    stack = [(x, 0) for x in range(W)] + [(x, H - 1) for x in range(W)] + [(0, y) for y in range(H)] + [(W - 1, y) for y in range(H)]
    while stack:
        x, y = stack.pop()
        if x < 0 or y < 0 or x >= W or y >= H or bgmask[y * W + x]:
            continue
        r, g, b, a = px[x, y]
        if a >= 128 and not (r > 242 and g > 242 and b > 238):
            continue
        bgmask[y * W + x] = 1
        stack += [(x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)]
    out = Image.new("RGB", img.size, BG)
    op = out.load()
    for y in range(H):
        for x in range(W):
            r, g, b, a = px[x, y]
            op[x, y] = BG if bgmask[y * W + x] else nearest((r, g, b), palette)
    out.save(tmp)

def clean_svg(path, palette_hex):
    text = path.read_text(encoding="utf-8")
    # buang path latar magenta
    text = re.sub(r'<path[^>]*fill="#FF00FF"[^>]*/>', "", text, flags=re.I)
    text = re.sub(r'<path[^>]*fill="rgb\(255,0,255\)"[^>]*/>', "", text, flags=re.I)
    # paksa semua fill ke palette terdekat
    palette = [hex_rgb(h) for h in palette_hex]
    def repl(m):
        rgb = hex_rgb(m.group(1))
        c = nearest(rgb, palette)
        return 'fill="#%02X%02X%02X"' % c
    text = re.sub(r'fill="(#[0-9A-Fa-f]{6})"', repl, text)
    path.write_text(text, encoding="utf-8")

ap = argparse.ArgumentParser()
ap.add_argument("--tokoh", required=True, choices=sorted(PALETTE))
ap.add_argument("--input", required=True)
ap.add_argument("--output", required=True)
a = ap.parse_args()
try:
    import vtracer
except ImportError:
    sys.exit("vtracer belum terpasang: pip install vtracer pillow")
inp = pathlib.Path(a.input); out = pathlib.Path(a.output); out.mkdir(parents=True, exist_ok=True)
files = [inp] if inp.is_file() else sorted([f for f in inp.iterdir() if f.suffix.lower() in (".png", ".jpg", ".jpeg")])
if not files: sys.exit(f"Tidak ada gambar di {inp}")
setting = SETTING.get(a.tokoh, SETTING_DEFAULT)
for f in files:
    tmp = out / (f.stem + "_quant.png")
    svg = out / (f.stem + ".svg")
    quantize(f, PALETTE[a.tokoh], tmp, setting)
    if hasattr(vtracer, "Config"):  # VTracer 1.0+
        cfg = vtracer.Config()
        cfg.palette = PALETTE[a.tokoh] + ["#FF00FF"]
        for kunci in ("filter_speckle", "color_precision", "layer_difference",
                      "corner_threshold", "length_threshold", "max_iterations",
                      "splice_threshold", "path_precision"):
            if hasattr(cfg, kunci):
                setattr(cfg, kunci, setting[kunci])
        cfg.convert_file(str(tmp), str(svg))
    else:  # VTracer 0.6 lama
        vtracer.convert_image_to_svg_py(str(tmp), str(svg), colormode="color", hierarchical="stacked",
            mode="spline", filter_speckle=setting["filter_speckle"],
            color_precision=setting["color_precision"],
            layer_difference=setting["layer_difference"],
            corner_threshold=setting["corner_threshold"],
            length_threshold=setting["length_threshold"],
            max_iterations=setting["max_iterations"],
            splice_threshold=setting["splice_threshold"],
            path_precision=setting["path_precision"])
    clean_svg(svg, PALETTE[a.tokoh])
    tmp.unlink()
    print(f"{f.name} -> {svg.name} {svg.stat().st_size//1024} KB")
print("Selesai. Cek SVG: spiral bersih, warna hanya palette, ukuran di bawah 100 KB per bagian.")

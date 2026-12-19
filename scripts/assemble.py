#!/usr/bin/env python3
"""
scripts/assemble.py
Perakitan video episode: Remotion + FFmpeg.

Alur per varian (L = horizontal, S1 = vertical):
1. Pecah durasi narasi menjadi adegan (rata).
2. Pilih sumber visual tiap adegan dengan rantai cadangan:
   clip (Kaggle LTX / Veo hasil Gemini app) -> gambar hero / gambar Kaggle -> klip 3D Blender -> kartu judul.
3. Normalisasi ukuran/fps lewat FFmpeg, lalu render komposisi Remotion "Episode".
"""

import json
import re
import shutil
import subprocess
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
REMOTION_DIR = ROOT_DIR / "remotion"
PUBLIC_DIR = REMOTION_DIR / "public"
FPS = 30
SIZES = {"horizontal": (1920, 1080), "vertical": (1080, 1920)}
MIN_SCENE_SEC = 2.5
IMAGE_EXTS = {".png", ".jpg", ".jpeg", ".webp"}
VIDEO_EXTS = {".mp4", ".mov", ".webm", ".mkv"}


def probe_duration(path: Path) -> float:
    out = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration",
         "-of", "csv=p=0", str(path)],
        capture_output=True, text=True, check=True,
    ).stdout.strip()
    return float(out)


def find_by_hint(directory: Path, hint: str, exts: set):
    """Cari file yang namanya memuat petunjuk (mis. 'semar'); None bila tidak ada."""
    hint = re.sub(r"\s+", "", str(hint or "").lower())
    if not hint or not directory.exists():
        return None
    for f in sorted(directory.rglob("*")):
        if f.is_file() and f.suffix.lower() in exts and hint in f.stem.lower():
            return f
    return None


def pick_evenly(items: list, n: int) -> list:
    """Ambil n item tersebar merata (untuk Short yang memakai adegan video panjang)."""
    if n <= 0 or not items:
        return []
    if len(items) <= n:
        return list(items)
    step = len(items) / float(n)
    return [items[int(i * step)] for i in range(n)]


def split_frames(total_sec: float, n: int) -> list:
    """Bagi total durasi menjadi n adegan (dalam frame); sisa dibebankan ke adegan terakhir."""
    n = max(1, n)
    total = max(FPS, round(total_sec * FPS))
    base = total // n
    frames = [base] * n
    frames[-1] += total - base * n
    return frames


def resolve_scene_source(scene: dict, ctx: dict):
    """Kembalikan (kind, path, loop) dengan rantai cadangan. kind: video | image | title."""
    vtype = str(scene.get("visual_type", "wayang3d")).lower()
    sid = str(scene.get("scene_id", ""))
    hint = scene.get("asset_hint", "")
    hero = ctx.get("hero_dir", Path("/nonexistent"))
    clips = ctx.get("clips_dir", Path("/nonexistent"))

    cands = []
    if vtype == "clip":
        cands += [
            ("video", ctx.get("kaggle_clips", {}).get(sid), False),
            ("video", find_by_hint(clips, hint, VIDEO_EXTS), False),
            ("image", find_by_hint(hero, hint, IMAGE_EXTS), False),
            ("image", ctx.get("kaggle_images", {}).get(sid), False),
        ]
    elif vtype == "image":
        cands += [
            ("image", find_by_hint(hero, hint, IMAGE_EXTS), False),
            ("image", ctx.get("kaggle_images", {}).get(sid), False),
            ("video", find_by_hint(clips, hint, VIDEO_EXTS), False),
        ]
    cands.append(("video", ctx.get("base3d"), True))

    for kind, path, loop in cands:
        if path and Path(path).exists():
            return kind, Path(path), loop
    return "title", None, False


def _run(cmd: list):
    subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)


def normalize_image(src: Path, dst: Path, w: int, h: int):
    vf = f"scale={w}:{h}:force_original_aspect_ratio=increase,crop={w}:{h}"
    _run(["ffmpeg", "-y", "-i", str(src), "-vf", vf, "-frames:v", "1", "-q:v", "2", str(dst)])


def normalize_video(src: Path, dst: Path, w: int, h: int):
    vf = (f"fps={FPS},scale={w}:{h}:force_original_aspect_ratio=increase,"
          f"crop={w}:{h},setsar=1")
    _run(["ffmpeg", "-y", "-i", str(src), "-an", "-vf", vf, "-c:v", "libx264",
          "-preset", "veryfast", "-crf", "23", "-pix_fmt", "yuv420p", str(dst)])


def build_props(ep_id: str, variant: str, orient: str, node: dict, scenes: list,
                audio_wav: Path, ctx: dict) -> tuple:
    """Susun props Remotion + stage aset ke remotion/public/. Kembalikan (props, stage_dir)."""
    w, h = SIZES[orient]
    total_sec = probe_duration(audio_wav)
    max_n = max(1, int(total_sec // MIN_SCENE_SEC))
    scenes = pick_evenly(scenes, max_n) if scenes else [{"scene_id": "00", "visual_type": "title"}]
    frames = split_frames(total_sec, len(scenes))

    rel_dir = f"ep/{ep_id}/{variant}"
    stage_dir = PUBLIC_DIR / rel_dir
    stage_dir.mkdir(parents=True, exist_ok=True)
    shutil.copy2(audio_wav, stage_dir / "audio.wav")

    normalized_base = {}
    loop_offset = 0
    out_scenes = []
    for i, (sc, nfr) in enumerate(zip(scenes, frames), start=1):
        kind, src, loop = resolve_scene_source(sc, ctx)
        item = {
            "id": str(sc.get("scene_id", f"{i:02d}")),
            "type": kind,
            "frames": int(nfr),
            "caption": str(sc.get("caption") or sc.get("narration_beat") or "")[:90],
            "src": "",
            "loopFrames": 0,
            "startFrame": 0,
        }
        try:
            if kind == "image":
                dst = stage_dir / f"s{i:02d}.jpg"
                normalize_image(src, dst, w, h)
                item["src"] = f"{rel_dir}/{dst.name}"
            elif kind == "video":
                key = str(src)
                if key not in normalized_base:
                    dst = stage_dir / f"v{len(normalized_base) + 1:02d}.mp4"
                    normalize_video(src, dst, w, h)
                    normalized_base[key] = (dst, round(probe_duration(dst) * FPS))
                dst, clip_frames = normalized_base[key]
                item["src"] = f"{rel_dir}/{dst.name}"
                if loop:
                    start = loop_offset % max(1, clip_frames)
                    if clip_frames - start < FPS:
                        start = 0
                    item["startFrame"] = int(start)
                    item["loopFrames"] = int(max(1, clip_frames - start))
                    loop_offset += nfr
                else:
                    item["loopFrames"] = int(max(1, clip_frames))
        except subprocess.CalledProcessError as e:
            # Normalisasi gagal: turunkan ke kartu judul agar render tetap jalan
            print(f"Peringatan: normalisasi adegan {item['id']} gagal ({e.stderr[-200:] if e.stderr else e}); pakai kartu judul")
            item.update(type="title", src="")
        out_scenes.append(item)

    props = {
        "fps": FPS,
        "width": w,
        "height": h,
        "brand": "RemenJawa",
        "title": str(node.get("title", ep_id))[:90],
        "audio": f"{rel_dir}/audio.wav",
        "scenes": out_scenes,
    }
    return props, stage_dir


def render_remotion(props: dict, props_path: Path, out_mp4: Path):
    props_path.write_text(json.dumps(props, ensure_ascii=False, indent=2), encoding="utf-8")
    out_mp4.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(
        ["npx", "remotion", "render", "src/index.ts", "Episode", str(out_mp4),
         f"--props={props_path}"],
        cwd=str(REMOTION_DIR), check=True,
    )


def make_thumbnail(video: Path, jpg: Path):
    try:
        t = 2.0 if probe_duration(video) > 3 else 0.0
        _run(["ffmpeg", "-y", "-ss", str(t), "-i", str(video), "-frames:v", "1",
              "-q:v", "2", str(jpg)])
    except Exception as e:  # thumbnail bukan bagian kritis
        print(f"Peringatan: thumbnail gagal ({e})")


def assemble_variant(ep_id: str, variant: str, orient: str, node: dict, scenes: list,
                     audio_wav: Path, ctx: dict, out_mp4: Path) -> Path:
    props, stage_dir = build_props(ep_id, variant, orient, node, scenes, audio_wav, ctx)
    try:
        render_remotion(props, out_mp4.parent / f"props_{ep_id}-{variant}.json", out_mp4)
    finally:
        shutil.rmtree(stage_dir, ignore_errors=True)
    return out_mp4

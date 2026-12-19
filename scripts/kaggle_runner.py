#!/usr/bin/env python3
"""
scripts/kaggle_runner.py
Menjalankan pembuatan aset GPU (gambar SDXL-Turbo, klip LTX-Video) di Kaggle secara gratis.
Opsional dan tahan-gagal: bila kunci Kaggle tidak ada atau job gagal, mengembalikan hasil kosong
dan pipeline lanjut memakai aset perpustakaan / klip 3D / kartu judul.
"""

import base64
import json
import os
import re
import subprocess
import time
import uuid
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
TEMPLATE = ROOT_DIR / "kaggle" / "gen_assets_template.py"
KERNEL_SLUG = "remenjawa-assets"
STYLE_SUFFIX = (
    "wayang kulit shadow puppet art, ornate golden leather puppet, warm blencong oil lamp glow, "
    "Javanese cultural illustration, no text, no watermark"
)


def enabled() -> bool:
    flag = os.environ.get("KAGGLE_ENABLED", "1").strip().lower()
    return flag not in {"0", "false", "no", ""} and bool(
        os.environ.get("KAGGLE_USERNAME") and os.environ.get("KAGGLE_KEY")
    )


def plan_asset_jobs(scenes: list, has_hero, max_images: int = 6, max_clips: int = 2) -> dict:
    """Pilih adegan yang butuh generate GPU (batasi jumlah demi kuota gratis)."""
    images, clips = [], []
    for sc in scenes:
        vtype = str(sc.get("visual_type", "")).lower()
        prompt = str(sc.get("visual_prompt", "")).strip()
        sid = str(sc.get("scene_id", "")).strip()
        if not prompt or not sid:
            continue
        if vtype == "clip" and len(clips) < max_clips:
            clips.append({"scene_id": sid, "prompt": prompt, "width": 512, "height": 320})
        elif vtype == "image" and len(images) < max_images and not has_hero(sc.get("asset_hint", "")):
            images.append({"scene_id": sid, "prompt": prompt, "width": 768, "height": 432})
    return {"run_id": uuid.uuid4().hex[:12], "style_suffix": STYLE_SUFFIX,
            "images": images, "clips": clips}


def build_kernel_dir(job: dict, workdir: Path, username: str) -> Path:
    kdir = workdir / "kaggle_kernel"
    kdir.mkdir(parents=True, exist_ok=True)
    b64 = base64.b64encode(json.dumps(job, ensure_ascii=False).encode("utf-8")).decode("ascii")
    code = TEMPLATE.read_text(encoding="utf-8").replace("__JOB_B64__", b64)
    (kdir / "gen_assets.py").write_text(code, encoding="utf-8")
    meta = {
        "id": f"{username}/{KERNEL_SLUG}",
        "title": "RemenJawa Assets",
        "code_file": "gen_assets.py",
        "language": "python",
        "kernel_type": "script",
        "is_private": True,
        "enable_gpu": True,
        "enable_internet": True,
        "dataset_sources": [],
        "competition_sources": [],
        "kernel_sources": [],
    }
    (kdir / "kernel-metadata.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")
    return kdir


def _kaggle(*args, check=True):
    return subprocess.run(["kaggle", *args], capture_output=True, text=True, check=check)


def parse_status(text: str) -> str:
    t = text.lower()
    for key in ("complete", "error", "cancel", "running", "queued"):
        if key in t:
            return key
    return "unknown"


def run_kaggle_job(job: dict, workdir: Path, timeout_min: int = 60) -> dict:
    """Kembalikan {'images': {scene_id: Path}, 'clips': {scene_id: Path}}; kosong bila gagal."""
    empty = {"images": {}, "clips": {}}
    if not (job["images"] or job["clips"]):
        return empty
    if not enabled():
        print("Kaggle dinonaktifkan / kunci belum diisi; lewati generate GPU.")
        return empty

    username = os.environ["KAGGLE_USERNAME"]
    ref = f"{username}/{KERNEL_SLUG}"
    out_dir = workdir / "kaggle_out"
    try:
        kdir = build_kernel_dir(job, workdir, username)
        res = _kaggle("kernels", "push", "-p", str(kdir))
        print(res.stdout.strip())

        manifest_name = f"manifest_{job['run_id']}.json"
        deadline = time.time() + timeout_min * 60
        time.sleep(45)  # beri waktu versi baru menggantikan status versi lama
        while time.time() < deadline:
            st = parse_status(_kaggle("kernels", "status", ref, check=False).stdout)
            print(f"Status Kaggle: {st}")
            if st in {"complete", "error", "cancel"}:
                out_dir.mkdir(parents=True, exist_ok=True)
                _kaggle("kernels", "output", ref, "-p", str(out_dir), check=False)
                if list(out_dir.rglob(manifest_name)):
                    break  # versi baru benar-benar selesai
                if st in {"error", "cancel"}:
                    print("Job Kaggle berakhir tanpa manifest.")
                    return empty
            time.sleep(60)
        else:
            print("Job Kaggle melewati batas waktu.")
            return empty

        manifest = json.loads(next(out_dir.rglob(manifest_name)).read_text(encoding="utf-8"))
        for err in manifest.get("errors", []):
            print("Kaggle galat:", err[:300])
        result = {"images": {}, "clips": {}}
        for kind in ("images", "clips"):
            for entry in manifest.get(kind, []):
                f = next(out_dir.rglob(Path(entry["file"]).name), None)
                if f and f.exists():
                    result[kind][entry["scene_id"]] = f
        return result
    except Exception as e:  # tahan-gagal: jangan hentikan episode
        print(f"Kaggle gagal, melanjutkan tanpa aset GPU: {e}")
        return empty

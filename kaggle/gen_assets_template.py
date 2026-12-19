"""
kaggle/gen_assets_template.py
Skrip yang dijalankan DI DALAM Kaggle Notebook (GPU T4/P100, internet aktif).
Placeholder __JOB_B64__ diganti oleh scripts/kaggle_runner.py sebelum di-push.

Keluaran di /kaggle/working:
  images/<scene_id>.png    gambar (SDXL-Turbo)
  clips/<scene_id>.mp4     klip pendek (LTX-Video, eksperimental)
  manifest_<run_id>.json   daftar hasil + galat
"""
import base64
import gc
import json
import os
import subprocess
import sys
import traceback

JOB = json.loads(base64.b64decode("__JOB_B64__").decode("utf-8"))
OUT = "/kaggle/working"
os.makedirs(f"{OUT}/images", exist_ok=True)
os.makedirs(f"{OUT}/clips", exist_ok=True)

manifest = {"run_id": JOB["run_id"], "images": [], "clips": [], "errors": []}


def save_manifest():
    with open(f"{OUT}/manifest_{JOB['run_id']}.json", "w", encoding="utf-8") as f:
        json.dump(manifest, f, ensure_ascii=False, indent=2)


subprocess.run(
    [sys.executable, "-m", "pip", "install", "-q", "-U",
     "diffusers", "transformers", "accelerate", "sentencepiece", "imageio", "imageio-ffmpeg"],
    check=False,
)

import torch  # noqa: E402

style = JOB.get("style_suffix", "")

# ---------- 1. Gambar: SDXL-Turbo (cepat, 1-4 langkah) ----------
if JOB.get("images"):
    try:
        from diffusers import AutoPipelineForText2Image

        pipe = AutoPipelineForText2Image.from_pretrained(
            "stabilityai/sdxl-turbo", torch_dtype=torch.float16, variant="fp16"
        ).to("cuda")
        for item in JOB["images"]:
            try:
                img = pipe(
                    prompt=f"{item['prompt']}, {style}",
                    negative_prompt="text, watermark, logo, blurry, deformed",
                    num_inference_steps=4,
                    guidance_scale=0.0,
                    width=int(item.get("width", 768)),
                    height=int(item.get("height", 432)),
                ).images[0]
                path = f"{OUT}/images/{item['scene_id']}.png"
                img.save(path)
                manifest["images"].append({"scene_id": item["scene_id"], "file": f"images/{item['scene_id']}.png"})
            except Exception:
                manifest["errors"].append(f"image {item.get('scene_id')}: {traceback.format_exc()[-400:]}")
        del pipe
        gc.collect()
        torch.cuda.empty_cache()
    except Exception:
        manifest["errors"].append(f"image-pipeline: {traceback.format_exc()[-400:]}")
    save_manifest()

# ---------- 2. Klip: LTX-Video (eksperimental, hanya adegan kunci) ----------
if JOB.get("clips"):
    try:
        from diffusers import LTXPipeline
        from diffusers.utils import export_to_video

        try:
            pipe = LTXPipeline.from_pretrained("Lightricks/LTX-Video", torch_dtype=torch.bfloat16)
        except Exception:
            pipe = LTXPipeline.from_pretrained("Lightricks/LTX-Video", torch_dtype=torch.float16)
        pipe.enable_model_cpu_offload()
        if hasattr(pipe, "vae") and hasattr(pipe.vae, "enable_tiling"):
            pipe.vae.enable_tiling()
        for item in JOB["clips"]:
            try:
                frames = pipe(
                    prompt=f"{item['prompt']}, {style}",
                    negative_prompt="worst quality, inconsistent motion, blurry, jittery, distorted, text",
                    width=int(item.get("width", 512)),
                    height=int(item.get("height", 320)),
                    num_frames=49,
                    num_inference_steps=30,
                ).frames[0]
                path = f"{OUT}/clips/{item['scene_id']}.mp4"
                export_to_video(frames, path, fps=24)
                manifest["clips"].append({"scene_id": item["scene_id"], "file": f"clips/{item['scene_id']}.mp4"})
            except Exception:
                manifest["errors"].append(f"clip {item.get('scene_id')}: {traceback.format_exc()[-400:]}")
            gc.collect()
            torch.cuda.empty_cache()
    except Exception:
        manifest["errors"].append(f"clip-pipeline: {traceback.format_exc()[-400:]}")

save_manifest()
print("SELESAI", json.dumps({k: len(v) for k, v in manifest.items() if isinstance(v, list)}))

#!/usr/bin/env python3
"""
blender_engine/render_wayang_scene.py
Engine render Blender Headless (EEVEE) untuk animasi wayang 2.5D/3D:
- Mendukung aset SVG (diekstrusi menjadi relief logam emas/perunggu 3D)
- Mendukung aset PNG transparan (sunggingan kulit kerbau dengan bump & shadow)
- Otomatis membuat Gunungan prosedural jika belum ada aset eksternal
- Lampu Blencong hangat berkedip alami + kamera dinamis sinkron timestamps/beat
- Gerakan tokoh reaktif terhadap amplitudo gelombang suara (.wav)
"""

import argparse
import json
import math
import os
import sys
import wave
from pathlib import Path

import bpy
import numpy as np


def parse_args():
    argv = sys.argv
    if "--" in argv:
        argv = argv[argv.index("--") + 1 :]
    else:
        argv = []

    parser = argparse.ArgumentParser()
    parser.add_argument("--timeline", required=True, help="Path timeline JSON")
    parser.add_argument("--timestamps", required=True, help="Path timestamps JSON")
    parser.add_argument("--audio", required=True, help="Path audio narasi+gamelan .wav")
    parser.add_argument("--assets-dir", required=True, help="Folder aset SVG/PNG episode")
    parser.add_argument("--format", default="horizontal", choices=["horizontal", "vertical"])
    parser.add_argument("--output", required=True, help="Path output video .mp4")
    return parser.parse_args(argv)


def clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def extract_audio_envelope(wav_path: Path, fps: int = 30) -> np.ndarray:
    """Membaca amplitudo suara (.wav) per frame video untuk menggerakkan wayang."""
    with wave.open(str(wav_path), "rb") as wf:
        n_channels = wf.getnchannels()
        sampwidth = wf.getsampwidth()
        framerate = wf.getframerate()
        raw = wf.readframes(wf.getnframes())

    dtype = np.int16 if sampwidth == 2 else np.uint8
    samples = np.frombuffer(raw, dtype=dtype).astype(np.float32)
    if n_channels > 1:
        samples = samples.reshape(-1, n_channels).mean(axis=1)

    samples = np.abs(samples)
    peak = float(np.percentile(samples, 98)) or 1.0
    samples = np.clip(samples / peak, 0.0, 1.0)

    spf = max(1, int(framerate / fps))
    total_frames = max(1, int(math.ceil(len(samples) / spf)))
    env = np.zeros(total_frames, dtype=np.float32)
    for i in range(total_frames):
        chunk = samples[i * spf : (i + 1) * spf]
        if len(chunk) > 0:
            env[i] = float(np.mean(chunk))

    kernel = np.ones(6) / 6.0
    return np.convolve(env, kernel, mode="same")


def create_gold_material(name: str = "WayangGoldMat"):
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = (0.85, 0.62, 0.18, 1.0)
    bsdf.inputs["Metallic"].default_value = 0.88
    bsdf.inputs["Roughness"].default_value = 0.28
    return mat


def create_kelir_stage():
    """Membuat layar kelir (kanvas bayangan) dan lampu blencong hangat."""
    # Layar Kelir di belakang tokoh (Y = 1.2)
    bpy.ops.mesh.primitive_plane_add(size=18.0, location=(0.0, 1.2, 0.0), rotation=(math.radians(90), 0.0, 0.0))
    kelir = bpy.context.active_object
    kelir.name = "Layar_Kelir"

    mat_kelir = bpy.data.materials.new(name="KelirMaterial")
    mat_kelir.use_nodes = True
    bsdf = mat_kelir.node_tree.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = (0.94, 0.86, 0.70, 1.0)
    bsdf.inputs["Roughness"].default_value = 0.85
    kelir.data.materials.append(mat_kelir)

    # Batang Pisang (Debog) di bagian bawah panggung
    bpy.ops.mesh.primitive_cylinder_add(
        radius=0.35, depth=16.0, location=(0.0, 0.0, -2.1), rotation=(0.0, math.radians(90), 0.0)
    )
    debog = bpy.context.active_object
    debog.name = "Debog_Pisang"
    mat_debog = bpy.data.materials.new(name="DebogMat")
    mat_debog.use_nodes = True
    mat_debog.node_tree.nodes.get("Principled BSDF").inputs["Base Color"].default_value = (0.14, 0.18, 0.09, 1.0)
    debog.data.materials.append(mat_debog)

    # Lampu Blencong Utama (hangat keemasan di depan atas tokoh)
    bpy.ops.object.light_add(type="SPOT", location=(0.0, -4.5, 2.2))
    blencong = bpy.context.active_object
    blencong.name = "Lampu_Blencong"
    blencong.data.energy = 1400.0
    blencong.data.color = (1.0, 0.76, 0.42)
    blencong.data.spot_size = math.radians(68)
    blencong.data.spot_blend = 0.55
    blencong.rotation_euler = (math.radians(68), 0.0, 0.0)

    # Rim Light halus dari samping
    bpy.ops.object.light_add(type="POINT", location=(-3.5, -2.0, 1.5))
    rim = bpy.context.active_object
    rim.name = "Rim_Light"
    rim.data.energy = 280.0
    rim.data.color = (1.0, 0.58, 0.25)

    return blencong


def build_procedural_gunungan():
    """Membuat objek Gunungan (Kayon) 3D prosedural emas jika aset SVG/PNG kosong."""
    bpy.ops.mesh.primitive_cone_add(vertices=32, radius1=1.45, radius2=0.04, depth=3.2, location=(0.0, 0.2, -0.2))
    gunungan = bpy.context.active_object
    gunungan.name = "Gunungan_Prosedural"
    gunungan.scale = (1.0, 0.06, 1.0)
    gunungan.data.materials.append(create_gold_material("GununganGold"))
    return gunungan


def import_svg_puppet(svg_path: Path, name: str):
    """Mengimpor file SVG dan mengekstrusinya menjadi relief wayang 3D emas."""
    before = set(bpy.data.objects)
    bpy.ops.import_curve.svg(filepath=str(svg_path))
    imported = [obj for obj in bpy.data.objects if obj not in before]
    if not imported:
        return None

    gold_mat = create_gold_material(f"{name}_Gold")
    parent_empty = bpy.data.objects.new(name, None)
    bpy.context.collection.objects.link(parent_empty)

    for obj in imported:
        if obj.type == "CURVE":
            obj.data.extrude = 0.015
            obj.data.bevel_depth = 0.003
            obj.data.materials.clear()
            obj.data.materials.append(gold_mat)
        obj.parent = parent_empty

    parent_empty.rotation_euler = (math.radians(90), 0.0, 0.0)
    parent_empty.scale = (12.0, 12.0, 12.0)
    parent_empty.location = (0.0, 0.15, -1.6)
    return parent_empty


def import_png_puppet(png_path: Path, name: str):
    """Memuat PNG transparan sebagai puppet 2.5D dengan alpha transparan dan bayangan."""
    img = bpy.data.images.load(str(png_path))
    aspect = (img.size[0] / max(1, img.size[1]))

    bpy.ops.mesh.primitive_plane_add(size=3.2, location=(0.0, 0.15, -0.15), rotation=(math.radians(90), 0.0, 0.0))
    plane = bpy.context.active_object
    plane.name = name
    plane.scale = (aspect, 1.0, 1.0)

    mat = bpy.data.materials.new(name=f"{name}_Mat")
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()

    out_node = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.inputs["Roughness"].default_value = 0.45
    bsdf.inputs["Specular IOR Level"].default_value = 0.35

    tex = nt.nodes.new("ShaderNodeTexImage")
    tex.image = img

    nt.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
    nt.links.new(tex.outputs["Alpha"], bsdf.inputs["Alpha"])
    nt.links.new(bsdf.outputs["BSDF"], out_node.inputs["Surface"])

    plane.data.materials.append(mat)
    return plane


def load_wayang_actors(assets_dir: Path):
    """Memuat semua SVG atau PNG dari folder aset episode; fallback ke Gunungan prosedural."""
    actors = []
    svg_files = sorted(assets_dir.glob("*.svg"))
    png_files = sorted(assets_dir.glob("*.png"))

    for idx, svg_p in enumerate(svg_files):
        actor = import_svg_puppet(svg_p, f"Wayang_SVG_{idx}")
        if actor:
            actor.location.x = (idx - (len(svg_files) - 1) / 2.0) * 2.1
            actors.append(actor)

    for idx, png_p in enumerate(png_files):
        actor = import_png_puppet(png_p, f"Wayang_PNG_{idx}")
        if actor:
            actor.location.x = (idx - (len(png_files) - 1) / 2.0) * 2.1
            actors.append(actor)

    if not actors:
        actors.append(build_procedural_gunungan())

    return actors


def setup_camera_and_render(orient: str, fps: int, total_frames: int, output_mp4: Path):
    bpy.ops.object.camera_add(location=(0.0, -6.2, 0.1), rotation=(math.radians(90), 0.0, 0.0))
    cam = bpy.context.active_object
    cam.name = "MainCamera"
    cam.data.lens = 38.0
    bpy.context.scene.camera = cam

    scene = bpy.context.scene
    engine_choice = os.environ.get("BLENDER_ENGINE", "EEVEE").upper()
    enum_ids = [e.identifier for e in bpy.types.RenderSettings.bl_rna.properties["engine"].enum_items]
    if engine_choice == "WORKBENCH":
        scene.render.engine = "BLENDER_WORKBENCH"
    elif engine_choice == "CYCLES":
        scene.render.engine = "CYCLES"
        scene.cycles.device = "CPU"
        scene.cycles.samples = int(os.environ.get("BLENDER_CYCLES_SAMPLES", "16"))
        scene.cycles.use_denoising = False
    else:
        scene.render.engine = "BLENDER_EEVEE_NEXT" if "BLENDER_EEVEE_NEXT" in enum_ids else "BLENDER_EEVEE"
        if hasattr(scene.eevee, "taa_render_samples"):
            scene.eevee.taa_render_samples = 4
        if hasattr(scene.eevee, "use_raytracing"):
            scene.eevee.use_raytracing = False
        if hasattr(scene.eevee, "use_shadows"):
            scene.eevee.use_shadows = True

    if orient == "vertical":
        scene.render.resolution_x = 1080
        scene.render.resolution_y = 1920
    else:
        scene.render.resolution_x = 1920
        scene.render.resolution_y = 1080

    scene.render.resolution_percentage = int(os.environ.get("BLENDER_RES_PCT", "50"))
    scene.render.fps = fps
    scene.frame_start = 1
    scene.frame_end = total_frames

    # Output frames PNG sementara lalu digabung FFmpeg dengan audio .wav
    frames_dir = output_mp4.parent / f"_blender_frames_{output_mp4.stem}"
    frames_dir.mkdir(parents=True, exist_ok=True)
    scene.render.filepath = str(frames_dir / "frame_")
    scene.render.image_settings.file_format = "PNG"
    return cam, frames_dir


def animate_scene(cam, blencong, actors, envelope: np.ndarray, fps: int):
    total_frames = len(envelope)
    for f in range(1, total_frames + 1):
        energy = float(envelope[min(f - 1, len(envelope) - 1)])
        t = f / float(fps)

        # 1. Lampu blencong berkedip hangat seperti nyala minyak
        blencong.data.energy = 1350.0 + math.sin(t * 7.3) * 140.0 + energy * 260.0
        blencong.data.keyframe_insert(data_path="energy", frame=f)

        # 2. Kamera dolly/pan sinematik pelan mengikuti alur waktu
        cam.location.y = -6.2 + math.sin(t * 0.25) * 0.65
        cam.location.x = math.sin(t * 0.18) * 0.45
        cam.keyframe_insert(data_path="location", frame=f)

        # 3. Tokoh wayang berayun (sabetan halus) sesuai amplitudo suara narasi
        for idx, actor in enumerate(actors):
            phase = idx * 1.4
            sway_z = math.sin(t * 3.0 + phase) * (0.03 + energy * 0.12)
            bob_z = actor.location.z + math.sin(t * 5.5 + phase) * (0.01 + energy * 0.04)
            actor.rotation_euler.y = sway_z
            actor.keyframe_insert(data_path="rotation_euler", frame=f)
            if f == 1:
                actor.keyframe_insert(data_path="location", frame=f)


def main():
    args = parse_args()
    fps = 12
    wav_path = Path(args.audio)
    assets_dir = Path(args.assets_dir)
    output_mp4 = Path(args.output)

    clear_scene()
    envelope = extract_audio_envelope(wav_path, fps=fps)
    max_sec = float(os.environ.get("BLENDER_MAX_SEC", "45"))
    envelope = envelope[: int(max_sec * fps)]
    total_frames = max(24, len(envelope))

    blencong = create_kelir_stage()
    actors = load_wayang_actors(assets_dir)
    cam, frames_dir = setup_camera_and_render(args.format, fps, total_frames, output_mp4)
    animate_scene(cam, blencong, actors, envelope, fps)

    bpy.ops.render.render(animation=True)

    # Gabungkan urutan frame PNG + audio .wav menjadi MP4 H.264 siap YouTube
    import subprocess

    subprocess.run(
        [
            "ffmpeg",
            "-y",
            "-framerate", str(fps),
            "-i", str(frames_dir / "frame_%04d.png"),
            "-i", str(wav_path),
            "-c:v", "libx264",
            "-pix_fmt", "yuv420p",
            "-c:a", "aac",
            "-b:a", "192k",
            "-shortest",
            "-t", str(total_frames / fps),
            str(output_mp4),
        ],
        check=True,
    )


if __name__ == "__main__":
    main()

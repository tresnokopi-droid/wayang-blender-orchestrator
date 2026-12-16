#!/usr/bin/env python3
"""
scripts/audio_wayang_mixer.py
1. Menghasilkan musik ambient tangga nada Slendro sintetis (100% bebas hak cipta).
2. Menggabungkan suara narasi + musik latar dengan auto-ducking & normalisasi -14 LUFS via FFmpeg.
"""

import argparse
import subprocess
import wave
from pathlib import Path
import numpy as np


def generate_slendro_ambient_wav(output_wav: Path, duration_sec: float, sample_rate: int = 44100):
    """Membuat musik ambient bernuansa Slendro (bilah gender/kenong lembut) tanpa klaim hak cipta."""
    t = np.linspace(0, duration_sec, int(sample_rate * duration_sec), endpoint=False)
    audio = np.zeros_like(t, dtype=np.float32)

    # Frekuensi nada Slendro (1-2-3-5-6) dalam Hz
    slendro_notes = [261.63, 293.66, 329.63, 392.00, 440.00, 523.25]
    rng = np.random.default_rng(seed=42)

    step_sec = 2.5
    num_steps = int(duration_sec / step_sec) + 1

    for i in range(num_steps):
        start_time = i * step_sec
        if start_time >= duration_sec:
            break
        freq = float(rng.choice(slendro_notes))
        note_dur = min(4.5, duration_sec - start_time)
        start_idx = int(start_time * sample_rate)
        end_idx = start_idx + int(note_dur * sample_rate)
        local_t = np.linspace(0, note_dur, end_idx - start_idx, endpoint=False)

        envelope = np.exp(-1.4 * local_t) * (1.0 - np.exp(-25.0 * local_t))
        tone = (
            0.65 * np.sin(2 * np.pi * freq * local_t)
            + 0.25 * np.sin(2 * np.pi * (freq * 2.0) * local_t)
            + 0.10 * np.sin(2 * np.pi * (freq * 2.98) * local_t)
        ) * envelope

        audio[start_idx:end_idx] += tone.astype(np.float32)

    peak = np.max(np.abs(audio)) or 1.0
    audio = (audio / peak) * 0.35
    pcm = (audio * 32767).astype(np.int16)

    output_wav.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(output_wav), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        wf.writeframes(pcm.tobytes())


def mix_narration_with_music(
    narration_wav: Path,
    music_path: Path,
    final_wav: Path,
    music_volume: float = 0.14,
):
    """Menggabungkan narasi dan musik latar dengan auto-ducking & loudness standar YouTube (-14 LUFS)."""
    final_wav.parent.mkdir(parents=True, exist_ok=True)
    cmd = [
        "ffmpeg",
        "-y",
        "-i", str(narration_wav),
        "-stream_loop", "-1",
        "-i", str(music_path),
        "-filter_complex",
        (
            f"[1:a]volume={music_volume}[bg];"
            "[bg][0:a]sidechaincompress=threshold=0.03:ratio=6:attack=80:release=400[ducked];"
            "[0:a][ducked]amix=inputs=2:duration=first:dropout_transition=2,"
            "loudnorm=I=-14:TP=-1.5:LRA=11[out]"
        ),
        "-map", "[out]",
        "-ar", "44100",
        "-ac", "2",
        str(final_wav),
    ]
    subprocess.run(cmd, check=True)


def build_wayang_audio(narration_wav: Path, final_wav: Path, custom_music: Path | None = None):
    if custom_music and custom_music.exists():
        bg_music = custom_music
    else:
        bg_music = final_wav.parent / "_auto_slendro_bg.wav"
        with wave.open(str(narration_wav), "rb") as wf:
            dur = wf.getnframes() / float(wf.getframerate()) + 2.0
        generate_slendro_ambient_wav(bg_music, dur)

    mix_narration_with_music(narration_wav, bg_music, final_wav)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--narration", required=True, help="File .wav narasi utama")
    parser.add_argument("--music", default="", help="File musik .mp3/.wav opsional")
    parser.add_argument("--output", required=True, help="File output .wav hasil mixing")
    args = parser.parse_args()

    build_wayang_audio(
        narration_wav=Path(args.narration),
        final_wav=Path(args.output),
        custom_music=Path(args.music) if args.music else None,
    )

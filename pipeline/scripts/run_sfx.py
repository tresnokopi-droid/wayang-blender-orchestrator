#!/usr/bin/env python3
"""Generate SFX P02 via ElevenLabs Sound Effects, simpan ke assets/sfx/.
File yang sudah ada dilewati, jadi aman dijalankan ulang dan hemat kredit.
Butuh env ELEVENLABS_API_KEY.
"""
import os, sys, urllib.request, json

API = "https://api.elevenlabs.io/v1/sound-generation"
OUT = os.path.join(os.path.dirname(__file__), "..", "..", "assets", "sfx")

SFX = {
    "gunungan_buka.mp3": (2.0, False, "Traditional Javanese wayang kulit performance opening, a large leather puppet being swept swiftly across the screen, deep whoosh of stiff buffalo leather, single soft gong resonance at the end, no music, no voices"),
    "manuk_esuk.mp3": (4.0, True, "Quiet Javanese village morning ambience, distant rooster crowing once, small birds chirping in trees, very soft, background layer, no music, no voices"),
    "ketel_mendidih.mp3": (3.0, True, "Old aluminum kettle boiling on a wood stove in a small Indonesian coffee stall, gentle bubbling water, soft steam hiss, short and quiet, no music, no voices"),
    "papan_aturan.mp3": (1.0, False, "Wooden sign board being nailed onto a bamboo wall, two firm hammer taps on wood, short dry knock, no music, no voices"),
    "kursi_bagong.mp3": (2.0, False, "Heavy wooden chair creaking under weight as someone sits down proudly, old teak wood groaning, comedic timing, no music, no voices"),
    "sabet_transisi.mp3": (1.0, False, "Single swift whoosh of a wayang kulit leather puppet sweeping through air, dry leather flutter, very short, no music, no voices"),
    "langkah_warga.mp3": (3.0, False, "Bare feet in sandals walking slowly on packed dirt floor entering a small stall, soft shuffling steps approaching, no music, no voices"),
    "gunungan_tutup.mp3": (2.0, False, "Traditional Javanese wayang kulit closing, a large stiff leather puppet swept slowly through air, dry leather flutter and soft whoosh only, ending with one very deep low bronze gong boom that fades slowly, low pitch, no whistle, no train sound, no high pitched tone, no music, no voices"),
    "kentongan.mp3": (2.0, False, "Javanese wooden slit drum kentongan struck three times, hollow bamboo tok tok tok, village announcement signal, no music, no voices"),
    "reaksi_tawa_warung.mp3": (3.0, False, "Small group of Indonesian villagers laughing warmly at a joke in a coffee stall, a few people chuckling, one or two light hand claps, natural and restrained, not a TV laugh track, no music, no speech"),
}

def main():
    key = os.environ.get("ELEVENLABS_API_KEY")
    if not key:
        sys.exit("ELEVENLABS_API_KEY belum diset")
    os.makedirs(OUT, exist_ok=True)
    paksa = "--paksa" in sys.argv
    hanya = [a for a in sys.argv[1:] if a.endswith(".mp3")]
    for nama, (durasi, loop, prompt) in SFX.items():
        tujuan = os.path.join(OUT, nama)
        if hanya and nama not in hanya:
            continue
        if os.path.exists(tujuan) and not paksa and nama not in hanya:
            print(f"lewati {nama} (sudah ada)")
            continue
        body = json.dumps({"text": prompt, "duration_seconds": durasi,
                           "prompt_influence": 0.4, "loop": loop}).encode()
        req = urllib.request.Request(API, data=body, headers={
            "xi-api-key": key, "Content-Type": "application/json"})
        with urllib.request.urlopen(req) as r:
            data = r.read()
        with open(tujuan, "wb") as f:
            f.write(data)
        print(f"dibuat {nama} loop={loop} {len(data)} byte")

if __name__ == "__main__":
    main()

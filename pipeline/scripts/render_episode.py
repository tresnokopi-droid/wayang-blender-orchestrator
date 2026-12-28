#!/usr/bin/env python3
"""Render episode Warung Semar PER FRAME (deterministik).

Bukan rekam real-time: waktu virtual dimajukan 1/fps per frame,
tiap frame ditangkap dari kanvas komposit, disusun ffmpeg,
audio dialog + musik + SFX ditempel offline sesuai timeline.
Mesin lambat tidak mengubah hasil.
"""
import argparse#!/usr/bin/env python3
"""Render episode Warung Semar PER FRAME (deterministik).

Bukan rekam real-time: waktu virtual dimajukan 1/fps per frame,
tiap frame ditangkap dari kanvas komposit, disusun ffmpeg,
audio dialog + musik + SFX ditempel offline sesuai timeline.
Mesin lambat tidak mengubah hasil.
"""
import argparse, base64, functools, http.server, json, math, pathlib
import socketserver, struct, subprocess, sys, threading, wave

WAJIB = ["kepala", "badan", "kain", "kaki",
         "lengan_atas", "lengan_bawah"]

def serve(root):
    h = functools.partial(http.server.SimpleHTTPRequestHandler, directory=str(root))
    httpd = socketserver.TCPServer(("127.0.0.1", 0), h)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    return httpd, httpd.server_address[1]

def buat_musik_sfx(path, durasi, timeline):
    """Gamelan + SFX prosedural, sama seperti versi HTML."""
    sr = 44100
    n = int(durasi * sr)
    buf = [0.0] * n
    def nada(freq, mulai, dur, vol):
        i0 = int(mulai * sr)
        for i in range(int(dur * sr)):
            if i0 + i >= n: break
            t = i / sr
            env = min(1, t / 0.012) * math.exp(-3.2 * t / dur)
            buf[i0+i] += vol * env * (math.sin(2*math.pi*freq*t)
                                      + 0.25*math.sin(2*math.pi*freq*2.76*t))
    laras = [262, 294, 330, 392, 440, 523]
    pola = [0,2,3,2,4,3,2,1,0,2,3,4,3,2,1,0]
    t, i = 0.0, 0
    while t < durasi:
        nada(laras[pola[i % 16]], t, 0.65, 0.055)
        if i % 4 == 0: nada(laras[pola[i % 16]]/2, t, 1.1, 0.05)
        if i % 16 == 0: nada(98, t, 2.4, 0.10)
        t += 0.43; i += 1
    nada(98, 0, 2.6, 0.30)                      # gong intro
    mulai = {s["id"]: s["mulai"] for s in timeline}
    for k in range(3):                          # kentongan sh02
        nada(740 if k == 2 else 620, mulai.get("sh02", 6) + k*0.22, 0.16, 0.20)
    nada(1560, mulai.get("sh03", 12), 0.7, 0.045)   # ketel
    nada(1760, mulai.get("sh03", 12) + 0.18, 0.6, 0.035)
    nada(520, mulai.get("sh05", 25), 0.14, 0.16)    # pop Warga
    nada(98, durasi - 2.6, 2.6, 0.30)           # gong tutup
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(sr)
        w.writeframes(b"".join(
            struct.pack("<h", int(max(-1, min(1, x)) * 32767)) for x in buf))

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--episode-id", required=True)
    ap.add_argument("--html-path", required=True)
    ap.add_argument("--durasi", type=int, default=75)
    ap.add_argument("--fps", type=int, default=20)
    args = ap.parse_args()
    root = pathlib.Path.cwd()
    if not (root / args.html_path).exists():
        sys.exit(f"GAGAL: file produksi tidak ketemu: {args.html_path}")
    out = root / "episodes" / args.episode_id / "render"
    frames = out / "frames"
    frames.mkdir(parents=True, exist_ok=True)

    from playwright.sync_api import sync_playwright
    httpd, port = serve(root)
    with sync_playwright() as p:
        browser = p.chromium.launch(args=[
            "--autoplay-policy=no-user-gesture-required",
            "--use-gl=swiftshader", "--enable-unsafe-swiftshader"])
        page = browser.new_page(viewport={"width": 540, "height": 960})
        page.on("console", lambda m: print("[browser]", m.text[:200]))
        page.goto(f"http://127.0.0.1:{port}/{args.html_path}",
                  wait_until="networkidle", timeout=120_000)
        page.wait_for_function("window.__rigSiap===true", timeout=240_000)

        # --- PERIKSA KELENGKAPAN SEMUA TOKOH, termasuk Gareng & Bagong
        versi = page.evaluate(
            "[typeof window.__laporanRig, typeof window.renderFramePada]")
        if versi != ["function", "function"]:
            sys.exit("GAGAL: HTML produksi di repo versi lama "
                     f"(__laporanRig={versi[0]}, renderFramePada={versi[1]}). "
                     "Ganti produksi/warung-produksi-p01.html dengan v40.")
        laporan = page.evaluate("window.__laporanRig()")
        kurang = []
        for r in laporan:
            ada = " ".join(r["bagian"])
            miss = [w for w in WAJIB if w not in ada]
            print(f"RIG {r['nama']}: {len(r['bagian'])} potongan "
                  f"[{', '.join(r['bagian'])}]"
                  + (f"  KURANG: {miss}" if miss else "  LENGKAP"))
            if miss: kurang.append(f"{r['nama']} kurang {miss}")
        if kurang:
            sys.exit("GAGAL RENDER, rig tidak lengkap: " + "; ".join(kurang))

        timeline = page.evaluate("window.__timelineP01()")
        total = timeline[-1]["mulai"] + timeline[-1]["dur"]
        print("Timeline:", json.dumps(timeline), "total", round(total, 2), "detik")
        jumlah = int(total * args.fps)
        for f in range(jumlah):
            w = f / args.fps
            page.evaluate(f"window.renderFramePada({w})")
            data = page.evaluate("window.__ambilFrame()")
            (frames / f"f{f:05d}.jpg").write_bytes(
                base64.b64decode(data.split(",", 1)[1]))
            if f % 100 == 0: print(f"frame {f}/{jumlah}")
        browser.close()
    httpd.shutdown()

    # --- AUDIO OFFLINE: dialog per shot + musik/SFX
    musik = out / "musik_sfx.wav"
    buat_musik_sfx(musik, total, timeline)
    inputs = ["-framerate", str(args.fps), "-i", str(frames / "f%05d.jpg"),
              "-i", str(musik)]
    filter_parts = ["[1:a]volume=0.9[musik]"]
    labels = ["[musik]"]
    idx = 2
    for s in timeline:
        kandidat = sorted((root / "audio" / args.episode_id).glob(f"*{s['id']}*")) \
            if (root / "audio" / args.episode_id).exists() else []
        kandidat = [k for k in kandidat if k.suffix.lower() in (".mp3", ".wav", ".ogg")]
        if not kandidat:
            print("audio", s["id"], "tidak ada file, dilewati"); continue
        inputs += ["-i", str(kandidat[0])]
        ms = int(s["mulai"] * 1000)
        filter_parts.append(f"[{idx}:a]adelay={ms}|{ms}[a{idx}]")
        labels.append(f"[a{idx}]"); idx += 1
        print("audio", s["id"], kandidat[0].name, "di", round(s["mulai"], 2), "detik")
    filter_parts.append("".join(labels) +
        f"amix=inputs={len(labels)}:duration=first:normalize=0[aout]")
    tujuan = out / f"{args.episode_id}-render.mp4"
    cmd = ["ffmpeg", "-y", *inputs,
           "-filter_complex", ";".join(filter_parts),
           "-map", "0:v", "-map", "[aout]",
           "-c:v", "libx264", "-pix_fmt", "yuv420p", "-r", "30",
           "-c:a", "aac", "-b:a", "160k", "-t", str(total), str(tujuan)]
    print("ffmpeg:", " ".join(cmd[:8]), "...")
    subprocess.run(cmd, check=True)
    print("Render tersimpan:", tujuan, tujuan.stat().st_size, "byte")

if __name__ == "__main__":
    main()
, base64,#!/usr/bin/env python3
"""Render episode Warung Semar PER FRAME (deterministik).

Bukan rekam real-time: waktu virtual dimajukan 1/fps per frame,
tiap frame ditangkap dari kanvas komposit, disusun ffmpeg,
audio dialog + musik + SFX ditempel offline sesuai timeline.
Mesin lambat tidak mengubah hasil.
"""
import argparse, base64, functools, http.server, json, math, pathlib
import socketserver, struct, subprocess, sys, threading, wave

WAJIB = ["kepala", "badan", "kain", "kaki",
         "lengan_atas", "lengan_bawah"]

def serve(root):
    h = functools.partial(http.server.SimpleHTTPRequestHandler, directory=str(root))
    httpd = socketserver.TCPServer(("127.0.0.1", 0), h)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    return httpd, httpd.server_address[1]

def buat_musik_sfx(path, durasi, timeline):
    """Gamelan + SFX prosedural, sama seperti versi HTML."""
    sr = 44100
    n = int(durasi * sr)
    buf = [0.0] * n
    def nada(freq, mulai, dur, vol):
        i0 = int(mulai * sr)
        for i in range(int(dur * sr)):
            if i0 + i >= n: break
            t = i / sr
            env = min(1, t / 0.012) * math.exp(-3.2 * t / dur)
            buf[i0+i] += vol * env * (math.sin(2*math.pi*freq*t)
                                      + 0.25*math.sin(2*math.pi*freq*2.76*t))
    laras = [262, 294, 330, 392, 440, 523]
    pola = [0,2,3,2,4,3,2,1,0,2,3,4,3,2,1,0]
    t, i = 0.0, 0
    while t < durasi:
        nada(laras[pola[i % 16]], t, 0.65, 0.055)
        if i % 4 == 0: nada(laras[pola[i % 16]]/2, t, 1.1, 0.05)
        if i % 16 == 0: nada(98, t, 2.4, 0.10)
        t += 0.43; i += 1
    nada(98, 0, 2.6, 0.30)                      # gong intro
    mulai = {s["id"]: s["mulai"] for s in timeline}
    for k in range(3):                          # kentongan sh02
        nada(740 if k == 2 else 620, mulai.get("sh02", 6) + k*0.22, 0.16, 0.20)
    nada(1560, mulai.get("sh03", 12), 0.7, 0.045)   # ketel
    nada(1760, mulai.get("sh03", 12) + 0.18, 0.6, 0.035)
    nada(520, mulai.get("sh05", 25), 0.14, 0.16)    # pop Warga
    nada(98, durasi - 2.6, 2.6, 0.30)           # gong tutup
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(sr)
        w.writeframes(b"".join(
            struct.pack("<h", int(max(-1, min(1, x)) * 32767)) for x in buf))

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--episode-id", required=True)
    ap.add_argument("--html-path", required=True)
    ap.add_argument("--durasi", type=int, default=75)
    ap.add_argument("--fps", type=int, default=20)
    args = ap.parse_args()
    root = pathlib.Path.cwd()
    if not (root / args.html_path).exists():
        sys.exit(f"GAGAL: file produksi tidak ketemu: {args.html_path}")
    out = root / "episodes" / args.episode_id / "render"
    frames = out / "frames"
    frames.mkdir(parents=True, exist_ok=True)

    from playwright.sync_api import sync_playwright
    httpd, port = serve(root)
    with sync_playwright() as p:
        browser = p.chromium.launch(args=[
            "--autoplay-policy=no-user-gesture-required",
            "--use-gl=swiftshader", "--enable-unsafe-swiftshader"])
        page = browser.new_page(viewport={"width": 540, "height": 960})
        page.on("console", lambda m: print("[browser]", m.text[:200]))
        page.goto(f"http://127.0.0.1:{port}/{args.html_path}",
                  wait_until="networkidle", timeout=120_000)
        page.wait_for_function("window.__rigSiap===true", timeout=240_000)

        # --- PERIKSA KELENGKAPAN SEMUA TOKOH, termasuk Gareng & Bagong
        versi = page.evaluate(
            "[typeof window.__laporanRig, typeof window.renderFramePada]")
        if versi != ["function", "function"]:
            sys.exit("GAGAL: HTML produksi di repo versi lama "
                     f"(__laporanRig={versi[0]}, renderFramePada={versi[1]}). "
                     "Ganti produksi/warung-produksi-p01.html dengan v40.")
        laporan = page.evaluate("window.__laporanRig()")
        kurang = []
        for r in laporan:
            ada = " ".join(r["bagian"])
            miss = [w for w in WAJIB if w not in ada]
            print(f"RIG {r['nama']}: {len(r['bagian'])} potongan "
                  f"[{', '.join(r['bagian'])}]"
                  + (f"  KURANG: {miss}" if miss else "  LENGKAP"))
            if miss: kurang.append(f"{r['nama']} kurang {miss}")
        if kurang:
            sys.exit("GAGAL RENDER, rig tidak lengkap: " + "; ".join(kurang))

        timeline = page.evaluate("window.__timelineP01()")
        total = timeline[-1]["mulai"] + timeline[-1]["dur"]
        print("Timeline:", json.dumps(timeline), "total", round(total, 2), "detik")
        jumlah = int(total * args.fps)
        for f in range(jumlah):
            w = f / args.fps
            page.evaluate(f"window.renderFramePada({w})")
            data = page.evaluate("window.__ambilFrame()")
            (frames / f"f{f:05d}.jpg").write_bytes(
                base64.b64decode(data.split(",", 1)[1]))
            if f % 100 == 0: print(f"frame {f}/{jumlah}")
        browser.close()
    httpd.shutdown()

    # --- AUDIO OFFLINE: dialog per shot + musik/SFX
    musik = out / "musik_sfx.wav"
    buat_musik_sfx(musik, total, timeline)
    inputs = ["-framerate", str(args.fps), "-i", str(frames / "f%05d.jpg"),
              "-i", str(musik)]
    filter_parts = ["[1:a]volume=0.9[musik]"]
    labels = ["[musik]"]
    idx = 2
    for s in timeline:
        kandidat = sorted((root / "audio" / args.episode_id).glob(f"*{s['id']}*")) \
            if (root / "audio" / args.episode_id).exists() else []
        kandidat = [k for k in kandidat if k.suffix.lower() in (".mp3", ".wav", ".ogg")]
        if not kandidat:
            print("audio", s["id"], "tidak ada file, dilewati"); continue
        inputs += ["-i", str(kandidat[0])]
        ms = int(s["mulai"] * 1000)
        filter_parts.append(f"[{idx}:a]adelay={ms}|{ms}[a{idx}]")
        labels.append(f"[a{idx}]"); idx += 1
        print("audio", s["id"], kandidat[0].name, "di", round(s["mulai"], 2), "detik")
    filter_parts.append("".join(labels) +
        f"amix=inputs={len(labels)}:duration=first:normalize=0[aout]")
    tujuan = out / f"{args.episode_id}-render.mp4"
    cmd = ["ffmpeg", "-y", *inputs,
           "-filter_complex", ";".join(filter_parts),
           "-map", "0:v", "-map", "[aout]",
           "-c:v", "libx264", "-pix_fmt", "yuv420p", "-r", "30",
           "-c:a", "aac", "-b:a", "160k", "-t", str(total), str(tujuan)]
    print("ffmpeg:", " ".join(cmd[:8]), "...")
    subprocess.run(cmd, check=True)
    print("Render tersimpan:", tujuan, tujuan.stat().st_size, "byte")

if __name__ == "__main__":
    main()
 functools, http.server, json, math, pathlib
import socketserver, struct, subprocess, sys, threading, wave

WAJIB = ["kepala", "badan", "kain", "kaki",
         "lengan_atas", "lengan_bawah"]

def serve(root):
    h = functools.partial(http.server.SimpleHTTPRequestHandler, directory=str(root))
    httpd = socketserver.TCPServer(("127.0.0.1", 0), h)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    return httpd, httpd.server_address[1]

def buat_musik_sfx(path, durasi, timeline):
    """Gamelan + SFX prosedural, sama seperti versi HTML."""
    sr = 44100
    n = int(durasi * sr)
    buf = [0.0] * n
    def nada(freq, mulai, dur, vol):
        i0 = int(mulai * sr)
        for i in range(int(dur * sr)):
            if i0 + i >= n: break
            t = i / sr
            env = min(1, t / 0.012) * math.exp(-3.2 * t / dur)
            buf[i0+i] += vol * env * (math.sin(2*math.pi*freq*t)
                                      + 0.25*math.sin(2*math.pi*freq*2.76*t))
    laras = [262, 294, 330, 392, 440, 523]
    pola = [0,2,3,2,4,3,2,1,0,2,3,4,3,2,1,0]
    t, i = 0.0, 0
    while t < durasi:
        nada(laras[pola[i % 16]], t, 0.65, 0.055)
        if i % 4 == 0: nada(laras[pola[i % 16]]/2, t, 1.1, 0.05)
        if i % 16 == 0: nada(98, t, 2.4, 0.10)
        t += 0.43; i += 1
    nada(98, 0, 2.6, 0.30)                      # gong intro
    mulai = {s["id"]: s["mulai"] for s in timeline}
    for k in range(3):                          # kentongan sh02
        nada(740 if k == 2 else 620, mulai.get("sh02", 6) + k*0.22, 0.16, 0.20)
    nada(1560, mulai.get("sh03", 12), 0.7, 0.045)   # ketel
    nada(1760, mulai.get("sh03", 12) + 0.18, 0.6, 0.035)
    nada(520, mulai.get("sh05", 25), 0.14, 0.16)    # pop Warga
    nada(98, durasi - 2.6, 2.6, 0.30)           # gong tutup
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(sr)
        w.writeframes(b"".join(
            struct.pack("<h", int(max(-1, min(1, x)) * 32767)) for x in buf))

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--episode-id", required=True)
    ap.add_argument("--html-path", required=True)
    ap.add_argument("--durasi", type=int, default=75)
    ap.add_argument("--fps", type=int, default=20)
    args = ap.parse_args()
    root = pathlib.Path.cwd()
    if not (root / args.html_path).exists():
        sys.exit(f"GAGAL: file produksi tidak ketemu: {args.html_path}")
    out = root / "episodes" / args.episode_id / "render"
    frames = out / "frames"
    frames.mkdir(parents=True, exist_ok=True)

    from playwright.sync_api import sync_playwright
    httpd, port = serve(root)
    with sync_playwright() as p:
        browser = p.chromium.launch(args=[
            "--autoplay-policy=no-user-gesture-required",
            "--use-gl=swiftshader", "--enable-unsafe-swiftshader"])
        page = browser.new_page(viewport={"width": 540, "height": 960})
        page.on("console", lambda m: print("[browser]", m.text[:200]))
        page.goto(f"http://127.0.0.1:{port}/{args.html_path}",
                  wait_until="networkidle", timeout=120_000)
        page.wait_for_function("window.__rigSiap===true", timeout=240_000)

        # --- PERIKSA KELENGKAPAN SEMUA TOKOH, termasuk Gareng & Bagong
        laporan = page.evaluate("window.__laporanRig()")
        kurang = []
        for r in laporan:
            ada = " ".join(r["bagian"])
            miss = [w for w in WAJIB if w not in ada]
            print(f"RIG {r['nama']}: {len(r['bagian'])} potongan "
                  f"[{', '.join(r['bagian'])}]"
                  + (f"  KURANG: {miss}" if miss else "  LENGKAP"))
            if miss: kurang.append(f"{r['nama']} kurang {miss}")
        if kurang:
            sys.exit("GAGAL RENDER, rig tidak lengkap: " + "; ".join(kurang))

        timeline = page.evaluate("window.__timelineP01()")
        total = timeline[-1]["mulai"] + timeline[-1]["dur"]
        print("Timeline:", json.dumps(timeline), "total", round(total, 2), "detik")
        jumlah = int(total * args.fps)
        for f in range(jumlah):
            w = f / args.fps
            page.evaluate(f"window.renderFramePada({w})")
            data = page.evaluate("window.__ambilFrame()")
            (frames / f"f{f:05d}.jpg").write_bytes(
                base64.b64decode(data.split(",", 1)[1]))
            if f % 100 == 0: print(f"frame {f}/{jumlah}")
        browser.close()
    httpd.shutdown()

    # --- AUDIO OFFLINE: dialog per shot + musik/SFX
    musik = out / "musik_sfx.wav"
    buat_musik_sfx(musik, total, timeline)
    inputs = ["-framerate", str(args.fps), "-i", str(frames / "f%05d.jpg"),
              "-i", str(musik)]
    filter_parts = ["[1:a]volume=0.9[musik]"]
    labels = ["[musik]"]
    idx = 2
    for s in timeline:
        kandidat = sorted((root / "audio" / args.episode_id).glob(f"*{s['id']}*")) \
            if (root / "audio" / args.episode_id).exists() else []
        kandidat = [k for k in kandidat if k.suffix.lower() in (".mp3", ".wav", ".ogg")]
        if not kandidat:
            print("audio", s["id"], "tidak ada file, dilewati"); continue
        inputs += ["-i", str(kandidat[0])]
        ms = int(s["mulai"] * 1000)
        filter_parts.append(f"[{idx}:a]adelay={ms}|{ms}[a{idx}]")
        labels.append(f"[a{idx}]"); idx += 1
        print("audio", s["id"], kandidat[0].name, "di", round(s["mulai"], 2), "detik")
    filter_parts.append("".join(labels) +
        f"amix=inputs={len(labels)}:duration=first:normalize=0[aout]")
    tujuan = out / f"{args.episode_id}-render.mp4"
    cmd = ["ffmpeg", "-y", *inputs,
           "-filter_complex", ";".join(filter_parts),
           "-map", "0:v", "-map", "[aout]",
           "-c:v", "libx264", "-pix_fmt", "yuv420p", "-r", "30",
           "-c:a", "aac", "-b:a", "160k", "-t", str(total), str(tujuan)]
    print("ffmpeg:", " ".join(cmd[:8]), "...")
    subprocess.run(cmd, check=True)
    print("Render tersimpan:", tujuan, tujuan.stat().st_size, "byte")

if __name__ == "__main__":
    main()

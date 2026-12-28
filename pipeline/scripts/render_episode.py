#!/usr/bin/env python3
"""Render episode Warung Semar headless.

Membuka file produksi HTML di Chromium headless, menekan tombol
REKAM RENDER (#btnRender), menunggu download video selesai,
menyimpannya ke episodes/<id>/render/.
"""
import argparse, functools, http.server, pathlib, socketserver, threading, sys

def serve(root: pathlib.Path):
    handler = functools.partial(http.server.SimpleHTTPRequestHandler, directory=str(root))
    httpd = socketserver.TCPServer(("127.0.0.1", 0), handler)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    return httpd, httpd.server_address[1]

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--episode-id", required=True)
    ap.add_argument("--html-path", required=True)
    ap.add_argument("--durasi", type=int, default=75)
    args = ap.parse_args()

    root = pathlib.Path.cwd()
    html = root / args.html_path
    if not html.exists():
        sys.exit(f"GAGAL: file produksi tidak ketemu: {args.html_path} "
                 f"(upload HTML produksi ke path itu dulu)")
    out_dir = root / "episodes" / args.episode_id / "render"
    out_dir.mkdir(parents=True, exist_ok=True)

    from playwright.sync_api import sync_playwright
    httpd, port = serve(root)
    url = f"http://127.0.0.1:{port}/{args.html_path}"
    print("Buka:", url)
    with sync_playwright() as p:
        browser = p.chromium.launch(args=[
            "--autoplay-policy=no-user-gesture-required",
            "--use-gl=swiftshader",          # WebGL Three.js tanpa GPU
            "--enable-unsafe-swiftshader",
        ])
        page = browser.new_page(viewport={"width": 540, "height": 960},
                                accept_downloads=True)
        page.on("console", lambda m: print("[browser]", m.text[:200]))
        page.goto(url, wait_until="networkidle", timeout=120_000)
        # tunggu rig + daftar file repo selesai dimuat
        page.wait_for_selector("#btnRender", timeout=60_000)
        page.wait_for_timeout(8_000)
        print("Tekan REKAM RENDER, tunggu download maks", args.durasi + 120, "detik")
        with page.expect_download(timeout=(args.durasi + 120) * 1000) as dl:
            page.click("#btnRender")
        download = dl.value
        nama = download.suggested_filename or f"{args.episode_id}.webm"
        tujuan = out_dir / f"{args.episode_id}-render{pathlib.Path(nama).suffix}"
        download.save_as(str(tujuan))
        browser.close()
    httpd.shutdown()
    print("Render tersimpan:", tujuan, tujuan.stat().st_size, "byte")

if __name__ == "__main__":
    main()

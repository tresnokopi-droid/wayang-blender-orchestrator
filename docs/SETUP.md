# Setup RemenJawa Pipeline v2

## Alur
Issue "Episode baru" (atau baris Sheet) -> Gemini (naskah + rencana adegan) -> suara + gamelan
-> aset (hero/klip Gemini app, Kaggle GPU) -> Blender 3D pendek (CPU) -> Remotion + FFmpeg -> Drive -> komentar di Issue.

## Peran tiap tahap
| Tahap | Tempat | Opsional? |
|---|---|---|
| Orkestrasi | GitHub Issues + Actions (+ Claude via GitHub MCP bila terhubung) | Tidak |
| Antrean | Google Sheet tab `Pipeline` | Tidak |
| Gambar | Kaggle (SDXL-Turbo) + Gemini app (hero manual) | Ya, ada cadangan |
| Klip | Kaggle (LTX-Video, eksperimental) + Veo di Gemini app (manual) | Ya, ada cadangan |
| 3D | Blender CPU, maks 45 detik | Ya (SKIP_BLENDER=1) |
| Perakitan | Remotion + FFmpeg | Cadangan: klip 3D Blender murni |

## Secrets (Settings > Secrets and variables > Actions)
| Nama | Keterangan |
|---|---|
| GEMINI_API_KEY | Kunci AI Studio |
| GOOGLE_CREDENTIALS_JSON | JSON service account (Sheets) |
| GOOGLE_SHEET_ID | ID Sheet |
| GOOGLE_DRIVE_FOLDER_ID | Folder induk di Drive |
| GDRIVE_UPLOAD_WEBHOOK_URL | URL Apps Script unggah (mengatasi kuota service account) |
| KAGGLE_USERNAME, KAGGLE_KEY | Dari kaggle.com > Settings > API. Opsional |

Variables (opsional): `GEMINI_MODELS` (nama model dipisah koma), `BLENDER_ENGINE` (EEVEE | WORKBENCH | CYCLES).

## Header Sheet (baris 1, persis)
`ID_Konten, Topik_Masalah, Tokoh_Utama, Status_Gate, Issue_No, Output_URL, Error`

Status: kosong/IDEA/READY_TO_RENDER -> RENDERING -> VIDEO_READY atau FAILED.

## Aset manual dari Gemini app
- Gambar hero: `assets_library/hero/<nama>.png`; nama file memuat `asset_hint` adegan (contoh `semar_hero.png`).
- Klip Veo: `assets_library/clips/<nama>.mp4`; nama memuat `asset_hint`.
- Unggah lewat web GitHub (batas 25 MB per file) atau Codespaces untuk file lebih besar.

## Kaggle (sekali)
Akun Kaggle terverifikasi telepon (untuk internet + GPU). Notebook dibuat otomatis oleh `scripts/kaggle_runner.py`.
Kuota GPU mingguan terbatas; `MAX_IMAGES` (6) dan `MAX_CLIPS` (2) membatasi pemakaian.

## Keamanan
- Workflow antrean dari Issue hanya menerima pembuat Issue berstatus OWNER.
- Jangan commit kunci/token. Gunakan Secrets.

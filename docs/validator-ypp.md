Validator YPP - Inauthentic Content
Warung Semar / Punakawan
Cek sebelum render. Semua HARUS PASS.
Jalankan: python validator_ypp_v2.py storyboard.json --prev storyboard_episode_lalu.json

1. Analisis Orisinal
 Ada opini / tafsir manusia, bukan skrip AI mentah
 Ada riset / referensi lakon, dalang, atau sumber topik
 Punchline / konflik khas Punakawan, bukan generik
 Field analisis_orisinal di storyboard minimal 80 karakter
 Field referensi minimal 1 sumber nyata
2. Variasi Struktur
 Pembuka konflik beda dari episode sebelumnya
 Urutan segmen tidak identik
 Blocking beda: depan meja / belakang meja / luar warung
 Ritme dialog & pacing tidak copy-paste
 Editing aktif tiap 5-8 detik: zoom, grafik, SFX, cut
 Shot di atas 8 detik wajib field editing diisi, contoh punch zoom + teks pop
 Field blocking dan pembuka diisi, beda dari episode lalu
3. Anti Shock Bait
 Janji judul/thumbnail dibayar di 30-60 detik pertama
 Kata kunci hook muncul di dialog 60 detik pertama
 Tidak ada visual AI realistis menipu (bencana/duka palsu)
 Hook tidak over-promise
4. Bukan Fake Expert
 Semar/Punakawan = karakter fiksi satire, bukan pakar
 Topik sensitif (kesehatan, finansial, hukum, politik) = posisi narator riset
 Referensi kredibel di layar/deskripsi bila perlu
 Disclaimer edukasi bila topik berat
5. Disclosure AI
 Cek visual/audio realistis menyerupai manusia nyata?
 Jika ya: nyalakan Altered or Synthetic Content di YouTube Studio
 Jika animasi wayang non-realistis: opsional, catat keputusan
6. Konsistensi Masuk Tokoh
 Field masuk_tokoh diisi, contoh warga shot 5, semar shot 9
 Tokoh tidak tampil dan tidak dialog sebelum shot masuknya
 Bayangan tokoh ikut hilang sebelum dia masuk
Aturan Punakawan (tetap)
 Semar ayah, Gareng anak 1, Petruk 2, Bagong bungsu
 Adik panggil kakak pakai nama, bukan Kang
 Bagong tanpa kuncung, hanya Semar berkuncung
 'lo le lo le' dan 'blegegeg' tidak digabung
 Blegegeg didahului HHMMM berat
Field storyboard.json yang dicek validator
judul, hook, thumbnail_text, topik_sensitif, disclaimer,
referensi, analisis_orisinal, blocking, pembuka, masuk_tokoh,
altered_content_label, visual_realistis,
shots[] berisi id, durasi, dialog, editing bila shot di atas 8 detik


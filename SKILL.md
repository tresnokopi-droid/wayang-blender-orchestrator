---
name: wayang-visual-effects
description: Efek visual wayang kulit untuk Remotion - kelir, blencong, bayangan dalang, gunungan, partikel emas
---
# Wayang Visual Effects
## Palet
kelir #F3D9A4 | emas #F7D774 | coklat tua #1A0D02 | merah bata #9E2B1E | hitam tinta #120A04
## Layer (bawah ke atas)
1. kelir.webp (scale 1.05, drift pelan)
2. BlencongGlow: radial-gradient emas, opacity berdenyut sin(frame/18)*0.08+0.32, posisi 50% 32%
3. Bayangan tokoh: copy PNG, brightness(0) blur(18px) opacity .45, offset (+28,+20) -> rasa dalang di balik kelir
4. Tokoh PNG transparan: masuk spring damping 14, goyang rotate sin(frame/22)*1.2deg, napas scale 1+sin(frame/30)*0.008
5. Gunungan: pembuka scale .8->1.15 + fade, penutup kebalikannya; jangan tampil bersama tokoh penuh
6. Partikel emas: 60 titik, naik pelan, opacity acak seeded (jangan Math.random tanpa seed)
7. Vignette + grain: radial gelap tepi, grain opacity .06
8. Teks: judul serif emas tracking lebar, caption putih di pita coklat bawah, kata aktif emas
## Gerakan baku
- Masuk tokoh: dari kiri/kanan seperti ditancap di debog, bukan fade biasa
- Perang: tokoh saling mendekat 40px, shake 2px 6 frame, flash emas 3 frame
- Pusaka: glow drop-shadow emas membesar, partikel meledak radial
- Transisi adegan: gunungan lewat tengah (wipe), bukan crossfade
## Larangan
Jangan neon, jangan 3D glossy, jangan teks sans modern besar. Semua terasa kulit, lampu minyak, kain.

## Implementasi HyperFrames
- Satu episode satu index.html, root data-composition-id/data-width/data-height/data-start/data-duration
- Timeline GSAP paused, daftarkan window.__timelines[id]=tl
- Layer = img absolut, parallax = geser x sebanding data-parallax
- Partikel deterministik dari index, dilarang Math.random
- Bayangan dalang: filter drop-shadow atau copy siluet blur offset

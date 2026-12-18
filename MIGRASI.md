# Migrasi Remotion -> HyperFrames
src/WayangEpisode.tsx -> index.html
src/effects.tsx -> assets/wayang.css + timeline GSAP
props React -> ganti teks/src langsung di HTML hasil generate
spring/interpolate -> gsap.timeline paused, didaftarkan ke window.__timelines[id]
Aset dan skill tidak berubah. Remotion disimpan sebagai cadangan di repo lama.

# Lighting dan rendering

## Studio inspeksi (`render.studio`)

- Rig 3 titik area light berskala ukuran aset: key hangat kiri-depan-atas (1,0), fill besar kanan
  (0,3), rim dingin belakang (0,7). Daya area light naik dengan kuadrat ukuran aset.
- Cyclorama (lantai melengkung ke dinding) abu netral roughness 0,65: bayangan kontak terlihat, tanpa garis horizon.
- HDRI lemah (0,5) untuk pantulan logam. Bawaan offline: `render.builtin_hdri("interior"|"courtyard"|
  "city"|"forest"|"sunrise"|"sunset"|"night")` dari `datafiles/studiolights/world`. Poly Haven untuk
  lighting environment nyata (MCP `import_asset` asset_type=hdris).
- Kamera melihat latar abu polos (Light Path "Is Camera Ray"), HDRI hanya untuk cahaya/pantulan.
- Rig (lampu + backdrop) berputar mengikuti azimut kamera tiap view: semua sudut mendapat cahaya
  dan latar setara. Tanpa ini tampak belakang gelap dan memantulkan warna HDRI.

## Pass inspeksi

| Pass | Untuk menilai |
|---|---|
| beauty | material, pencahayaan, kesan akhir |
| clay (material override abu) | bentuk, siluet, proporsi tanpa distraksi material |
| wire (node Wireframe) | kepadatan dan distribusi poligon (tampil sebagai segitiga) |
| close-up (lens 85 mm) | detail kecil: dial, teks, knob, sambungan, kontak |
| baked | kesetiaan bake dibanding sumber |

## Pengaturan

- Cycles GPU (`render.use_gpu`: OPTIX > CUDA > HIP > ONEAPI > METAL), denoise, adaptive sampling.
  Preview 64 spp 960x720; final 256 spp 1600x1200.
- View transform AgX (fallback Filmic/Standard). Jangan pakai Standard untuk penilaian material:
  highlight terpotong.
- Lensa 50 sampai 60 mm untuk seluruh objek (distorsi rendah), 85 sampai 100 mm untuk close-up.
- Ambient occlusion: Cycles menghitung GI penuh, tidak perlu AO terpisah untuk render. Untuk real-time,
  AO di-bake ke kanal R ORM.
- EEVEE (`BLENDER_EEVEE`) untuk preview cepat interaktif; nilai akhir tetap Cycles.

## Real-time (Three.js) berbeda dari render

Render Cycles adalah acuan kualitas bentuk/material, bukan prediksi tampilan web. Di web: environment
map (PMREM) wajib untuk logam, tone mapping ACES/AgX, shadow map terbatas. Uji GLB di aplikasi
sebenarnya (skill `glb-pipeline`, Playwright screenshot) sebelum menyatakan selesai.

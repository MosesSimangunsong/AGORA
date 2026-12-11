# city : brief modeling Blender

Jalur utama: bangun tiap aset sendiri dengan skill blender-3d-artist (bkit). Satu skrip per jenis di src/<id>.py dari templates/asset_template.py; META.size = [X lebar, Y kedalaman, Z tinggi] Blender (= size manifest [x, z, y]); depan -Y Blender (glTF +Z); dasar-tengah di origin. meshy.md hanya fallback bila pengguna memintanya.

Gaya bersama: Realistic contemporary Indonesian city centre (pusat kota) at true real-world scale, built procedurally in Blender (bkit + bkit.arch), no Meshy. Javanese alun-alun layout: open square with a white obelisk monument, colonial white city hall with clock tower to the north, shophouse (ruko) row with awnings to the east, park with a joglo pendopo to the west, bus stop and bank to the south. Palette: colonial white #ECE8DF, ruko cream #E6D8B8 / salmon #D99A7E / teal #7FB2A8 / sky #9DB9D3, terracotta roof #9E4A2C, glass curtain wall #4E7489, granite #5B5753, andesite #7C7A74, asphalt #3A3B3D, street-sign green #1E6B45. Tileable 512 px textures with height-derived normal maps (plaster with tropical rain stains, curtain wall, apartment window bays, roof tiles, granite, andesite, teak, rolling shutters); small 1-segment bevels. Flat walkable ground at y=0 with painted road markings and black-white curbs..

## detail / angkot (wajib)

- Brief: Teal angkot microbus with open left sliding door, route board 'KOTA - TERMINAL', stopped at the bus stop.

- META: name='angkot', size=[1.635, 4.032, 2.172], tris_budget=1270, instans=1

- Skrip: assets/maps/city/src/angkot.py

- Build: blender -b --factory-startup --python-exit-code 1 -P .claude/skills/blender-3d-artist/scripts/run_asset.py -- assets/maps/city/src/angkot.py --out assets/maps/city/src/out/angkot --bake 1024 --lod --publish assets/maps/city/raw/angkot.glb

## detail / gerobak-bakso (wajib)

- Brief: Indonesian bakso street-food cart: teak body 'BAKSO MALANG', glass display, soup pot, tin roof, two bicycle wheels, plastic stools.

- META: name='gerobak-bakso', size=[2.402, 1.41, 2.05], tris_budget=1490, instans=2

- Skrip: assets/maps/city/src/gerobak-bakso.py

- Build: blender -b --factory-startup --python-exit-code 1 -P .claude/skills/blender-3d-artist/scripts/run_asset.py -- assets/maps/city/src/gerobak-bakso.py --out assets/maps/city/src/out/gerobak-bakso --bake 1024 --lod --publish assets/maps/city/raw/gerobak-bakso.glb

## detail / lampu-jalan (wajib)

- Brief: 8 m galvanised street light (PJU): concrete footing, tapered pole, 1.3 m arm, LED cobra head.

- META: name='lampu-jalan', size=[0.4, 1.85, 8.02], tris_budget=250, instans=15

- Skrip: assets/maps/city/src/lampu-jalan.py

- Build: blender -b --factory-startup --python-exit-code 1 -P .claude/skills/blender-3d-artist/scripts/run_asset.py -- assets/maps/city/src/lampu-jalan.py --out assets/maps/city/src/out/lampu-jalan --bake 1024 --lod --publish assets/maps/city/raw/lampu-jalan.glb

## detail / lampu-lalulintas (wajib)

- Brief: Traffic signal on a 3.6 m pole: two three-aspect heads, red countdown timer, pedestrian push button.

- META: name='lampu-lalulintas', size=[0.485, 0.64, 3.8], tris_budget=710, instans=4

- Skrip: assets/maps/city/src/lampu-lalulintas.py

- Build: blender -b --factory-startup --python-exit-code 1 -P .claude/skills/blender-3d-artist/scripts/run_asset.py -- assets/maps/city/src/lampu-lalulintas.py --out assets/maps/city/src/out/lampu-lalulintas --bake 1024 --lod --publish assets/maps/city/raw/lampu-lalulintas.glb

## detail / mobil-mpv-hitam (wajib)

- Brief: Parked black MPV, plate 'B 9017 AGR'.

- META: name='mobil-mpv-hitam', size=[1.87, 4.534, 1.762], tris_budget=1270, instans=3

- Skrip: assets/maps/city/src/mobil-mpv-hitam.py

- Build: blender -b --factory-startup --python-exit-code 1 -P .claude/skills/blender-3d-artist/scripts/run_asset.py -- assets/maps/city/src/mobil-mpv-hitam.py --out assets/maps/city/src/out/mobil-mpv-hitam --bake 1024 --lod --publish assets/maps/city/raw/mobil-mpv-hitam.glb

## detail / mobil-mpv-silver (wajib)

- Brief: Parked silver MPV (family car), plate 'D 1290 AA'.

- META: name='mobil-mpv-silver', size=[1.87, 4.534, 1.762], tris_budget=1200, instans=4

- Skrip: assets/maps/city/src/mobil-mpv-silver.py

- Build: blender -b --factory-startup --python-exit-code 1 -P .claude/skills/blender-3d-artist/scripts/run_asset.py -- assets/maps/city/src/mobil-mpv-silver.py --out assets/maps/city/src/out/mobil-mpv-silver --bake 1024 --lod --publish assets/maps/city/raw/mobil-mpv-silver.glb

## detail / mobil-sedan-merah (wajib)

- Brief: Parked red sedan, plate 'B 2208 KT'.

- META: name='mobil-sedan-merah', size=[1.88, 4.634, 1.502], tris_budget=1280, instans=3

- Skrip: assets/maps/city/src/mobil-sedan-merah.py

- Build: blender -b --factory-startup --python-exit-code 1 -P .claude/skills/blender-3d-artist/scripts/run_asset.py -- assets/maps/city/src/mobil-sedan-merah.py --out assets/maps/city/src/out/mobil-sedan-merah --bake 1024 --lod --publish assets/maps/city/raw/mobil-sedan-merah.glb

## detail / mobil-sedan-putih (wajib)

- Brief: Parked white sedan, plate 'B 1745 AG'.

- META: name='mobil-sedan-putih', size=[1.88, 4.634, 1.502], tris_budget=1220, instans=4

- Skrip: assets/maps/city/src/mobil-sedan-putih.py

- Build: blender -b --factory-startup --python-exit-code 1 -P .claude/skills/blender-3d-artist/scripts/run_asset.py -- assets/maps/city/src/mobil-sedan-putih.py --out assets/maps/city/src/out/mobil-sedan-putih --bake 1024 --lod --publish assets/maps/city/raw/mobil-sedan-putih.glb

## detail / parkir-motor (wajib)

- Brief: Row of four parked scooters (red, black, blue, white) on a concrete pad, typical in front of ruko.

- META: name='parkir-motor', size=[3.4, 1.9, 1.018], tris_budget=2120, instans=2

- Skrip: assets/maps/city/src/parkir-motor.py

- Build: blender -b --factory-startup --python-exit-code 1 -P .claude/skills/blender-3d-artist/scripts/run_asset.py -- assets/maps/city/src/parkir-motor.py --out assets/maps/city/src/out/parkir-motor --bake 1024 --lod --publish assets/maps/city/raw/parkir-motor.glb

## detail / pohon-glodokan (wajib)

- Brief: Glodokan tiang (Polyalthia longifolia) street tree: slim columnar weeping canopy 8 m on a cast-iron tree grate.

- META: name='pohon-glodokan', size=[1.993, 2.028, 8.083], tris_budget=700, instans=10

- Skrip: assets/maps/city/src/pohon-glodokan.py

- Build: blender -b --factory-startup --python-exit-code 1 -P .claude/skills/blender-3d-artist/scripts/run_asset.py -- assets/maps/city/src/pohon-glodokan.py --out assets/maps/city/src/out/pohon-glodokan --bake 1024 --lod --publish assets/maps/city/raw/pohon-glodokan.glb

## detail / pohon-trembesi (wajib)

- Brief: Rain tree (trembesi) for the city park: short branching trunk, wide flat umbrella canopy, ring of andesite seats.

- META: name='pohon-trembesi', size=[6.992, 6.919, 5.955], tris_budget=1400, instans=2

- Skrip: assets/maps/city/src/pohon-trembesi.py

- Build: blender -b --factory-startup --python-exit-code 1 -P .claude/skills/blender-3d-artist/scripts/run_asset.py -- assets/maps/city/src/pohon-trembesi.py --out assets/maps/city/src/out/pohon-trembesi --bake 1024 --lod --publish assets/maps/city/raw/pohon-trembesi.glb

## detail / taksi (wajib)

- Brief: Blue city taxi with yellow 'TAKSI' roof sign, parked at the square kerb.

- META: name='taksi', size=[1.88, 4.634, 1.672], tris_budget=1410, instans=1

- Skrip: assets/maps/city/src/taksi.py

- Build: blender -b --factory-startup --python-exit-code 1 -P .claude/skills/blender-3d-artist/scripts/run_asset.py -- assets/maps/city/src/taksi.py --out assets/maps/city/src/out/taksi --bake 1024 --lod --publish assets/maps/city/raw/taksi.glb

## furniture / bangku-kota (wajib)

- Brief: City bench: black cast-iron frame, teak seat and back slats.

- META: name='bangku-kota', size=[1.8, 0.53, 0.85], tris_budget=610, instans=9

- Skrip: assets/maps/city/src/bangku-kota.py

- Build: blender -b --factory-startup --python-exit-code 1 -P .claude/skills/blender-3d-artist/scripts/run_asset.py -- assets/maps/city/src/bangku-kota.py --out assets/maps/city/src/out/bangku-kota --bake 1024 --lod --publish assets/maps/city/raw/bangku-kota.glb

## furniture / meja-kafe (wajib)

- Brief: Sidewalk cafe set: round teak table, four chairs, cream parasol, coffee cups.

- META: name='meja-kafe', size=[2.2, 2.2, 2.46], tris_budget=900, instans=4

- Skrip: assets/maps/city/src/meja-kafe.py

- Build: blender -b --factory-startup --python-exit-code 1 -P .claude/skills/blender-3d-artist/scripts/run_asset.py -- assets/maps/city/src/meja-kafe.py --out assets/maps/city/src/out/meja-kafe --bake 1024 --lod --publish assets/maps/city/raw/meja-kafe.glb

## hero / balai-kota (wajib)

- Brief: Colonial (indische) white city hall 15x7 m, two storeys on an andesite plinth with front stair; tall windows with dark-green louvred shutters, 4-column double-height portico with balcony and triangular pediment 'BALAI KOTA AGORA' and gold city emblem, terracotta hipped roof, central clock tower with four clock faces, pyramid roof and red-white flag.

- META: name='balai-kota', size=[16.0, 12.006, 17.45], tris_budget=10830, instans=1

- Skrip: assets/maps/city/src/balai-kota.py

- Build: blender -b --factory-startup --python-exit-code 1 -P .claude/skills/blender-3d-artist/scripts/run_asset.py -- assets/maps/city/src/balai-kota.py --out assets/maps/city/src/out/balai-kota --bake 1024 --lod --publish assets/maps/city/raw/balai-kota.glb

## hero / menara-kantor (wajib)

- Brief: Office tower 'MENARA AGORA' 36 m: granite podium with glazed two-storey lobby, revolving doors and steel-glass canopy; 6-storey curtain-wall shaft (textured glass with spandrels) with vertical aluminium fins and floor bands; set-back plant room crown with illuminated name signs and antenna.

- META: name='menara-kantor', size=[14.4, 17.0, 37.1], tris_budget=4940, instans=1

- Skrip: assets/maps/city/src/menara-kantor.py

- Build: blender -b --factory-startup --python-exit-code 1 -P .claude/skills/blender-3d-artist/scripts/run_asset.py -- assets/maps/city/src/menara-kantor.py --out assets/maps/city/src/out/menara-kantor --bake 1024 --lod --publish assets/maps/city/raw/menara-kantor.glb

## hero / pendopo (wajib)

- Brief: Javanese joglo pendopo: andesite stepped plinth with terrazzo floor, 4 teak soko guru and 12 outer posts on stone umpak, two-tier joglo roof in wooden shingles with gold finial, name plaque.

- META: name='pendopo', size=[8.5, 8.75, 7.9], tris_budget=3560, instans=1

- Skrip: assets/maps/city/src/pendopo.py

- Build: blender -b --factory-startup --python-exit-code 1 -P .claude/skills/blender-3d-artist/scripts/run_asset.py -- assets/maps/city/src/pendopo.py --out assets/maps/city/src/out/pendopo --bake 1024 --lod --publish assets/maps/city/raw/pendopo.glb

## hero / tugu-kota (wajib)

- Brief: City monument: three-tier andesite/granite base with gold plaque 'TUGU KOTA AGORA 17.08.1945', tapered white obelisk with gold bands, gold sphere and flame finial, four chain posts.

- META: name='tugu-kota', size=[2.2, 2.2, 13.039], tris_budget=2050, instans=1

- Skrip: assets/maps/city/src/tugu-kota.py

- Build: blender -b --factory-startup --python-exit-code 1 -P .claude/skills/blender-3d-artist/scripts/run_asset.py -- assets/maps/city/src/tugu-kota.py --out assets/maps/city/src/out/tugu-kota --bake 1024 --lod --publish assets/maps/city/raw/tugu-kota.glb

## sign / rambu-jalan (wajib)

- Brief: Street-name post with two crossed green blades 'JL. MERDEKA' / 'JL. SUDIRMAN' and a blue pedestrian crossing sign.

- META: name='rambu-jalan', size=[1.52, 1.34, 3.48], tris_budget=2450, instans=3

- Skrip: assets/maps/city/src/rambu-jalan.py

- Build: blender -b --factory-startup --python-exit-code 1 -P .claude/skills/blender-3d-artist/scripts/run_asset.py -- assets/maps/city/src/rambu-jalan.py --out assets/maps/city/src/out/rambu-jalan --bake 1024 --lod --publish assets/maps/city/raw/rambu-jalan.glb

## structure / apartemen (wajib)

- Brief: 6-storey apartment block 14x11 m: ground-floor 24-hour minimarket and lobby with signs, textured window facade with alternating glass-railed balconies, laundry and potted plants, AC units, roof stair tower, two water tanks and a satellite dish.

- META: name='apartemen', size=[14.33, 11.97, 21.8], tris_budget=3910, instans=1

- Skrip: assets/maps/city/src/apartemen.py

- Build: blender -b --factory-startup --python-exit-code 1 -P .claude/skills/blender-3d-artist/scripts/run_asset.py -- assets/maps/city/src/apartemen.py --out assets/maps/city/src/out/apartemen --bake 1024 --lod --publish assets/maps/city/raw/apartemen.glb

## structure / gedung-bank (wajib)

- Brief: Modern 2-storey bank 'BANK AGORA': polished granite base and frame, glazed banking hall, a horizontal ribbon window with aluminium fins, blue parapet sign with logo, steel entrance canopy, granite steps and a glass ATM booth 'ATM 24 JAM'.

- META: name='gedung-bank', size=[14.12, 9.32, 10.4], tris_budget=3550, instans=1

- Skrip: assets/maps/city/src/gedung-bank.py

- Build: blender -b --factory-startup --python-exit-code 1 -P .claude/skills/blender-3d-artist/scripts/run_asset.py -- assets/maps/city/src/gedung-bank.py --out assets/maps/city/src/out/gedung-bank --bake 1024 --lod --publish assets/maps/city/raw/gedung-bank.glb

## structure / halte-bus (wajib)

- Brief: Bus shelter 'HALTE TRANSAGORA': blue steel frame, curved aluminium roof, glass back with route map and poster, perforated steel bench, bus stop pole, bin.

- META: name='halte-bus', size=[4.5, 2.008, 2.92], tris_budget=1770, instans=1

- Skrip: assets/maps/city/src/halte-bus.py

- Build: blender -b --factory-startup --python-exit-code 1 -P .claude/skills/blender-3d-artist/scripts/run_asset.py -- assets/maps/city/src/halte-bus.py --out assets/maps/city/src/out/halte-bus --bake 1024 --lod --publish assets/maps/city/raw/halte-bus.glb

## structure / kantor-pos (wajib)

- Brief: Colonial post office 13x7 m: white walls with orange post-band, tall windows with coloured transom glass, projecting front gable 'KANTOR POS' and '1928', terracotta gable roof, andesite terrace and steps, orange mailbox.

- META: name='kantor-pos', size=[14.3, 10.05, 8.5], tris_budget=4020, instans=1

- Skrip: assets/maps/city/src/kantor-pos.py

- Build: blender -b --factory-startup --python-exit-code 1 -P .claude/skills/blender-3d-artist/scripts/run_asset.py -- assets/maps/city/src/kantor-pos.py --out assets/maps/city/src/out/kantor-pos --bake 1024 --lod --publish assets/maps/city/raw/kantor-pos.glb

## structure / ruko-a (wajib)

- Brief: 3-storey cream shophouse 'TOKO EMAS SINAR' (gold shop), red awning.

- META: name='ruko-a', size=[5.1, 8.841, 12.9], tris_budget=3760, instans=1

- Skrip: assets/maps/city/src/ruko-a.py

- Build: blender -b --factory-startup --python-exit-code 1 -P .claude/skills/blender-3d-artist/scripts/run_asset.py -- assets/maps/city/src/ruko-a.py --out assets/maps/city/src/out/ruko-a --bake 1024 --lod --publish assets/maps/city/raw/ruko-a.glb

## structure / ruko-b (wajib)

- Brief: 2-storey salmon shophouse 'APOTEK SEHAT' (pharmacy), green awning.

- META: name='ruko-b', size=[5.1, 8.841, 9.4], tris_budget=2890, instans=1

- Skrip: assets/maps/city/src/ruko-b.py

- Build: blender -b --factory-startup --python-exit-code 1 -P .claude/skills/blender-3d-artist/scripts/run_asset.py -- assets/maps/city/src/ruko-b.py --out assets/maps/city/src/out/ruko-b --bake 1024 --lod --publish assets/maps/city/raw/ruko-b.glb

## structure / ruko-c (wajib)

- Brief: 4-storey teal shophouse 'KEDAI KOPI AGORA' (coffee shop), cream awning, balcony.

- META: name='ruko-c', size=[5.1, 8.841, 16.4], tris_budget=4470, instans=1

- Skrip: assets/maps/city/src/ruko-c.py

- Build: blender -b --factory-startup --python-exit-code 1 -P .claude/skills/blender-3d-artist/scripts/run_asset.py -- assets/maps/city/src/ruko-c.py --out assets/maps/city/src/out/ruko-c --bake 1024 --lod --publish assets/maps/city/raw/ruko-c.glb

## structure / ruko-d (wajib)

- Brief: 3-storey sky-blue shophouse 'TOKO BUKU PELITA' (bookshop), half-open rolling door.

- META: name='ruko-d', size=[5.1, 8.841, 12.9], tris_budget=3780, instans=1

- Skrip: assets/maps/city/src/ruko-d.py

- Build: blender -b --factory-startup --python-exit-code 1 -P .claude/skills/blender-3d-artist/scripts/run_asset.py -- assets/maps/city/src/ruko-d.py --out assets/maps/city/src/out/ruko-d --bake 1024 --lod --publish assets/maps/city/raw/ruko-d.glb

## structure / ruko-e (wajib)

- Brief: 3-storey white shophouse 'RUMAH MAKAN PADANG', red awning.

- META: name='ruko-e', size=[5.1, 8.841, 12.9], tris_budget=3850, instans=1

- Skrip: assets/maps/city/src/ruko-e.py

- Build: blender -b --factory-startup --python-exit-code 1 -P .claude/skills/blender-3d-artist/scripts/run_asset.py -- assets/maps/city/src/ruko-e.py --out assets/maps/city/src/out/ruko-e --bake 1024 --lod --publish assets/maps/city/raw/ruko-e.glb

## structure / ruko-f (wajib)

- Brief: 2-storey cream shophouse 'TOKO ELEKTRONIK JAYA', rolling door.

- META: name='ruko-f', size=[5.1, 8.841, 9.4], tris_budget=3260, instans=1

- Skrip: assets/maps/city/src/ruko-f.py

- Build: blender -b --factory-startup --python-exit-code 1 -P .claude/skills/blender-3d-artist/scripts/run_asset.py -- assets/maps/city/src/ruko-f.py --out assets/maps/city/src/out/ruko-f --bake 1024 --lod --publish assets/maps/city/raw/ruko-f.glb

## detail / pot-bunga (opsional)

- Brief: Concrete planter 1.6x0.6 m with shrubs and pink, red and yellow flowers.

- META: name='pot-bunga', size=[1.6, 0.6, 1.004], tris_budget=340, instans=4

- Skrip: assets/maps/city/src/pot-bunga.py

- Build: blender -b --factory-startup --python-exit-code 1 -P .claude/skills/blender-3d-artist/scripts/run_asset.py -- assets/maps/city/src/pot-bunga.py --out assets/maps/city/src/out/pot-bunga --bake 1024 --lod --publish assets/maps/city/raw/pot-bunga.glb

## detail / tempat-sampah (opsional)

- Brief: Two-colour sorted litter bins (ORGANIK / ANORGANIK) on a steel frame.

- META: name='tempat-sampah', size=[0.98, 0.466, 0.98], tris_budget=760, instans=4

- Skrip: assets/maps/city/src/tempat-sampah.py

- Build: blender -b --factory-startup --python-exit-code 1 -P .claude/skills/blender-3d-artist/scripts/run_asset.py -- assets/maps/city/src/tempat-sampah.py --out assets/maps/city/src/out/tempat-sampah --bake 1024 --lod --publish assets/maps/city/raw/tempat-sampah.glb

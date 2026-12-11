# sekolah : brief modeling Blender

Jalur utama: bangun tiap aset sendiri dengan skill blender-3d-artist (bkit). Satu skrip per jenis di src/<id>.py dari templates/asset_template.py; META.size = [X lebar, Y kedalaman, Z tinggi] Blender (= size manifest [x, z, y]); depan -Y Blender (glTF +Z); dasar-tengah di origin. meshy.md hanya fallback bila pengguna memintanya.

Gaya bersama: Realistic Indonesian public junior high school (SMP Negeri) at true real-world scale, built procedurally in Blender (bkit + bkit.arch), no Meshy. Palette: cream plaster #EFE6CF walls, school-green dado #3F6B58 and trim #2F5D4A, terracotta clay roof tiles #B5562F, exposed red brick #A44B32 on gate and fence, light ceramic 40 cm tiles #E4E1DA, teak furniture #A8743F, grey concrete #A9A59C. Matte plaster (rough 0.85), glossy tile (0.3), oiled teak (0.5); tileable 512 px textures with height-derived normal maps, small 1-segment bevels on every hard edge. Cutaway dollhouse buildings: classrooms and teacher room have no roof over the room so the furnished interior reads from the isometric camera; only the front verandah keeps its tiled lean-to roof..

## detail / lampu-taman (wajib)

- Brief: Cast-iron style garden lamp post 3.7 m, dark green, square lantern with warm emissive glass.

- META: name='lampu-taman', size=[0.32, 0.32, 3.74], tris_budget=320, instans=8

- Skrip: assets/maps/sekolah/src/lampu-taman.py

- Build: blender -b --factory-startup --python-exit-code 1 -P .claude/skills/blender-3d-artist/scripts/run_asset.py -- assets/maps/sekolah/src/lampu-taman.py --out assets/maps/sekolah/src/out/lampu-taman --bake 1024 --lod --publish assets/maps/sekolah/raw/lampu-taman.glb

## detail / pohon-ketapang (wajib)

- Brief: Stylised ketapang (Terminalia catappa) shade tree: straight trunk, four flat horizontal leaf tiers (pagoda silhouette typical of Indonesian schoolyards), octagonal teak ring bench around the trunk.

- META: name='pohon-ketapang', size=[5.775, 5.583, 5.2], tris_budget=3370, instans=6

- Skrip: assets/maps/sekolah/src/pohon-ketapang.py

- Build: blender -b --factory-startup --python-exit-code 1 -P .claude/skills/blender-3d-artist/scripts/run_asset.py -- assets/maps/sekolah/src/pohon-ketapang.py --out assets/maps/sekolah/src/out/pohon-ketapang --bake 1024 --lod --publish assets/maps/sekolah/raw/pohon-ketapang.glb

## detail / wastafel (wajib)

- Brief: Tiled hand-wash trough with three taps, soap, tiled splash-back and blue sign 'CUCI TANGAN PAKAI SABUN' on two green posts.

- META: name='wastafel', size=[2.04, 0.64, 2.0], tris_budget=1630, instans=1

- Skrip: assets/maps/sekolah/src/wastafel.py

- Build: blender -b --factory-startup --python-exit-code 1 -P .claude/skills/blender-3d-artist/scripts/run_asset.py -- assets/maps/sekolah/src/wastafel.py --out assets/maps/sekolah/src/out/wastafel --bake 1024 --lod --publish assets/maps/sekolah/raw/wastafel.glb

## furniture / bangku-taman (wajib)

- Brief: Park bench 1.8 m: concrete end supports, three teak seat slats and two back slats.

- META: name='bangku-taman', size=[1.8, 0.5, 0.82], tris_budget=420, instans=7

- Skrip: assets/maps/sekolah/src/bangku-taman.py

- Build: blender -b --factory-startup --python-exit-code 1 -P .claude/skills/blender-3d-artist/scripts/run_asset.py -- assets/maps/sekolah/src/bangku-taman.py --out assets/maps/sekolah/src/out/bangku-taman --bake 1024 --lod --publish assets/maps/sekolah/raw/bangku-taman.glb

## furniture / meja-kantin (wajib)

- Brief: Long teak canteen table 2.2x0.8 m on dark-green steel legs with two attached benches, plates, glasses and a sauce bottle.

- META: name='meja-kantin', size=[2.2, 1.52, 0.91], tris_budget=770, instans=5

- Skrip: assets/maps/sekolah/src/meja-kantin.py

- Build: blender -b --factory-startup --python-exit-code 1 -P .claude/skills/blender-3d-artist/scripts/run_asset.py -- assets/maps/sekolah/src/meja-kantin.py --out assets/maps/sekolah/src/out/meja-kantin --bake 1024 --lod --publish assets/maps/sekolah/raw/meja-kantin.glb

## hero / gerbang (wajib)

- Brief: Main school gate: two exposed-brick pillars with concrete caps and lantern lamps, green beam sign 'SMP NEGERI 1 AGORA' in gold (back face 'SELAMAT BELAJAR'), star-book emblem, low brick wing walls with NPSN and address plaques, two green iron gate leaves swung open inward.

- META: name='gerbang', size=[9.06, 3.0, 5.31], tris_budget=5330, instans=1

- Skrip: assets/maps/sekolah/src/gerbang.py

- Build: blender -b --factory-startup --python-exit-code 1 -P .claude/skills/blender-3d-artist/scripts/run_asset.py -- assets/maps/sekolah/src/gerbang.py --out assets/maps/sekolah/src/out/gerbang --bake 1024 --lod --publish assets/maps/sekolah/raw/gerbang.glb

## hero / kantin (wajib)

- Brief: School canteen 12x4 m: three stalls under a terracotta gable roof (ridge along X), tiled counters with teak tops and coloured kick strips, glass display case and cracker jars, menu boards, cooking pots, drink cooler, pendant lamps, stall name boards and a white 'KANTIN SEHAT' roof sign.

- META: name='kantin', size=[13.0, 5.35, 4.335], tris_budget=7840, instans=1

- Skrip: assets/maps/sekolah/src/kantin.py

- Build: blender -b --factory-startup --python-exit-code 1 -P .claude/skills/blender-3d-artist/scripts/run_asset.py -- assets/maps/sekolah/src/kantin.py --out assets/maps/sekolah/src/out/kantin --bake 1024 --lod --publish assets/maps/sekolah/raw/kantin.glb

## hero / ruang-guru (wajib)

- Brief: Cutaway teachers' room 12x5 m with 1.8 m verandah, double teak door, four windows, green signboard 'RUANG GURU' on the fascia, two clusters of four teacher desks with monitors and navy chairs, three aluminium filing cabinets, glass trophy cabinet with gold cups, round meeting table, vision-mission board, Garuda and photos, water dispenser, notice cork board on the verandah.

- META: name='ruang-guru', size=[12.4, 7.8, 4.28], tris_budget=16710, instans=1

- Skrip: assets/maps/sekolah/src/ruang-guru.py

- Build: blender -b --factory-startup --python-exit-code 1 -P .claude/skills/blender-3d-artist/scripts/run_asset.py -- assets/maps/sekolah/src/ruang-guru.py --out assets/maps/sekolah/src/out/ruang-guru --bake 1024 --lod --publish assets/maps/sekolah/raw/ruang-guru.glb

## hero / tiang-bendera (wajib)

- Brief: Flagpole landmark: three-tier concrete/tile plinth, 9 m white pole with gold finial, waving red-and-white Indonesian flag (Sang Merah Putih), halyard rope, four short posts, navy plaque.

- META: name='tiang-bendera', size=[3.374, 3.0, 8.96], tris_budget=2480, instans=1

- Skrip: assets/maps/sekolah/src/tiang-bendera.py

- Build: blender -b --factory-startup --python-exit-code 1 -P .claude/skills/blender-3d-artist/scripts/run_asset.py -- assets/maps/sekolah/src/tiang-bendera.py --out assets/maps/sekolah/src/out/tiang-bendera --bake 1024 --lod --publish assets/maps/sekolah/raw/tiang-bendera.glb

## sign / mading (wajib)

- Brief: School wall-magazine board (MADING SEKOLAH): green posts, glazed cork board with coloured papers, small terracotta roof, title signboard.

- META: name='mading', size=[2.7, 0.767, 2.379], tris_budget=1160, instans=1

- Skrip: assets/maps/sekolah/src/mading.py

- Build: blender -b --factory-startup --python-exit-code 1 -P .claude/skills/blender-3d-artist/scripts/run_asset.py -- assets/maps/sekolah/src/mading.py --out assets/maps/sekolah/src/out/mading --bake 1024 --lod --publish assets/maps/sekolah/raw/mading.glb

## structure / pagar (wajib)

- Brief: 6 m front fence module: brick plinth and three brick piers with concrete caps, dark-green iron railings with spear tips, two small planters behind.

- META: name='pagar', size=[6.08, 0.938, 2.0], tris_budget=2520, instans=8

- Skrip: assets/maps/sekolah/src/pagar.py

- Build: blender -b --factory-startup --python-exit-code 1 -P .claude/skills/blender-3d-artist/scripts/run_asset.py -- assets/maps/sekolah/src/pagar.py --out assets/maps/sekolah/src/out/pagar --bake 1024 --lod --publish assets/maps/sekolah/raw/pagar.glb

## structure / pos-satpam (wajib)

- Brief: Security post 2.4x2 m: cream walls with green dado, service window with teak sill, side door, flat concrete roof with parapet and navy 'POS SATPAM' sign, CCTV camera, guard desk and chair.

- META: name='pos-satpam', size=[3.1, 2.74, 3.4], tris_budget=3970, instans=1

- Skrip: assets/maps/sekolah/src/pos-satpam.py

- Build: blender -b --factory-startup --python-exit-code 1 -P .claude/skills/blender-3d-artist/scripts/run_asset.py -- assets/maps/sekolah/src/pos-satpam.py --out assets/maps/sekolah/src/out/pos-satpam --bake 1024 --lod --publish assets/maps/sekolah/raw/pos-satpam.glb

## structure / ruang-kelas (wajib)

- Brief: Cutaway Indonesian classroom block 10x7 m on a 0.45 m tiled plinth: cream plaster walls 3.2 m with 0.9 m green dado and green ring-beam cap, front wall with one open teak door + glass transom, three green-framed glass windows with muntins and concrete roster vents, back wall three windows, east wall two windows, 2 m front verandah (selasar) with four white columns on green bases under a terracotta lean-to roof with green fascia, two 3-step concrete stairs. Interior: whiteboard with maths writing, Garuda + presidential photos, teacher desk and chair, 15 teak double desks with 30 chairs facing the board, cork boards, slogan board, cabinet, wall clock, TL lamps, flag.

- META: name='ruang-kelas', size=[10.4, 10.0, 4.28], tris_budget=18690, instans=4

- Skrip: assets/maps/sekolah/src/ruang-kelas.py

- Build: blender -b --factory-startup --python-exit-code 1 -P .claude/skills/blender-3d-artist/scripts/run_asset.py -- assets/maps/sekolah/src/ruang-kelas.py --out assets/maps/sekolah/src/out/ruang-kelas --bake 1024 --lod --publish assets/maps/sekolah/raw/ruang-kelas.glb

## detail / bedeng-tanaman (opsional)

- Brief: Raised brick garden bed 3x1.2 m ('APOTEK HIDUP' medicinal plants), soil, three rows of herbs, green sign on a wooden stake.

- META: name='bedeng-tanaman', size=[3.0, 1.259, 0.95], tris_budget=990, instans=3

- Skrip: assets/maps/sekolah/src/bedeng-tanaman.py

- Build: blender -b --factory-startup --python-exit-code 1 -P .claude/skills/blender-3d-artist/scripts/run_asset.py -- assets/maps/sekolah/src/bedeng-tanaman.py --out assets/maps/sekolah/src/out/bedeng-tanaman --bake 1024 --lod --publish assets/maps/sekolah/raw/bedeng-tanaman.glb

## detail / pot-tanaman (opsional)

- Brief: Tapered concrete planter with soil and a round leafy shrub.

- META: name='pot-tanaman', size=[0.86, 0.916, 1.149], tris_budget=700, instans=6

- Skrip: assets/maps/sekolah/src/pot-tanaman.py

- Build: blender -b --factory-startup --python-exit-code 1 -P .claude/skills/blender-3d-artist/scripts/run_asset.py -- assets/maps/sekolah/src/pot-tanaman.py --out assets/maps/sekolah/src/out/pot-tanaman --bake 1024 --lod --publish assets/maps/sekolah/raw/pot-tanaman.glb

## detail / ring-basket (opsional)

- Brief: Basketball hoop: navy pole on concrete pad, white backboard with red target square, orange rim, net.

- META: name='ring-basket', size=[1.8, 1.602, 3.65], tris_budget=860, instans=1

- Skrip: assets/maps/sekolah/src/ring-basket.py

- Build: blender -b --factory-startup --python-exit-code 1 -P .claude/skills/blender-3d-artist/scripts/run_asset.py -- assets/maps/sekolah/src/ring-basket.py --out assets/maps/sekolah/src/out/ring-basket --bake 1024 --lod --publish assets/maps/sekolah/raw/ring-basket.glb

## detail / tempat-sampah (opsional)

- Brief: Three-colour sorted waste bins (green ORGANIK, yellow ANORGANIK, red B3) on a steel frame with label plates.

- META: name='tempat-sampah', size=[1.3, 0.437, 1.02], tris_budget=890, instans=3

- Skrip: assets/maps/sekolah/src/tempat-sampah.py

- Build: blender -b --factory-startup --python-exit-code 1 -P .claude/skills/blender-3d-artist/scripts/run_asset.py -- assets/maps/sekolah/src/tempat-sampah.py --out assets/maps/sekolah/src/out/tempat-sampah --bake 1024 --lod --publish assets/maps/sekolah/raw/tempat-sampah.glb

## furniture / parkir-sepeda (opsional)

- Brief: Bicycle shelter 5x2.4 m: concrete pad, green steel posts, sloped translucent-aluminium roof with green rafters, parking rail, four student bicycles (red, blue, green, navy), navy sign 'PARKIR SEPEDA'.

- META: name='parkir-sepeda', size=[5.4, 2.791, 2.524], tris_budget=3780, instans=1

- Skrip: assets/maps/sekolah/src/parkir-sepeda.py

- Build: blender -b --factory-startup --python-exit-code 1 -P .claude/skills/blender-3d-artist/scripts/run_asset.py -- assets/maps/sekolah/src/parkir-sepeda.py --out assets/maps/sekolah/src/out/parkir-sepeda --bake 1024 --lod --publish assets/maps/sekolah/raw/parkir-sepeda.glb

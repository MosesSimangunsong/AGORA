import collections
import itertools
import math
import unittest
from unittest import mock

from fastapi.testclient import TestClient

from app import live
from app.llm import Mock
from app.main import app
from app.population import validate_profile
from app.llm import example_with_scene
from app.scene import PROCEDURAL, PROCEDURAL_EXAMPLE, place_of
from app.world import (INDOOR_KINDS, KINDS, LANDMARKS, ZONE_IDS, _dist_to_segment, build_world,
                       layout_options, validate_layout)

AGENT_CLEARANCE = 0.6  # radius agen (0,55) + margin navigasi frontend
CELL = 0.5


def layout(environment="outdoor", landmark="none", **kinds) -> dict:
    default = "plaza" if environment == "outdoor" else "open"
    data = {"name": "Uji", "environment": environment, "ground": "grass" if environment == "outdoor" else "tile",
            "landmark": landmark, "zones": {z: {"label": z.title(), "kind": default} for z in ZONE_IDS}}
    for zone, kind in kinds.items():
        data["zones"][zone]["kind"] = kind
    return validate_layout(data)[0]


def obstacle_distance(x, z, obstacle) -> float:
    if obstacle["type"] == "circle":
        return math.hypot(x - obstacle["x"], z - obstacle["z"]) - obstacle["r"]
    pts = obstacle["pts"]
    inside = False
    for i, j in zip(range(len(pts)), [len(pts) - 1, *range(len(pts) - 1)]):
        (xi, zi), (xj, zj) = pts[i], pts[j]
        if (zi > z) != (zj > z) and x < (xj - xi) * (z - zi) / (zj - zi) + xi:
            inside = not inside
    if inside:
        return 0.0
    return min(_dist_to_segment(x, z, pts[k], pts[(k + 1) % len(pts)]) for k in range(len(pts)))


def reachable_zones(world) -> dict[str, bool]:
    """BFS di grid seperti navigasi frontend: sel bebas bila pusatnya cukup jauh dari semua rintangan."""
    half_w, half_d = world["walk"]["halfWidth"], world["walk"]["halfDepth"]
    nx, nz = int(2 * half_w / CELL), int(2 * half_d / CELL)

    def center(i, k):
        return -half_w + (i + 0.5) * CELL, -half_d + (k + 0.5) * CELL

    blocked = set()
    for o in world["obstacles"]:  # hanya sel di sekitar kotak pembatas rintangan yang perlu dihitung
        if o["type"] == "circle":
            x0, x1, z0, z1 = o["x"] - o["r"], o["x"] + o["r"], o["z"] - o["r"], o["z"] + o["r"]
        else:
            xs, zs = [p[0] for p in o["pts"]], [p[1] for p in o["pts"]]
            x0, x1, z0, z1 = min(xs), max(xs), min(zs), max(zs)
        pad = AGENT_CLEARANCE + CELL
        for i in range(max(0, int((x0 - pad + half_w) / CELL)), min(nx, int((x1 + pad + half_w) / CELL) + 1)):
            for k in range(max(0, int((z0 - pad + half_d) / CELL)), min(nz, int((z1 + pad + half_d) / CELL) + 1)):
                if (i, k) not in blocked and obstacle_distance(*center(i, k), o) < AGENT_CLEARANCE:
                    blocked.add((i, k))
    free = {(i, k) for i in range(nx) for k in range(nz)} - blocked
    cell = lambda p: (int((p[0] + half_w) / CELL), int((p[1] + half_d) / CELL))
    # Pusat zona tengah bisa berisi landmark; agen berkumpul di cincin sekitarnya.
    center = world["zones"]["center"]
    start = cell((center["center"][0], center["center"][1] + center["radius"] * 0.75))
    if start not in free:  # denah bebas: titik kumpul sendiri sudah dijamin kosong
        start = cell(center["center"])
    if start not in free:
        return {z: False for z in ZONE_IDS}
    seen, queue = {start}, collections.deque([start])
    while queue:
        i, k = queue.popleft()
        for n in ((i + 1, k), (i - 1, k), (i, k + 1), (i, k - 1)):
            if n in free and n not in seen:
                seen.add(n)
                queue.append(n)
    return {z: z == "center" or cell(world["zones"][z]["center"]) in seen for z in ZONE_IDS}


class LayoutValidationTests(unittest.TestCase):
    def test_example_layout_is_valid(self):
        result, corrections = validate_layout(PROCEDURAL_EXAMPLE)
        self.assertEqual(result["zones"]["north"]["kind"], "plantation")
        self.assertEqual(corrections, [])

    def test_unknown_kind_and_missing_zone_are_rejected(self):
        bad = {**PROCEDURAL_EXAMPLE, "zones": {**PROCEDURAL_EXAMPLE["zones"], "west": {"label": "Bandara", "kind": "airport"}}}
        with self.assertRaises(ValueError):
            validate_layout(bad)
        missing = {**PROCEDURAL_EXAMPLE, "zones": {k: v for k, v in PROCEDURAL_EXAMPLE["zones"].items() if k != "east"}}
        with self.assertRaises(ValueError):
            validate_layout(missing)

    def test_unknown_ground_falls_back_and_labels_are_trimmed(self):
        raw = {**PROCEDURAL_EXAMPLE, "ground": "lava",
               "zones": {**PROCEDURAL_EXAMPLE["zones"], "center": {"label": "x" * 200, "kind": "plaza"}}}
        result, corrections = validate_layout(raw)
        self.assertEqual(result["ground"], "grass")
        self.assertEqual(len(result["zones"]["center"]["label"]), 40)
        self.assertTrue(corrections)

    def test_indoor_landmark_and_palette_are_validated(self):
        raw = {"name": "Aula", "environment": "indoor", "ground": "grass", "landmark": "ufo",
               "palette": {"ground": "#AABBCC", "wall": "putih", "accent": "#123456"},
               "zones": {z: {"label": z, "kind": "seating"} for z in ZONE_IDS}}
        result, corrections = validate_layout(raw)
        self.assertEqual(result["ground"], "tile")  # rumput bukan lantai ruangan
        self.assertEqual(result["landmark"], "none")
        self.assertEqual(result["palette"], {"ground": "#aabbcc", "accent": "#123456"})
        self.assertEqual(len(corrections), 3)
        with self.assertRaises(ValueError):  # jenis luar ruangan tidak berlaku di dalam ruangan
            validate_layout({**raw, "zones": {z: {"label": z, "kind": "forest"} for z in ZONE_IDS}})

    def test_procedural_profile_keeps_its_layout(self):
        profile, _ = validate_profile(example_with_scene("kebun-sawit"))
        self.assertEqual(profile["setting"], PROCEDURAL)
        self.assertEqual(profile["layout"]["name"], "Perkebunan sawit Desa Sukamaju")
        self.assertEqual(place_of(profile, "north"), {"place": "Perkebunan sawit Desa Sukamaju", "zone_label": "Kebun sawit tua"})


class WorldBuildTests(unittest.TestCase):
    def test_same_layout_and_seed_build_the_same_world(self):
        data = validate_layout(PROCEDURAL_EXAMPLE)[0]
        self.assertEqual(build_world(data, 7), build_world(data, 7))
        self.assertNotEqual(build_world(data, 7)["props"], build_world(data, 8)["props"])

    def test_every_zone_is_reachable_for_every_kind(self):
        # Setiap jenis pernah muncul di setiap arah; zona tengah ikut bergilir.
        kinds = list(KINDS)
        for shift, seed in itertools.product(range(len(kinds)), (1, 2)):
            assigned = {zone: kinds[(i + shift) % len(kinds)] for i, zone in enumerate(ZONE_IDS)}
            world = build_world(layout(**assigned), seed)
            with self.subTest(kinds=assigned, seed=seed):
                self.assertTrue(all(reachable_zones(world).values()), reachable_zones(world))

    def test_indoor_rooms_with_landmarks_keep_every_zone_reachable(self):
        kinds, landmarks = list(INDOOR_KINDS), [k for k in LANDMARKS if k != "none"]
        for shift in range(len(kinds)):
            assigned = {zone: kinds[(i + shift) % len(kinds)] for i, zone in enumerate(ZONE_IDS)}
            landmark = landmarks[shift % len(landmarks)]
            world = build_world(layout("indoor", landmark, **assigned), shift)
            with self.subTest(kinds=assigned, landmark=landmark):
                self.assertEqual(world["environment"], "indoor")
                self.assertTrue(all(reachable_zones(world).values()), reachable_zones(world))
                furniture = collections.Counter(p["kind"] for p in world["props"])
                self.assertEqual(furniture["landmark"], 1)
                self.assertFalse(furniture["tree"] or furniture["palm"] or world["decor"])

    def test_every_landmark_leaves_the_plaza_reachable(self):
        for landmark in LANDMARKS:
            world = build_world(layout("outdoor", landmark, north="houses", east="market"), 1)
            with self.subTest(landmark=landmark):
                self.assertTrue(all(reachable_zones(world).values()))

    def test_every_zone_gets_its_main_feature(self):
        main = {"building": "building", "factory": "factory", "office": "office", "houses": "house",
                "market": "stall", "plantation": "palm", "park": "bench"}
        kinds = list(KINDS)
        for shift in range(len(kinds)):
            assigned = {zone: kinds[(i + shift) % len(kinds)] for i, zone in enumerate(ZONE_IDS) if zone != "center"}
            world = build_world(layout(**assigned), shift)
            props = collections.Counter(p["kind"] for p in world["props"])
            areas = {a["kind"] for a in world["areas"]}
            for zone, kind in assigned.items():
                with self.subTest(zone=zone, kind=kind):
                    if kind in main:
                        self.assertGreater(props[main[kind]], 0)
                    elif kind in ("water", "parking", "field"):
                        self.assertIn(kind, areas)

    def test_decor_never_blocks_zones_or_paths(self):
        world = build_world(validate_layout(PROCEDURAL_EXAMPLE)[0], 4)
        self.assertGreater(len(world["decor"]), 100)
        for item in world["decor"]:
            for zone in world["zones"].values():
                self.assertGreater(math.hypot(item["x"] - zone["center"][0], item["z"] - zone["center"][1]), zone["radius"])

    def test_props_stay_on_the_island_and_out_of_zones(self):
        world = build_world(validate_layout(PROCEDURAL_EXAMPLE)[0], 3)
        for prop in world["props"]:
            if prop["kind"] == "landmark":  # satu-satunya benda yang sengaja berdiri di pusat zona tengah
                continue
            self.assertLessEqual(abs(prop["x"]), world["walk"]["halfWidth"])
            self.assertLessEqual(abs(prop["z"]), world["walk"]["halfDepth"])
            for zone in world["zones"].values():
                gap = math.hypot(prop["x"] - zone["center"][0], prop["z"] - zone["center"][1]) - zone["radius"]
                self.assertGreater(gap, 0.5, prop)

    def test_zone_kinds_produce_their_features(self):
        world = build_world(layout(north="plantation", south="houses", east="factory", west="water", center="market"), 5)
        kinds = collections.Counter(p["kind"] for p in world["props"])
        self.assertGreater(kinds["palm"], 20)
        self.assertGreaterEqual(kinds["house"], 2)
        self.assertEqual(kinds["factory"], 1)
        self.assertGreaterEqual(kinds["stall"], 2)
        self.assertIn("water", {a["kind"] for a in world["areas"]})


@mock.patch("app.config.LLM_MOCK", True)
class ScanLayoutTests(unittest.TestCase):
    """Isian tambahan dari scan foto: kepadatan, catatan bagian foto, dan benda dinding."""

    def test_amount_seen_and_wall_items_are_validated(self):
        data = layout("indoor")
        data["zones"]["north"] |= {"amount": "banyak", "seen": "x" * 300}
        data["wall_items"] = ["whiteboard", "jendela", "whiteboard", "clock"]
        result, corrections = validate_layout(data)
        self.assertEqual(result["zones"]["north"]["amount"], "some")
        self.assertEqual(len(result["zones"]["north"]["seen"]), 120)
        self.assertEqual(result["wall_items"], ["whiteboard", "clock"])
        self.assertEqual(len(corrections), 3)

    def test_objects_where_text_is_expected_fall_back_instead_of_crashing(self):
        # Gemini pernah mengirim benda dinding sebagai objek ({"type": "clock", ...}); dulu ini TypeError.
        data = layout("indoor")
        data["zones"]["north"]["amount"] = {"level": "many"}
        data |= {"landmark": {"type": "podium"}, "walls": {"style": "glass"}, "wall_items": [{"type": "clock"}, "clock"],
                 "objects": [{"type": {"name": "sofa"}, "x": 0.5, "z": 0.5}, {"type": "sofa", "x": 0.2, "z": 0.2, "facing": {"to": "up"}}]}
        result, corrections = validate_layout(data)
        self.assertEqual(result["zones"]["north"]["amount"], "some")
        self.assertEqual((result["landmark"], result["wall_items"]), ("none", ["clock"]))
        self.assertNotIn("walls", result)
        self.assertEqual(result["objects"], [{"type": "sofa", "x": 0.2, "z": 0.2, "facing": "down"}])
        self.assertEqual(len(corrections), 6)
        bad_kind = layout("indoor")
        bad_kind["zones"]["north"]["kind"] = {"kind": "desks"}
        with self.assertRaisesRegex(ValueError, "kind"):
            validate_layout(bad_kind)

    def test_density_changes_how_much_is_placed(self):
        def placed(amount, kind, unit, environment):
            data = layout(environment, north=kind)
            data["zones"]["north"]["amount"] = amount
            return sum(1 for p in build_world(data, "kepadatan")["props"] if p["kind"] == unit)
        for kind, unit, env in (("houses", "house", "outdoor"), ("market", "stall", "outdoor"),
                                ("desks", "desk", "indoor"), ("seating", "chairs", "indoor")):
            with self.subTest(kind=kind):
                few, some, many = (placed(a, kind, unit, env) for a in ("few", "some", "many"))
                self.assertLess(few, some)
                self.assertLess(some, many)

    def test_dense_zones_stay_reachable(self):
        for env, kinds in (("outdoor", KINDS), ("indoor", INDOOR_KINDS)):
            for kind in kinds:
                with self.subTest(env=env, kind=kind):
                    data = layout(env, **{z: kind for z in ZONE_IDS if z != "center"})
                    for zone in data["zones"].values():
                        zone["amount"] = "many"
                    reached = reachable_zones(build_world(data, f"padat-{kind}"))
                    self.assertTrue(all(reached.values()), reached)

    def test_wall_items_reach_the_world(self):
        data = layout("indoor")
        data["wall_items"] = ["screen", "logo"]
        self.assertEqual(build_world(validate_layout(data)[0], "dinding")["wall_items"], ["screen", "logo"])

    def test_options_match_validation(self):
        options = layout_options()
        for env in options["environments"]:
            for kind in options["kinds"][env]:
                data = layout(env)
                data["zones"]["east"]["kind"] = kind
                validate_layout(data)  # tidak melempar


class RoomTests(unittest.TestCase):
    """Ruangan (indoor) lebih kecil daripada pulau luar ruangan, ukurannya ikut isi, perabotnya berbaris lurus."""

    @staticmethod
    def room(amount="some", kind="desks"):
        data = layout("indoor", **{z: kind for z in ZONE_IDS if z != "center"})
        for zone in ZONE_IDS[1:]:
            data["zones"][zone]["amount"] = amount
        return build_world(data, f"ruang-{amount}-{kind}")

    @staticmethod
    def owned(world, name, unit="desk"):
        """Perabot `unit` yang zona luar terdekatnya adalah `name`."""
        outer = {n: z for n, z in world["zones"].items() if n != "center"}
        near = lambda p: min(outer, key=lambda n: math.hypot(p["x"] - outer[n]["center"][0], p["z"] - outer[n]["center"][1]))
        return [p for p in world["props"] if p["kind"] == unit and near(p) == name]

    def test_rooms_are_smaller_than_islands_and_grow_with_content(self):
        outdoor = build_world(layout(), "luar")["walk"]
        sizes = [self.room(a)["walk"]["halfWidth"] for a in ("few", "some", "many")]
        self.assertLess(sizes[-1], outdoor["halfWidth"])
        self.assertEqual(sizes, sorted(set(sizes)))

    def test_zones_move_with_the_room(self):
        world = self.room("few")
        north, east = world["zones"]["north"]["center"], world["zones"]["east"]["center"]
        self.assertLess(abs(north[1]), world["walk"]["halfDepth"] - world["zones"]["north"]["radius"])
        self.assertLess(abs(east[0]), world["walk"]["halfWidth"] - world["zones"]["east"]["radius"])

    def test_furniture_stands_in_straight_rows(self):
        world = self.room("some")
        (cx, cz) = world["zones"]["north"]["center"]
        desks = self.owned(world, "north")
        rows = collections.Counter(p["z"] for p in desks)
        self.assertGreaterEqual(max(rows.values()), 4, rows)  # beberapa meja berbagi satu garis deret
        for desk in desks:  # sejajar sumbu: menghadap utara atau selatan saja
            self.assertAlmostEqual(math.sin(desk["rot"]), 0.0, places=3)

    def test_furniture_faces_its_zone(self):
        world = self.room("some")
        (cx, cz) = world["zones"]["north"]["center"]
        for desk in (p for p in self.owned(world, "north") if abs(p["z"] - cz) > 1):
            front_z = math.cos(desk["rot"])  # arah depan (+z lokal) di sumbu z dunia
            self.assertGreater(front_z * (cz - desk["z"]), 0, desk)

    def test_rooms_of_every_kind_and_density_stay_reachable(self):
        for kind in INDOOR_KINDS:
            for amount in ("few", "many"):
                with self.subTest(kind=kind, amount=amount):
                    reached = reachable_zones(self.room(amount, kind))
                    self.assertTrue(all(reached.values()), reached)


class CrowdSizeTests(unittest.TestCase):
    """Ruangan untuk sedikit agen (kafe 10-20 orang) mengecil, tetapi tetap terisi dan bisa dilalui."""

    @staticmethod
    def cafe():
        return layout("indoor", landmark="bar", north="counter", west="desks", east="lounge", south="seating")

    def test_room_shrinks_with_fewer_agents(self):
        sizes = [build_world(self.cafe(), "kafe", n)["walk"]["halfWidth"] for n in (10, 20, 35, 50)]
        self.assertEqual(sizes, sorted(sizes))
        self.assertLess(sizes[0], sizes[-1] * 0.7)

    def test_outdoor_island_keeps_its_size(self):
        self.assertEqual(build_world(layout(), "luar", 10)["walk"], build_world(layout(), "luar", 50)["walk"])

    def test_small_cafe_is_furnished_and_reachable(self):
        world = build_world(self.cafe(), "kafe", 15)
        kinds = collections.Counter(p["kind"] for p in world["props"])
        for unit in ("desk", "chairs", "sofa", "counter"):
            self.assertGreaterEqual(kinds[unit], 1 if unit == "counter" else 4, kinds)
        self.assertEqual(world["props"][0]["type"], "bar")
        reached = reachable_zones(world)
        self.assertTrue(all(reached.values()), reached)

    def test_every_room_kind_is_reachable_with_few_agents(self):
        for kind in INDOOR_KINDS:
            for amount in ("few", "many"):
                with self.subTest(kind=kind, amount=amount):
                    data = layout("indoor", landmark="bar", **{z: kind for z in ZONE_IDS if z != "center"})
                    for zone in ZONE_IDS[1:]:
                        data["zones"][zone]["amount"] = amount
                    reached = reachable_zones(build_world(data, f"kecil-{kind}", 10))
                    self.assertTrue(all(reached.values()), reached)

    def test_plan_with_an_agent_count_builds_a_smaller_room(self):
        client = TestClient(app)
        small = client.get("/api/agents/plan", params={"prompt": "Bagaimana jika rapat wajib tiap pagi di ruangan?", "agents": 12})
        self.assertEqual(small.status_code, 200)
        self.assertEqual(small.json()["population"], 12)
        full = client.get("/api/agents/plan", params={"prompt": "Bagaimana jika rapat wajib tiap pagi di ruangan?"})
        walk = lambda plan: client.get(f"/api/agents/world/{plan['plan_id']}").json()["walk"]["halfWidth"]
        self.assertLess(walk(small.json()), walk(full.json()))
        self.assertEqual(client.get("/api/agents/plan", params={"prompt": "Bagaimana jika rapat wajib?", "agents": 5}).status_code, 422)
        self.assertEqual(client.post("/api/agents/plan", json={"prompt": "Bagaimana jika rapat wajib?", "agents": 60}).status_code, 422)


class FreePlanTests(unittest.TestCase):
    """Denah bebas dari foto: hanya benda yang terlihat, di letaknya; tanpa bundaran, landmark, atau tambahan."""

    OBJECTS = [{"type": "sofa_l", "x": 0.3, "z": 0.72, "facing": "up"}, {"type": "rug", "x": 0.42, "z": 0.52},
               {"type": "coffee_table", "x": 0.45, "z": 0.5}, {"type": "tv", "x": 0.62, "z": 0.3},
               {"type": "xmas_tree", "x": 0.82, "z": 0.35}, {"type": "bar_table", "x": 0.08, "z": 0.35, "facing": "right"},
               {"type": "pendant_lamps", "x": 0.06, "z": 0.12}]

    def room(self, objects=None, landmark="podium", **extra):
        data = layout("indoor", landmark=landmark) | {"objects": objects or self.OBJECTS, **extra}
        return validate_layout(data)

    def test_only_the_listed_objects_are_built(self):
        world = build_world(self.room()[0], "foto", 15)
        self.assertEqual(sorted(p["kind"] for p in world["props"]), sorted(o["type"] for o in self.OBJECTS))
        self.assertEqual(world["landmark"], "none")  # tidak ada podium paksaan
        self.assertEqual(world["areas"], [])  # tanpa lingkaran zona atau jalur di lantai
        self.assertEqual(world["decor"], [])

    def test_objects_keep_their_place_from_the_photo(self):
        world = build_world(self.room()[0], "foto", 15)
        by = {p["kind"]: p for p in world["props"]}
        self.assertLess(by["bar_table"]["x"], by["tv"]["x"])  # kiri di foto = barat
        self.assertLess(by["tv"]["x"], by["xmas_tree"]["x"])
        self.assertGreater(by["sofa_l"]["z"], by["tv"]["z"])  # depan foto = dekat kamera = +z
        self.assertAlmostEqual(by["sofa_l"]["rot"], round(math.pi, 4))  # membelakangi kamera

    def test_rug_and_pendant_lamps_do_not_block_agents(self):
        world = build_world(self.room()[0], "foto", 15)
        solid = sum(1 for o in self.OBJECTS if o["type"] not in ("rug", "pendant_lamps"))
        self.assertEqual(len(world["obstacles"]), solid)

    def test_overlapping_objects_are_nudged_apart(self):
        stacked = [{"type": "desk", "x": 0.5, "z": 0.5}] * 3
        world = build_world(self.room(stacked)[0], "tumpuk", 15)
        desks = [(p["x"], p["z"]) for p in world["props"]]
        self.assertEqual(len(desks), 3)
        self.assertEqual(len(set(desks)), 3)

    def test_room_follows_the_photo_size_but_fits_the_agents(self):
        small = build_world(self.room(size_m=[8, 6])[0], "foto", 10)["walk"]
        crowded = build_world(self.room(size_m=[8, 6])[0], "foto", 50)["walk"]
        self.assertLess(small["halfWidth"] * 2, 12)
        self.assertGreater(crowded["halfWidth"] * crowded["halfDepth"] * 4, 50 * 6)

    def test_zone_anchors_stay_on_open_floor_and_are_reachable(self):
        for population in (10, 15, 30, 50):
            with self.subTest(population=population):
                world = build_world(self.room()[0], "foto", population)
                reached = reachable_zones(world)
                self.assertTrue(all(reached.values()), reached)
                for zone in world["zones"].values():
                    for o in world["obstacles"]:
                        self.assertGreater(obstacle_distance(*zone["center"], o), 0.85)

    def test_zone_label_sits_next_to_the_objects_it_names(self):
        labels = {"center": "Area Sofa dan Meja Kopi", "north": "Dinding TV dan Pohon Natal",
                  "south": "Bagian Depan Ruangan", "east": "Dinding Kaca", "west": "Area Bar"}
        data = layout("indoor", landmark="none") | {"objects": self.OBJECTS}
        for zone, label in labels.items():
            data["zones"][zone]["label"] = label
        for population in (10, 15, 30, 50):
            with self.subTest(population=population):
                world = build_world(validate_layout(data)[0], "foto", population)
                by = {p["kind"]: (p["x"], p["z"]) for p in world["props"]}
                zones = world["zones"]
                near = lambda zone, kind: math.dist(zones[zone]["center"], by[kind])
                self.assertLess(near("center", "sofa_l"), near("center", "xmas_tree"))
                self.assertLess(near("north", "tv"), near("north", "bar_table"))
                self.assertLess(near("west", "bar_table"), near("west", "xmas_tree"))
                centers = [z["center"] for z in zones.values()]
                spread = min(math.dist(a, b) for i, a in enumerate(centers) for b in centers[i + 1:])
                self.assertGreater(spread, 1.0)

    def test_objects_are_validated(self):
        data = layout("indoor") | {"objects": [{"type": "kursi_terbang", "x": 0.5, "z": 0.5},
                                               {"type": "tv", "x": 1.4, "z": "depan", "facing": "miring"}],
                                   "walls": "kertas", "size_m": [3, 100]}
        result, corrections = validate_layout(data)
        self.assertEqual(result["objects"], [{"type": "tv", "x": 1.0, "z": 0.5, "facing": "down"}])
        self.assertEqual(result["size_m"], [6.0, 60.0])
        self.assertNotIn("walls", result)
        self.assertEqual(len(corrections), 5)

    def test_outdoor_ignores_objects_and_glass_walls_reach_the_world(self):
        outdoor, corrections = validate_layout(layout() | {"objects": self.OBJECTS})
        self.assertNotIn("objects", outdoor)
        self.assertTrue(corrections)
        self.assertEqual(build_world(self.room(walls="glass")[0], "kaca", 15)["walls"], "glass")

    def test_scan_offers_the_object_vocabulary(self):
        body = TestClient(app).post("/api/agents/scan", json={"image": "data:image/png;base64,iVBORw0K"}).json()
        self.assertIn("sofa_l", body["options"]["objects"])
        self.assertTrue(body["layout"]["objects"])
        self.assertEqual(body["layout"]["landmark"], "none")


class ScanEndpointTests(unittest.TestCase):
    def setUp(self):
        self.client = TestClient(app)

    def test_scan_then_plan_with_the_edited_layout(self):
        scan = self.client.post("/api/agents/scan", json={"image": "data:image/png;base64,iVBORw0K"})
        self.assertEqual(scan.status_code, 200)
        body = scan.json()
        self.assertTrue(body["summary"])
        self.assertIn("wall_items", body["options"])
        edited = body["layout"]
        edited["zones"]["north"] |= {"label": "Papan tulis kelas", "amount": "many"}
        plan = self.client.post("/api/agents/plan", json={"prompt": "Bagaimana jika rapat wajib tiap pagi?", "layout": edited})
        self.assertEqual(plan.status_code, 200)
        self.assertTrue(plan.json()["scanned"])
        world = self.client.get(f"/api/agents/world/{plan.json()['plan_id']}").json()
        self.assertEqual(world["zones"]["north"]["label"], "Papan tulis kelas")
        self.assertEqual(world["wall_items"], edited["wall_items"])

    def test_scan_needs_an_image_data_url(self):
        self.assertEqual(self.client.post("/api/agents/scan", json={"image": "file:///foto.jpg"}).status_code, 422)

    def test_plan_with_a_broken_layout_is_refused(self):
        broken = {"name": "x", "environment": "indoor", "zones": {"center": {"label": "a", "kind": "kebun"}}}
        res = self.client.post("/api/agents/plan", json={"prompt": "Bagaimana jika rapat wajib tiap pagi?", "layout": broken})
        self.assertEqual(res.status_code, 422)
        self.assertIn("Denah tidak valid", res.json()["detail"])


class ProceduralPlanTests(unittest.TestCase):
    def setUp(self):
        self.client = TestClient(app)

    def test_mock_palm_oil_prompt_gets_a_procedural_world(self):
        res = self.client.get("/api/agents/plan", params={"prompt": "Bagaimana jika kebun sawit dikembalikan jadi hutan?"})
        self.assertEqual(res.status_code, 200)
        plan = res.json()
        self.assertEqual(plan["setting"], PROCEDURAL)
        self.assertEqual(plan["place"], "Perkebunan sawit Desa Sukamaju")
        world = self.client.get(f"/api/agents/world/{plan['plan_id']}")
        self.assertEqual(world.status_code, 200)
        body = world.json()
        self.assertEqual(body["zones"]["north"]["label"], "Kebun sawit tua")
        self.assertTrue(body["obstacles"])
        self.assertEqual(body, self.client.get(f"/api/agents/world/{plan['plan_id']}").json())  # dibangun sekali

    def test_photo_plan_builds_an_indoor_world(self):
        res = self.client.post("/api/agents/plan", json={"prompt": "Bagaimana jika rapat wajib tiap pagi?",
                                                         "image": "data:image/jpeg;base64,/9j/AAAA"})
        self.assertEqual(res.status_code, 200)
        plan = res.json()
        self.assertTrue(plan["photo"])
        world = self.client.get(f"/api/agents/world/{plan['plan_id']}").json()
        self.assertEqual(world["environment"], "indoor")
        self.assertEqual(world["landmark"], "podium")

    def test_photo_must_be_an_image_data_url(self):
        res = self.client.post("/api/agents/plan", json={"prompt": "Bagaimana jika rapat wajib tiap pagi?",
                                                         "image": "https://contoh.test/foto.jpg"})
        self.assertEqual(res.status_code, 422)

    def test_catalog_plan_and_unknown_plan_have_no_world(self):
        plan = live.compile_plan("Bagaimana jika karyawan wajib WFO?", Mock())
        self.assertEqual(self.client.get(f"/api/agents/world/{plan['plan_id']}").status_code, 404)
        self.assertEqual(self.client.get("/api/agents/world/tidak-ada").status_code, 404)


if __name__ == "__main__":
    unittest.main()

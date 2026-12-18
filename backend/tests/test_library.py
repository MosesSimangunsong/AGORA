import tempfile
import unittest
from pathlib import Path
from unittest import mock

from fastapi.testclient import TestClient

from app import library, live
from app.llm import Mock
from app.main import app
from app.personas import parse_markdown

# Format sama dengan hasil "Unduh .md" (frontend/src/lib/personaText.ts).
DOWNLOADED = """# Dewi, Developer

Umur 32 · dari prompt: "satu di antaranya agak perfeksionis"

## Latar
Developer senior yang sangat teliti
menjaga kualitas kode.

## Sifat
perfeksionis, curiga, kritis

## Cara bicara
analitis, sering mempertanyakan kualitas

## Yang dipedulikan
kode AI merusak standar kualitas

## Condong
lebih menolak

## Angka engine
- Keteguhan: tinggi → 0,8. Tiap ronde: opini baru = 0,8 × opini awal + 0,2 × rata-rata.
- Pengaruh: tinggi → ×1,3. Kepercayaan orang lain kepadanya dikali 1,3 (paling tinggi 1).
- Keaktifan: rendah → bobot 0,5. Antrean giliran = (giliran + 1) ÷ 0,5.
- Opini awal: -24 (menolak). (dampak peran -0,2 + condong lebih menolak -0,2) × 60 = -24.
"""


class MarkdownTests(unittest.TestCase):
    def test_downloaded_file_is_read_back(self):
        raw = parse_markdown(DOWNLOADED)
        self.assertEqual(raw["name"], "Dewi")
        self.assertEqual(raw["source_role"], "Developer")
        self.assertEqual(raw["age"], 32)
        self.assertEqual(raw["background"], "Developer senior yang sangat teliti menjaga kualitas kode.")
        self.assertEqual(raw["traits"], ["perfeksionis", "curiga", "kritis"])
        self.assertEqual(raw["leaning"], "more_oppose")
        self.assertEqual((raw["stubbornness"], raw["influence"], raw["activity"]), ("high", "high", "low"))

    def test_hand_written_file_with_few_sections(self):
        raw = parse_markdown("# Budi\n\n## Latar\nBarista pagi.\n\n## Sifat\nramah\nsabar\n\nKeteguhan: rendah\n")
        self.assertEqual((raw["name"], raw["traits"], raw["stubbornness"]), ("Budi", ["ramah", "sabar"], "low"))
        self.assertNotIn("influence", raw)  # nanti diisi nilai cadangan saat disimpan

    def test_broken_files_say_what_is_missing(self):
        with self.assertRaisesRegex(ValueError, "judul"):
            parse_markdown("## Latar\nx")
        with self.assertRaisesRegex(ValueError, "## Sifat"):
            parse_markdown("# Budi\n## Latar\nBarista.")


class StorageTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.db = Path(folder.name) / "agora.db"

    def test_save_list_and_delete(self):
        saved, corrections = library.save(parse_markdown(DOWNLOADED), "Developer", self.db)
        self.assertEqual(corrections, [])
        again, _ = library.save(parse_markdown(DOWNLOADED), "Developer", self.db)
        self.assertEqual(again["id"], saved["id"])  # watak yang sama tidak disimpan dua kali
        self.assertEqual([c["name"] for c in library.list_all(self.db)], ["Dewi"])
        self.assertNotIn("engine", saved)
        self.assertNotIn("role_id", saved)
        self.assertTrue(library.delete(saved["id"], self.db))
        self.assertEqual(library.list_all(self.db), [])
        self.assertFalse(library.delete(saved["id"], self.db))

    def test_missing_levels_get_fallback_and_are_reported(self):
        saved, corrections = library.save({"name": "Budi", "background": "Barista.", "traits": ["ramah"]}, "", self.db)
        self.assertEqual(saved["stubbornness"], "medium")
        self.assertEqual(saved["source_role"], "-")
        self.assertTrue(any("stubbornness" in c for c in corrections))


class CastTests(unittest.TestCase):
    def setUp(self):
        self.plan = live.compile_plan("Kantor mewajibkan WFO", Mock())
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.dewi, _ = library.save(parse_markdown(DOWNLOADED), "Developer", Path(folder.name) / "agora.db")

    def test_character_takes_the_slot_with_new_numbers(self):
        slot = 3
        role_id = self.plan["profile"]["personas"][slot]["role_id"]
        role = next(r for r in self.plan["profile"]["roles"] if r["role_id"] == role_id)
        notes = live.cast_character(self.plan, slot, self.dewi, Mock())
        persona = self.plan["profile"]["personas"][slot]
        self.assertFalse(any("tidak ditulis ulang" in note for note in notes))
        self.assertEqual((persona["name"], persona["role_id"], persona["traits"]), ("Dewi", role_id, ["perfeksionis", "curiga", "kritis"]))
        self.assertTrue(persona["from_library"])
        self.assertFalse(persona["from_prompt"])
        self.assertTrue(persona["worry"].startswith("[tiruan]"))  # ditulis ulang untuk topik ini
        new_role = role["label"].lower() != "developer"
        self.assertEqual(persona["background"].startswith("[tiruan]"), new_role)  # latar berganti hanya bila peran berganti
        expected = round(max(-1, min(1, role["impact"] - 0.2)) * 60)
        self.assertEqual(persona["engine"]["initial_score"], expected)
        self.assertEqual(persona["engine"]["stubbornness"], 0.8)
        self.assertEqual(len(self.plan["profile"]["personas"]), self.plan["population"])

    def test_ai_persona_with_the_same_name_is_renamed(self):
        taken = self.plan["profile"]["personas"][0]["name"]
        notes = live.cast_character(self.plan, 1, self.dewi | {"name": taken}, Mock())
        names = [p["name"] for p in self.plan["profile"]["personas"]]
        self.assertEqual(names[1], taken)
        self.assertNotEqual(names[0], taken)
        self.assertEqual(len(set(names)), len(names))
        self.assertIn(f"berganti nama menjadi {names[0]}", notes[0])

    def test_same_role_keeps_the_background(self):
        role_id = self.plan["profile"]["personas"][0]["role_id"]
        label = next(r["label"] for r in self.plan["profile"]["roles"] if r["role_id"] == role_id)
        live.cast_character(self.plan, 0, self.dewi | {"source_role": label}, Mock())
        persona = self.plan["profile"]["personas"][0]
        self.assertEqual(persona["background"], self.dewi["background"])
        self.assertTrue(persona["worry"].startswith("[tiruan]"))

    def test_two_library_characters_cannot_share_a_name(self):
        live.cast_character(self.plan, 1, self.dewi, Mock())
        with self.assertRaisesRegex(ValueError, "karakter pustaka lain"):
            live.cast_character(self.plan, 2, self.dewi, Mock())

    def test_failed_rewrite_keeps_the_old_worry(self):
        class Broken(Mock):
            def adapt_character(self, *args):
                raise TimeoutError("lambat")

        notes = live.cast_character(self.plan, 0, self.dewi, Broken())
        self.assertEqual(self.plan["profile"]["personas"][0]["worry"], "kode AI merusak standar kualitas")
        self.assertTrue(any("TimeoutError" in note for note in notes))

    @mock.patch("app.config.LLM_MOCK", True)
    def test_api_cast_returns_the_updated_plan(self):
        client = TestClient(app)
        with mock.patch.object(library, "get", return_value=self.dewi):
            response = client.post(f"/api/agents/plan/{self.plan['plan_id']}/cast", json={"slot": 2, "character_id": 1})
        self.assertEqual(response.status_code, 200)
        body = response.json()
        self.assertEqual(body["plan"]["profile"]["personas"][2]["name"], "Dewi")
        self.assertNotIn("world", body["plan"])
        missing = client.post("/api/agents/plan/tidak-ada/cast", json={"slot": 0, "character_id": 1})
        self.assertEqual(missing.status_code, 404)


if __name__ == "__main__":
    unittest.main()

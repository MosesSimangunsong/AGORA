import importlib
from collections import Counter
import json
import tempfile
import unittest
import unittest.mock
from pathlib import Path
from types import SimpleNamespace

from openai import APITimeoutError, InternalServerError, RateLimitError

from app import history
from app.agents import ACTIVE_SHARE, Decision, ROUNDS, friedkin_johnsen, simulate_agents
from app.engine import casting
from app.live import stream_agents, unsupported_numbers
from app.llm import ChatLLM, LLMUnavailable, Mock, RateLimit, parse_json
from app.replay import replay
from app.scene import PROCEDURAL_EXAMPLE
from app.world import validate_layout

ACTIVE_PER_ROUND = 50 // ACTIVE_SHARE  # profil uji berisi 50 agen

PROFILE = json.loads((Path(__file__).resolve().parents[1] / "examples" / "campus-motor.json").read_text(encoding="utf-8"))


class Recorder(Mock):
    """Mock yang mencatat konteks yang diterima setiap agen."""

    def __init__(self, override=None):
        self.contexts, self.override = [], override

    def decide(self, context):
        self.contexts.append(context)
        if self.override:
            result = self.override(context)
            if result is not None:
                return result
        return super().decide(context)


class FriedkinJohnsenTests(unittest.TestCase):
    def test_trust_matters_even_with_one_speaker(self):
        low = friedkin_johnsen(-0.8, -0.8, [(0.5, 0.1)], 0.5)
        high = friedkin_johnsen(-0.8, -0.8, [(0.5, 0.9)], 0.5)
        self.assertLess(low, high)

    def test_current_opinion_is_kept(self):
        drifted = friedkin_johnsen(0.3, -0.8, [(-0.8, 0.9)], 0.5)
        self.assertGreater(drifted, -0.8)

    def test_no_speaker_keeps_opinion_and_bounds_hold(self):
        self.assertEqual(friedkin_johnsen(0.2, 0.1, [], 0.5), 0.2)
        for a in (-1, 1):
            for b in (-1, 1):
                for c in (-1, 1):
                    for lam in (0, 0.5, 1):
                        self.assertTrue(-1 <= friedkin_johnsen(a, b, [(c, 0.5)], lam) <= 1)

    def test_order_of_speakers_does_not_matter(self):
        self.assertAlmostEqual(friedkin_johnsen(0, 0, [(1, 0.5), (-1, 0.2)], 0.3),
                               friedkin_johnsen(0, 0, [(-1, 0.2), (1, 0.5)], 0.3))


class AgentRunTests(unittest.TestCase):
    def test_full_run_with_mock(self):
        llm = Recorder()
        record = simulate_agents(PROFILE, 42, llm)
        self.assertEqual(len(record["agents"]), 50)
        self.assertEqual(record["agents"], casting(PROFILE, 42))
        self.assertEqual(record["llm_call_count"], ROUNDS * ACTIVE_PER_ROUND)
        self.assertEqual(len(llm.contexts), ROUNDS * ACTIVE_PER_ROUND)
        self.assertEqual(len(record["snapshots"]), ROUNDS + 1)
        self.assertIn("final_variance", record["report"])

    def test_small_population_keeps_one_turn_per_agent(self):
        llm = Recorder()
        record = simulate_agents(PROFILE | {"population": 15}, 42, llm)
        self.assertEqual(len(record["agents"]), 15)
        self.assertEqual(record["llm_call_count"], ROUNDS * 3)  # 15 agen / 5 ronde

    def test_report_comes_from_engine_data(self):
        record = simulate_agents(PROFILE, 42, Recorder())
        report, events = record["report"], record["events"]
        self.assertEqual(len(report["average_by_round"]), ROUNDS + 1)
        changed = {e["target_ids"][0] for e in events if e["type"] == "STANCE_CHANGE"}
        self.assertEqual({c["agent_id"] for c in report["opinion_changes"]}, changed)
        counts = report["action_counts"]
        self.assertEqual(counts["speak"], sum(e["type"] == "DISCUSSION" for e in events))
        self.assertGreater(counts["replies"], 0)

    def test_ai_that_always_picks_first_still_spreads_and_is_flagged(self):
        def first(context):
            return {"action": "speak", "target_id": context["contacts"][0]["agent_id"], "speech": "Pendapatku begini."}

        record = simulate_agents(PROFILE, 42, Recorder(first))
        audit = record["report"]["audit"]
        self.assertGreaterEqual(audit["direct_listeners"], 25, "daftar diacak: nama teratas berbeda-beda")
        self.assertGreaterEqual(audit["reach"], 0.5)
        self.assertEqual(audit["first_option_rate"], 1.0)
        self.assertTrue(any("teratas" in w for w in audit["warnings"]))

    def test_normal_run_has_no_order_warning(self):
        audit = simulate_agents(PROFILE, 42, Recorder())["report"]["audit"]
        self.assertFalse(any("teratas" in w for w in audit["warnings"]))

    def test_turning_points_say_whether_heard_directly(self):
        record = simulate_agents(PROFILE, 42, Recorder())
        events = {e["event_id"]: e for e in record["events"]}
        for point in record["report"]["turning_points"]:
            cause = events[point["cause_event_ids"][0]]
            self.assertEqual(point["addressed_id"], cause["target_ids"][0])
            self.assertEqual(point["channel"] == "direct", point["agent_id"] in cause["target_ids"])
        changes = record["report"]["opinion_changes"]
        switched = [c["label_before"] != c["label_after"] for c in changes]
        self.assertEqual(switched, sorted(switched, reverse=True), "yang pindah kelompok ditampilkan lebih dulu")
        self.assertEqual(record["report"]["group_switches"], sum(switched))

    def test_spoken_stance_is_kept_apart_from_internal_opinion(self):
        record = simulate_agents(PROFILE, 42, Recorder(lambda c: {
            "action": "speak", "target_id": c["contacts"][0]["agent_id"], "speech": "Saya setuju saja.", "expressed_stance": "support"}))
        talk = next(e for e in record["events"] if e["type"] == "DISCUSSION")
        self.assertIn(talk["payload"]["internal_stance"], ("support", "neutral", "oppose"))
        self.assertGreater(record["report"]["audit"]["stance_mismatch_rate"], 0)

    def test_every_agent_gets_a_turn(self):
        llm = Recorder()
        simulate_agents(PROFILE, 42, llm)
        turns = Counter(c["self"]["agent_id"] for c in llm.contexts)
        self.assertEqual(set(turns.values()), {1})
        self.assertEqual(len(turns), 50)

    def test_options_are_shuffled_but_reproducible(self):
        a, b = Recorder(), Recorder()
        simulate_agents(PROFILE, 42, a)
        simulate_agents(PROFILE, 42, b)
        orders = [[c["agent_id"] for c in ctx["contacts"]] for ctx in a.contexts]
        self.assertEqual(orders, [[c["agent_id"] for c in ctx["contacts"]] for ctx in b.contexts])
        self.assertTrue(any(order != sorted(order) for order in orders))

    def test_bystanders_hear_and_are_influenced(self):
        llm = Recorder()
        record = simulate_agents(PROFILE, 42, llm)
        talk = next(e for e in record["events"] if e["type"] == "DISCUSSION" and e["payload"]["overheard_by"])
        bystander = talk["payload"]["overheard_by"][0]
        memories = record["snapshots"][talk["round"]]["agents_state"][bystander]["memories"]
        self.assertIn(talk["event_id"], [m["source_event_id"] for m in memories])
        channels = {i["channel"] for e in record["events"] if e["type"] == "STANCE_CHANGE"
                    for i in e["payload"]["influence_factors"]["influences"]}
        self.assertEqual(channels, {"direct", "overheard"})
        heard_texts = [m["text"] for c in llm.contexts for m in c["memories"]]
        self.assertTrue(any(t.startswith("Kamu mendengar") for t in heard_texts))

    def test_speech_of_a_becomes_input_of_b_next_round(self):
        llm = Recorder()
        record = simulate_agents(PROFILE, 42, llm)
        first = next(e for e in record["events"] if e["type"] == "DISCUSSION" and e["round"] == 1)
        listener, speech = first["target_ids"][0], first["payload"]["dialogue"]
        later = [c for c in llm.contexts if c["self"]["agent_id"] == listener and c["round"] > 1]
        self.assertTrue(later, "pendengar diprioritaskan mendapat giliran berikutnya")
        self.assertTrue(any(speech in m["text"] for m in later[0]["memories"]))

    def test_agent_sees_only_its_own_opinion(self):
        llm = Recorder()
        simulate_agents(PROFILE, 42, llm)
        context = llm.contexts[0]
        self.assertTrue(all("opinion" not in c for c in context["contacts"]))

    def test_opinions_change_only_through_engine_events(self):
        record = simulate_agents(PROFILE, 7, Recorder())
        changes = [e for e in record["events"] if e["type"] == "STANCE_CHANGE"]
        self.assertTrue(changes)
        for change in changes:
            self.assertEqual(change["payload"]["reason_code"], "FRIEDKIN_JOHNSEN")
            self.assertTrue(all(record["events"][int(c[4:]) - 1]["type"] == "DISCUSSION" for c in change["cause_event_ids"]))

    def test_event_log_rebuilds_final_state(self):
        def actions(context):
            kind = ("approach", "leave", "idle")[len(context["self"]["name"]) % 3]
            if context["round"] == 2:
                return {"action": kind, "target_id": context["contacts"][0]["agent_id"], "emotion": "ragu"}
            return None

        record = simulate_agents(PROFILE, 3, Recorder(actions))
        self.assertTrue(any(e["type"] == "AGENT_ACTION" for e in record["events"]))
        self.assertEqual(replay(record, 0, ROUNDS), record["snapshots"][ROUNDS]["agents_state"])

    def test_invalid_decisions_are_logged_and_change_nothing(self):
        def bad(context):
            name = context["self"]["name"]
            if context["round"] != 1:
                return None
            if len(name) % 3 == 0:
                raise TimeoutError("lambat")
            if len(name) % 3 == 1:
                return {"action": "fly"}
            return {"action": "speak", "target_id": "agent_99", "speech": "Halo"}

        record = simulate_agents(PROFILE, 42, Recorder(bad))
        round_one = [e for e in record["events"] if e["round"] == 1 and e["type"] != "ANNOUNCEMENT"]
        self.assertEqual({e["type"] for e in round_one}, {"LLM_ERROR", "ACTION_REJECTED"})
        scores = lambda r: {a: s["stance_score"] for a, s in record["snapshots"][r]["agents_state"].items()}
        self.assertEqual(scores(1), scores(0))
        self.assertEqual(record["llm_error_count"], ACTIVE_PER_ROUND)

    def test_unknown_argument_is_rejected(self):
        def telepathy(context):
            if context["round"] == 1 and context["contacts"]:
                return {"action": "speak", "target_id": context["contacts"][0]["agent_id"],
                        "speech": "Ada argumen rahasia", "argument_id": "arg_tidak_ada"}
            return None

        record = simulate_agents(PROFILE, 42, Recorder(telepathy))
        self.assertTrue(all(e["type"] == "ACTION_REJECTED" for e in record["events"] if e["round"] == 1 and e["type"] != "ANNOUNCEMENT"))


    def test_null_written_as_text_means_no_value(self):
        decision = Decision.model_validate({"action": "speak", "target_id": "agent_01", "argument_id": "null"})
        self.assertIsNone(decision.argument_id)


class StreamTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.db = Path(folder.name) / "runs.db"

    def test_stream_order_and_narrative(self):
        chunks = list(stream_agents("Bagaimana jika motor dilarang masuk kampus?", 42, Mock(), self.db))
        kinds = [c.split("event: ")[1].split("\n")[0] for c in chunks]
        self.assertEqual(kinds[0], "status")
        self.assertEqual(kinds[1], "run")
        self.assertEqual(kinds[-1], "done")
        done = json.loads(chunks[-1].split("data: ", 1)[1])
        self.assertIn("[tiruan]", done["report"]["narrative"])

    def test_run_is_saved_and_replayable_from_sqlite(self):
        chunks = list(stream_agents("Bagaimana jika motor dilarang masuk kampus?", 42, Mock(), self.db))
        done = json.loads(chunks[-1].split("data: ", 1)[1])
        saved = history.get_run(done["report"]["history_id"], self.db)
        self.assertEqual(saved["history_status"], "completed")
        streamed = sum("event: sim" in c for c in chunks)
        self.assertEqual(len(saved["events"]), streamed)
        self.assertEqual(replay(saved, 0, ROUNDS), saved["snapshots"][ROUNDS]["agents_state"])
        self.assertEqual(history.list_runs(self.db)[0]["status"], "completed")

    def test_closed_stream_marks_run_unfinished(self):
        stream = stream_agents("Bagaimana jika motor dilarang masuk kampus?", 42, Mock(), self.db)
        while "event: sim" not in next(stream):
            pass
        stream.close()
        run = history.list_runs(self.db)[0]
        self.assertTrue(run["status"].startswith("failed"))
        self.assertTrue(history.get_run(run["id"], self.db)["events"])

    def test_numbers_in_explanation_are_checked_against_engine_data(self):
        facts = {"final_distribution": {"support": 1, "oppose": 23}, "final_percentages": {"oppose": 46.0}, "level": [-0.2]}
        self.assertEqual(unsupported_numbers("Menolak 23 orang (46%), rata-rata -0,2.", facts), [])
        self.assertEqual(unsupported_numbers("Dukungan naik 15 persen.", facts), ["15"])
        chunks = list(stream_agents("Bagaimana jika motor dilarang masuk kampus?", 42, Mock(), self.db))
        self.assertEqual(json.loads(chunks[-1].split("data: ", 1)[1])["report"]["narrative_unsupported_numbers"], [])

    def test_out_of_scope_prompt_fails_clearly(self):
        chunks = list(stream_agents("Bagaimana jika harga beras naik?", 42, Mock(), self.db))
        self.assertEqual(len(chunks), 2)
        self.assertIn("event: failed", chunks[-1])

    def test_missing_key_is_unavailable(self):
        with unittest.mock.patch("app.config.LLM_API_KEY", ""):
            with self.assertRaises(LLMUnavailable):
                ChatLLM()


class ChatLLMTests(unittest.TestCase):
    def client(self, *replies):
        replies = list(replies)
        create = lambda **_: SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content=replies.pop(0)))])
        return SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=create)))

    def test_parse_json_strips_code_fence(self):
        self.assertEqual(parse_json('```json\n{"a": 1}\n```'), {"a": 1})

    def test_compile_retries_once_after_invalid_profile(self):
        designed = PROFILE | {"setting": "prosedural", "layout": PROCEDURAL_EXAMPLE}
        gemini = ChatLLM(self.client('{"main_question": "x"}', json.dumps(designed)), RateLimit(1000))
        profile, _ = gemini.compile_scenario("motor dilarang")
        self.assertEqual(profile["main_question"], PROFILE["main_question"])
        self.assertEqual(profile["setting"], "prosedural")

    def test_compile_rejects_catalog_maps_and_asks_for_a_layout(self):
        # Penyusun AI selalu merancang tempat sendiri; memilih map Blender yang sudah ada dianggap jawaban salah.
        designed = PROFILE | {"setting": "prosedural", "layout": PROCEDURAL_EXAMPLE}
        gemini = ChatLLM(self.client(json.dumps(PROFILE | {"setting": "sekolah"}), json.dumps(designed)), RateLimit(1000))
        profile, _ = gemini.compile_scenario("motor dilarang")
        self.assertEqual(profile["layout"]["name"], PROCEDURAL_EXAMPLE["name"])
        only_catalog = ChatLLM(self.client(*[json.dumps(PROFILE | {"setting": "kantor"})] * 2), RateLimit(1000))
        with self.assertRaises(LLMUnavailable):
            only_catalog.compile_scenario("motor dilarang")

    def test_scanned_layout_is_kept_even_if_the_ai_writes_another(self):
        # Denah hasil scan sudah disetujui pengguna: AI hanya menulis skenario, tempatnya tidak boleh diganti.
        scanned = validate_layout(PROCEDURAL_EXAMPLE | {"name": "Ruang kelas dari foto"})[0]
        other = PROFILE | {"setting": "prosedural", "layout": PROCEDURAL_EXAMPLE}
        gemini = ChatLLM(self.client(json.dumps(other)), RateLimit(1000))
        profile, _ = gemini.compile_scenario("motor dilarang", layout=scanned)
        self.assertEqual(profile["layout"]["name"], "Ruang kelas dari foto")

    def test_scan_photo_returns_summary_and_zone_notes(self):
        scanned = json.loads(json.dumps(PROCEDURAL_EXAMPLE))
        scanned["zones"]["north"] |= {"seen": "papan tulis dan meja guru di belakang", "amount": "few"}
        reply = json.dumps({"summary": "Ruang kelas dengan deret meja.", "layout": scanned})
        result, _ = ChatLLM(self.client("bukan json", reply), RateLimit(1000)).scan_photo("data:image/jpeg;base64,AAAA")
        self.assertEqual(result["summary"], "Ruang kelas dengan deret meja.")
        self.assertEqual(result["layout"]["zones"]["north"]["seen"], "papan tulis dan meja guru di belakang")
        self.assertEqual(result["layout"]["zones"]["north"]["amount"], "few")

    def test_compile_uses_the_agent_count_chosen_by_the_user(self):
        designed = PROFILE | {"setting": "prosedural", "layout": PROCEDURAL_EXAMPLE, "population": 40}
        profile, _ = ChatLLM(self.client(json.dumps(designed)), RateLimit(1000)).compile_scenario("motor dilarang", agents=12)
        self.assertEqual(profile["population"], 12)
        self.assertEqual(sum(r["count"] for r in profile["roles"]), 12)

    def test_scan_suggests_a_clamped_agent_count(self):
        reply = json.dumps({"summary": "Kafe kecil.", "population": 4, "layout": PROCEDURAL_EXAMPLE})
        result, _ = ChatLLM(self.client(reply), RateLimit(1000)).scan_photo("data:image/jpeg;base64,AAAA")
        self.assertEqual(result["population"], 10)
        no_guess = json.dumps({"summary": "Kafe kecil.", "population": "banyak", "layout": PROCEDURAL_EXAMPLE})
        result, _ = ChatLLM(self.client(no_guess), RateLimit(1000)).scan_photo("data:image/jpeg;base64,AAAA")
        self.assertNotIn("population", result)

    def test_scan_of_a_non_place_photo_is_refused(self):
        gemini = ChatLLM(self.client('{"error": "foto wajah, bukan tempat"}'), RateLimit(1000))
        with self.assertRaisesRegex(LLMUnavailable, "Foto tidak bisa dipindai"):
            gemini.scan_photo("data:image/jpeg;base64,AAAA")

    @staticmethod
    def api_error(kind, message):
        error = kind.__new__(kind)  # tanpa respons HTTP; cukup jenis galatnya
        Exception.__init__(error, message)
        return error

    def flaky_client(self, *outcomes):
        """Klien palsu: tiap panggilan mengambil hasil berikutnya; galat dilempar, teks dikembalikan."""
        outcomes, calls = list(outcomes), []
        def create(**_):
            calls.append(1)
            outcome = outcomes.pop(0)
            if isinstance(outcome, Exception):
                raise outcome
            return SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content=outcome))])
        return SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=create))), calls

    @unittest.mock.patch("app.llm.RETRY_DELAYS_SECONDS", (0, 0))
    def test_server_error_is_retried(self):
        client, calls = self.flaky_client(self.api_error(InternalServerError, "Error code: 503"), '{"action": "idle"}')
        self.assertEqual(ChatLLM(client, RateLimit(1000)).ask("s", "u"), '{"action": "idle"}')
        self.assertEqual(len(calls), 2)

    @unittest.mock.patch("app.llm.RETRY_DELAYS_SECONDS", (0, 0))
    def test_repeated_timeout_gives_up_after_two_retries(self):
        timeout = self.api_error(APITimeoutError, "Request timed out.")
        client, calls = self.flaky_client(timeout, timeout, timeout, '{"action": "idle"}')
        with self.assertRaises(APITimeoutError):
            ChatLLM(client, RateLimit(1000)).ask("s", "u")
        self.assertEqual(len(calls), 3)

    @unittest.mock.patch("app.llm.RATE_LIMIT_RETRY_SECONDS", 0)
    def test_rate_limit_is_retried_once(self):
        limited = self.api_error(RateLimitError, "Error code: 429")
        client, calls = self.flaky_client(limited, '{"action": "idle"}')
        self.assertEqual(ChatLLM(client, RateLimit(1000)).ask("s", "u"), '{"action": "idle"}')
        client, calls = self.flaky_client(limited, limited, '{"action": "idle"}')
        with self.assertRaises(RateLimitError):
            ChatLLM(client, RateLimit(1000)).ask("s", "u")
        self.assertEqual(len(calls), 2)

    @unittest.mock.patch("app.llm.RATE_LIMIT_RETRY_SECONDS", 0)
    def test_compile_quota_error_is_explained_after_one_retry(self):
        limited = self.api_error(RateLimitError, "Error code: 429")
        client, calls = self.flaky_client(limited, limited)
        with self.assertRaisesRegex(LLMUnavailable, "Kuota API Gemini"):
            ChatLLM(client, RateLimit(1000)).compile_scenario("motor dilarang")
        self.assertEqual(len(calls), 2)

    def test_photo_estimate_is_only_a_hint(self):
        sent = {}
        def create(**kwargs):
            sent.update(kwargs)
            return SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content='{"error": "cukup"}'))])
        client = SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=create)))
        gemini = ChatLLM(client, RateLimit(1000))
        with self.assertRaises(LLMUnavailable):
            gemini.compile_scenario("6 developer dan 4 PO", agents_hint=12)
        system = sent["messages"][0]["content"]
        self.assertIn("Perkiraan dari foto tempat: 12", system)
        self.assertNotIn("WAJIB 12", system)
        with self.assertRaises(LLMUnavailable):
            gemini.compile_scenario("6 developer dan 4 PO", agents=20, agents_hint=12)
        self.assertNotIn("Perkiraan dari foto", sent["messages"][0]["content"])

    def test_compile_refusal_is_reported(self):
        gemini = ChatLLM(self.client('{"error": "bukan soal motor"}'), RateLimit(1000))
        with self.assertRaises(LLMUnavailable):
            gemini.compile_scenario("harga beras")

    def test_decide_limits_targets_to_contacts(self):
        sent = {}
        def create(**kwargs):
            sent.update(kwargs)
            return SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content='{"action": "idle"}'))])
        client = SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=create)))
        context = {"contacts": [{"agent_id": "agent_02"}], "known_arguments": [{"argument_id": "arg_cost"}]}
        self.assertEqual(ChatLLM(client, RateLimit(1000)).decide(context), {"action": "idle"})
        props = sent["response_format"]["json_schema"]["schema"]["properties"]
        self.assertEqual(props["target_id"]["enum"], ["agent_02", None])
        self.assertEqual(props["argument_id"]["enum"], ["arg_cost", None])


class ProviderTests(unittest.TestCase):
    def provider(self, **env):
        from app import config
        with unittest.mock.patch.dict("os.environ", env, clear=True), unittest.mock.patch("dotenv.load_dotenv"):
            importlib.reload(config)
            picked = (config.LLM_PROVIDER, config.LLM_API_KEY, config.LLM_MODEL, config.LLM_BASE_URL)
        importlib.reload(config)
        return picked

    def test_gemini_first_when_both_keys_filled(self):
        self.assertEqual(self.provider(GEMINI_API_KEY="g", OPENAI_API_KEY="o")[:2], ("gemini", "g"))

    def test_openai_when_only_openai_key(self):
        name, key, model, url = self.provider(OPENAI_API_KEY="o")
        self.assertEqual((name, key, model), ("openai", "o", "gpt-5-nano"))
        self.assertIn("openai.com", url)

    def test_no_key_means_unavailable(self):
        self.assertEqual(self.provider()[:2], ("gemini", ""))


if __name__ == "__main__":
    unittest.main()

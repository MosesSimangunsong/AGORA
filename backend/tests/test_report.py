import unittest

from app.report import build_report


class ReportTests(unittest.TestCase):
    profile = {"main_question": "Apakah kebijakan ini disetujui?", "assumptions": ["Uji sintetis."]}

    def test_snapshot_counts_and_event_evidence(self):
        snapshots = [
            {"round": 0, "agents_state": {"a": {"stance_score": -21}, "b": {"stance_score": 20}}},
            {"round": 1, "agents_state": {"a": {"stance_score": -22}, "b": {"stance_score": 21}}},
        ]
        events = []
        for speaker, listener, before, after, old_label, new_label in [
            ("a", "b", 20, 21, "neutral", "support"),
            ("b", "a", -21, -22, "oppose", "oppose"),
        ]:
            sequence = len(events) + 1
            discussion_id = f"evt_{sequence}"
            events.extend([
                {
                    "type": "DISCUSSION", "event_id": discussion_id, "round": 1,
                    "actor_ids": [speaker], "target_ids": [listener],
                    "payload": {"argument_id": "arg_1", "dialogue": "Contoh argumen."},
                },
                {
                    "type": "STANCE_CHANGE", "event_id": f"evt_{sequence + 1}", "round": 1,
                    "cause_event_ids": [discussion_id], "sequence_no": sequence + 1,
                    "target_ids": [listener], "state_patch": {listener: {
                        "label_before": old_label, "label_after": new_label,
                        "stance_before": before, "stance_after": after,
                    }},
                },
            ])

        metrics, report = build_report(self.profile, 42, "0.2.0", snapshots, events)
        self.assertEqual(report["final_distribution"], {"support": 1, "neutral": 0, "oppose": 1})
        self.assertEqual(report["distribution_change"], {"support": 1, "neutral": -1, "oppose": 0})
        self.assertEqual(report["final_percentages"], {"support": 50, "neutral": 0, "oppose": 50})
        self.assertEqual(metrics[1]["interaction_count"], 2)
        self.assertEqual(metrics[1]["stance_update_count"], 2)
        self.assertEqual(metrics[1]["stance_switch_count"], 1)
        self.assertEqual(metrics[1]["attributed_influence"], {"a": 1, "b": 1})
        self.assertEqual(metrics[1]["average_stance"], -0.5)
        self.assertEqual(report["turning_points"][0]["cause_event_ids"], ["evt_1"])
        self.assertEqual(report["turning_points"][0]["dialogue"], events[0]["payload"]["dialogue"])

    def test_no_invented_turning_point(self):
        states = {"a": {"stance_score": 0}}
        snapshots = [{"round": number, "agents_state": states} for number in range(6)]
        metrics, report = build_report(self.profile, 7, "0.2.0", snapshots, [])
        self.assertEqual(report["turning_points"], [])
        self.assertEqual(report["distribution_change"], dict.fromkeys(("support", "neutral", "oppose"), 0))
        self.assertTrue(all(row["interaction_count"] == 0 for row in metrics))

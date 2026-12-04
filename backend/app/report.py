"""Metrik dan bukti laporan dari snapshot serta event yang sudah terjadi."""

from collections import Counter, defaultdict

from .population import stance_label

LABELS = ("support", "neutral", "oppose")
SYNTHETIC_WARNING = (
    "Hasil berasal dari agen sintetis dan aturan eksperimental. Ini bukan survei, "
    "bukan data perilaku nyata, dan tidak dapat dipakai sendiri untuk memprediksi "
    "respons populasi sungguhan."
)


def build_report(
    profile: dict, seed: int, ruleset_version: str, snapshots: list[dict], events: list[dict]
) -> tuple[list[dict], dict]:
    events_by_round = defaultdict(list)
    discussions = {}
    for event in events:
        events_by_round[event["round"]].append(event)
        if event["type"] == "DISCUSSION":
            discussions[event["event_id"]] = event

    metrics = []
    changes = []
    for snapshot in snapshots:
        round_number = snapshot["round"]
        states = snapshot["agents_state"]
        scores = [state["stance_score"] for state in states.values()]
        counts = Counter(stance_label(score) for score in scores)
        row = {
            "round": round_number,
            "distribution": {label: counts[label] for label in LABELS},
            "average_stance": round(sum(scores) / len(scores), 2),
            "interaction_count": 0,
            "stance_update_count": 0,
            "stance_switch_count": 0,
            "attributed_influence": dict.fromkeys(states, 0),
        }
        for event in events_by_round[round_number]:
            if event["type"] == "DISCUSSION":
                row["interaction_count"] += 1
            elif event["type"] == "STANCE_CHANGE":
                cause = discussions[event["cause_event_ids"][0]]
                speaker_id = cause["actor_ids"][0]
                agent_id = event["target_ids"][0]
                patch = event["state_patch"][agent_id]
                delta = patch["stance_after"] - patch["stance_before"]
                switched = patch["label_before"] != patch["label_after"]
                row["stance_update_count"] += 1
                row["stance_switch_count"] += int(switched)
                row["attributed_influence"][speaker_id] += abs(delta)
                changes.append({
                    "round": round_number,
                    "sequence_no": event["sequence_no"],
                    "event_id": event["event_id"],
                    "cause_event_ids": list(event["cause_event_ids"]),
                    "speaker_id": speaker_id,
                    "agent_id": agent_id,
                    "argument_id": cause["payload"]["argument_id"],
                    "dialogue": cause["payload"]["dialogue"],
                    **patch,
                })
        metrics.append(row)

    # Utamakan perpindahan kategori, lalu besarnya perubahan skor.
    changes.sort(key=lambda point: (
        point["label_before"] == point["label_after"],
        -abs(point["stance_after"] - point["stance_before"]),
        point["sequence_no"],
    ))
    highlights = sorted(changes[:3], key=lambda point: point["sequence_no"])
    initial = metrics[0]["distribution"]
    final = metrics[-1]["distribution"]
    population = sum(final.values())
    report = {
        "main_question": profile["main_question"],
        "seed": seed,
        "ruleset_version": ruleset_version,
        "initial_distribution": initial,
        "final_distribution": final,
        "final_percentages": {label: round(100 * final[label] / population, 2) for label in LABELS},
        "distribution_change": {label: final[label] - initial[label] for label in LABELS},
        "turning_points": highlights,
        "assumptions": list(profile["assumptions"]),
        "synthetic_warning": SYNTHETIC_WARNING,
    }
    return metrics, report

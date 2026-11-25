"""Penjelasan dari rekaman tersimpan untuk inspector dan Reason Explorer. Tidak memanggil AI."""

from .population import stance_label


def _person(agents: dict, agent_id: str) -> dict:
    agent = agents[agent_id]
    return {"agent_id": agent_id, "display_name": agent["display_name"], "role_label": agent["role_label"]}


def explain(recording: dict, event_id: str) -> dict:
    """Rantai bukti untuk satu DISCUSSION atau STANCE_CHANGE.

    Isinya siapa berbicara kepada siapa, argumen apa, dari mana pembicara mengetahuinya,
    faktor rumus pengaruh, dan perubahan skor yang ditimbulkan (jika ada).
    """
    events = {event["event_id"]: event for event in recording["events"]}
    event = events.get(event_id)
    if event is None:
        raise ValueError(f"Event {event_id} tidak ada dalam rekaman.")
    if event["type"] == "STANCE_CHANGE":
        discussion, change = events[event["cause_event_ids"][0]], event
    elif event["type"] == "DISCUSSION":
        discussion = event
        change = next((e for e in recording["events"]
                       if e["type"] == "STANCE_CHANGE" and e["cause_event_ids"] == [event_id]), None)
    else:
        raise ValueError(f"Event {event_id} bertipe {event['type']} tidak punya penjelasan pengaruh.")

    agents = {agent["agent_id"]: agent for agent in recording["agents"]}
    arguments = {argument["argument_id"]: argument for argument in recording["profile"]["arguments"]}
    payload = discussion["payload"]
    argument = arguments[payload["argument_id"]]
    origin = payload["argument_origin"]
    listener = discussion["target_ids"][0]
    result = {
        "discussion_event_id": discussion["event_id"],
        "round": discussion["round"],
        "speaker": _person(agents, discussion["actor_ids"][0]),
        "listener": _person(agents, listener),
        "dialogue": payload["dialogue"],
        "dialogue_source": payload["dialogue_source"],
        "argument": {key: argument[key] for key in ("argument_id", "summary", "direction", "strength")},
        # Asal pengetahuan: event diskusi sebelumnya, atau rilis awal untuk peran pembicara.
        "speaker_learned_from": origin,
        "influence_factors": payload["influence_factors"],
        "stance_change": None,
    }
    if change:
        patch = change["state_patch"][listener]
        result["stance_change"] = {
            "event_id": change["event_id"],
            "reason_code": change["payload"]["reason_code"],
            **patch,
            "switched_category": patch["label_before"] != patch["label_after"],
        }
    return result


def agent_history(recording: dict, agent_id: str) -> dict:
    """Riwayat satu agen: skor per ronde, perubahan beserta penyebab, dan memori akhir."""
    agents = {agent["agent_id"]: agent for agent in recording["agents"]}
    if agent_id not in agents:
        raise ValueError(f"Agen {agent_id} tidak ada dalam rekaman.")
    stance_by_round = []
    for snapshot in recording["snapshots"]:
        score = snapshot["agents_state"][agent_id]["stance_score"]
        stance_by_round.append({"round": snapshot["round"], "stance_score": score, "stance_label": stance_label(score)})

    involved = [
        event for event in recording["events"]
        if agent_id in event["actor_ids"] + event["target_ids"] and event["type"] != "LLM_FALLBACK"
    ]
    # Hanya perubahan skor agen ini sendiri; saat ia berbicara, yang berubah adalah pendengarnya.
    changes = [explain(recording, event["event_id"]) for event in involved
               if event["type"] == "STANCE_CHANGE" and agent_id in event["target_ids"]]
    return {
        "agent": agents[agent_id],
        "stance_by_round": stance_by_round,
        "conversations": [
            {"event_id": event["event_id"], "round": event["round"],
             "role": "speaker" if agent_id in event["actor_ids"] else "listener",
             "with": _person(agents, (event["target_ids"] if agent_id in event["actor_ids"]
                                      else event["actor_ids"])[0]),
             "dialogue": event["payload"]["dialogue"]}
            for event in involved if event["type"] == "DISCUSSION"
        ],
        "stance_changes": changes,
        "memories": recording["snapshots"][-1]["agents_state"][agent_id]["memories"],
    }

"""Transisi state yang dipakai saat simulasi maupun saat membaca rekaman."""

from copy import deepcopy


def learn(state: dict, argument_id: str) -> None:
    if argument_id not in state["known_information"]:
        state["known_information"].append(argument_id)
        state["known_information"].sort()


def release_arguments(profile: dict, states: dict, round_no: int) -> None:
    """Rilis dari profil terkunci tetap terjadi pada ronde tanpa percakapan."""
    for argument in profile["arguments"]:
        if argument["release_round"] == round_no:
            for state in states.values():
                if state["role_id"] in argument["initial_holders"]:
                    learn(state, argument["argument_id"])


def remember(state: dict, event: dict, summary: str, impact: int = 0) -> None:
    entry = {
        "memory_id": f"{state['agent_id']}:{event['event_id']}",
        "source_event_id": event["event_id"],
        "argument_id": event["payload"].get("argument_id"),
        "summary": summary,
        "round": event["round"],
        "salience": abs(impact),
    }
    memories = state["memories"]
    memories.append(entry)
    if len(memories) > 5:
        # Besar perubahan (poin skor) dan kebaruan (ronde) menentukan retensi.
        least_salient = min(
            range(len(memories)), key=lambda i: memories[i]["salience"] + memories[i]["round"]
        )
        memories.pop(least_salient)


def apply_event(states: dict, event: dict) -> None:
    payload = event["payload"]
    match event["type"]:
        case "ANNOUNCEMENT":
            for agent_id in event["target_ids"]:
                learn(states[agent_id], payload["argument_id"])
                remember(states[agent_id], event, payload["text"])
        case "DISCUSSION":
            speaker, = event["actor_ids"]
            listener, = event["target_ids"]
            argument = payload["argument_id"]  # None: ucapan agen LLM tanpa argumen profil
            if argument is not None:
                if argument not in states[speaker]["known_information"]:
                    raise ValueError(f"Pembicara belum menerima {argument}.")
                learn(states[listener], argument)
            for agent_id in (speaker, listener):
                states[agent_id]["zone_id"] = event["zone_id"]
                remember(states[agent_id], event, payload["dialogue"])
            for agent_id in payload.get("overheard_by", []):  # engine agen: orang di zona yang sama ikut mendengar
                if argument is not None:
                    learn(states[agent_id], argument)
                remember(states[agent_id], event, payload["dialogue"])
            if "emotion" in payload:
                states[speaker]["emotion"] = payload["emotion"]
        case "STANCE_CHANGE":
            listener, = event["target_ids"]
            patch = event["state_patch"][listener]
            state = states[listener]
            if state["stance_score"] != patch["stance_before"]:
                raise ValueError("Skor awal rekaman tidak cocok dengan state pendengar.")
            state["stance_score"] = patch["stance_after"]
            delta = patch["stance_after"] - patch["stance_before"]
            remember(state, event, f"Sikap {patch['stance_before']} → {patch['stance_after']}", delta)
        case "AGENT_ACTION":
            actor, = event["actor_ids"]
            states[actor]["zone_id"] = event["zone_id"]
            states[actor]["activity"] = payload["action"].upper()
            states[actor]["emotion"] = payload["emotion"]
        case "LLM_FALLBACK" | "LLM_ERROR" | "ACTION_REJECTED":
            pass  # Catatan kegagalan LLM atau tindakan yang ditolak tidak mengubah state sosial.
        case _:
            raise ValueError(f"Jenis event tidak didukung: {event['type']}")


def replay(recording: dict, from_round: int = 0, through_round: int = 5) -> dict:
    """Pulihkan seluruh state dari akhir ronde pilihan sampai akhir ronde tujuan."""
    if not 0 <= from_round <= through_round <= 5:
        raise ValueError("Rentang ronde replay harus berurutan antara 0 dan 5.")
    snapshot = recording["snapshots"][from_round]
    states = deepcopy(snapshot["agents_state"])
    sequence = snapshot["through_sequence_no"]
    for round_no in range(from_round + 1, through_round + 1):
        release_arguments(recording["profile"], states, round_no)
        for event in recording["events"]:
            if event["round"] == round_no:
                if event["run_id"] != recording["run_id"] or event["sequence_no"] != sequence + 1:
                    raise ValueError("Urutan event rekaman terputus.")
                apply_event(states, event)
                sequence += 1
        if sequence != recording["snapshots"][round_no]["through_sequence_no"]:
            raise ValueError(f"Event ronde {round_no} tidak lengkap.")
    return states

"""Log lengkap satu run untuk dibaca manusia: setiap event diberi nama orang, peran, zona, dan teks argumen.

Rekaman mentah (/api/agents/runs/{id}) memakai id agen dan id argumen; halaman log di browser memakai hasil ini,
jadi tidak perlu tahu skema event. Run yang belum selesai atau terputus tetap bisa dibaca sampai event terakhirnya.
"""

from pathlib import Path

from . import history

KINDS = ("announcement", "discussion", "action", "stance", "rejected", "error", "other")
ACTION_WORDS = {"idle": "diam", "approach": "mendekati", "leave": "pindah tempat"}
# Run dengan map katalog tidak punya label zona di profil: arah mata anginnya yang ditampilkan.
ZONE_WORDS = {"center": "tengah", "north": "utara", "south": "selatan", "east": "timur", "west": "barat"}


def build_log(run_id: int, path: Path = history.DB_PATH) -> dict | None:
    meta = history.run_meta(run_id, path)
    record = history.get_run(run_id, path)
    if meta is None or record is None:
        return None
    profile = record.get("profile", {})
    people = {a["agent_id"]: {"id": a["agent_id"], "name": a["display_name"], "role": a["role_label"]}
              for a in record.get("agents", [])}
    zones = ZONE_WORDS | {zone: row["label"] for zone, row in profile.get("layout", {}).get("zones", {}).items()}
    arguments = {a["argument_id"]: a["summary"] for a in profile.get("arguments", [])}
    entries = [_entry(event, people, zones, arguments) for event in record.get("events", [])]
    counts = dict.fromkeys(KINDS, 0)
    for entry in entries:
        counts[entry["kind"]] += 1
    rounds = sorted({entry["round"] for entry in entries})
    return {
        "run": meta | {"main_question": profile.get("main_question"), "announcement": profile.get("announcement"),
                       "place": profile.get("layout", {}).get("name"), "status": record.get("history_status", meta["status"])},
        "people": list(people.values()),
        "counts": counts,
        "rounds": [{"round": n, "entries": [e for e in entries if e["round"] == n]} for n in rounds],
    }


def _entry(event: dict, people: dict, zones: dict, arguments: dict) -> dict:
    def person(agent_id):
        return people.get(agent_id, {"id": agent_id, "name": agent_id, "role": ""})

    kind, payload = event["type"], event.get("payload", {})
    actors = [person(a) for a in event.get("actor_ids", [])]
    targets = [person(a) for a in event.get("target_ids", [])]
    base = {"seq": event["sequence_no"], "round": event.get("round", 0), "type": kind,
            "zone": zones.get(event.get("zone_id"), event.get("zone_id"))}
    actor = actors[0] if actors else None
    target = targets[0] if targets else None
    if kind == "ANNOUNCEMENT":
        return base | {"kind": "announcement", "text": payload.get("text", ""), "reached": targets}
    if kind == "DISCUSSION":
        internal, expressed = payload.get("internal_stance"), payload.get("expressed_stance")
        return base | {
            "kind": "discussion", "actor": actor, "target": target, "text": payload.get("dialogue", ""),
            "emotion": payload.get("emotion"), "reason": payload.get("reason_summary"),
            "argument": arguments.get(payload.get("argument_id")), "internal_stance": internal,
            "expressed_stance": expressed, "mismatch": bool(internal and expressed and internal != expressed),
            "overheard_by": [person(a) for a in payload.get("overheard_by", [])],
            "trust": payload.get("edge", {}).get("trust"),
        }
    if kind == "AGENT_ACTION":
        action = payload.get("action", "")
        return base | {"kind": "action", "actor": actor, "target": target, "action": action,
                       "text": ACTION_WORDS.get(action, action), "emotion": payload.get("emotion"),
                       "reason": payload.get("reason_summary"), "expressed_stance": payload.get("expressed_stance")}
    if kind == "STANCE_CHANGE":
        factors = payload.get("influence_factors", {})
        changes = [{"agent": person(agent_id), "before": patch.get("stance_before"), "after": patch.get("stance_after"),
                    "label_before": patch.get("label_before"), "label_after": patch.get("label_after")}
                   for agent_id, patch in event.get("state_patch", {}).items()]
        influences = [{"agent": person(i["agent_id"]), "opinion": round(i["opinion"] * 100, 1), "trust": i.get("trust"),
                       "factor": i.get("influence_factor", 1.0), "channel": i.get("channel")}
                      for i in factors.get("influences", [])]
        return base | {"kind": "stance", "actor": changes[0]["agent"] if changes else actor, "changes": changes,
                       "influences": influences, "stubbornness": factors.get("stubbornness"),
                       "initial_opinion": _percent(factors.get("initial_opinion")),
                       "calculation": _calculation(factors),
                       "switched": any(c["label_before"] != c["label_after"] for c in changes)}
    if kind == "ACTION_REJECTED":
        decision = payload.get("decision", {})
        return base | {"kind": "rejected", "actor": actor, "text": payload.get("reason", ""),
                       "attempt": {"action": decision.get("action"), "speech": decision.get("speech"),
                                   "target": person(decision["target_id"]) if decision.get("target_id") else None}}
    if kind == "LLM_ERROR":
        return base | {"kind": "error", "actor": actor, "text": payload.get("reason", "")}
    return base | {"kind": "other", "actor": actor, "target": target, "text": str(payload)[:300]}


def _percent(value) -> float | None:
    return None if value is None else round(value * 100, 1)


def _calculation(factors: dict) -> dict | None:
    """Hitungan Friedkin-Johnsen dari angka yang tercatat (sama dengan agents.friedkin_johnsen), skala -100..100.

    rata-rata = (bobot diri x opini sekarang + jumlah opini pembicara x kepercayaan) / (bobot diri + jumlah kepercayaan)
    opini baru = keteguhan x opini awal + (1 - keteguhan) x rata-rata
    """
    try:
        own, now, start = factors["self_weight"], factors["current_opinion"], factors["initial_opinion"]
        stubbornness, heard = factors["stubbornness"], factors["influences"]
    except KeyError:
        return None
    total = own + sum(i["trust"] for i in heard)
    social = (own * now + sum(i["opinion"] * i["trust"] for i in heard)) / total
    result = max(-1.0, min(1.0, stubbornness * start + (1 - stubbornness) * social))
    return {"self_weight": own, "current": round(now * 100, 2), "social": round(social * 100, 2),
            "result": round(result * 100, 2)}

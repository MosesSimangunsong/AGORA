"""Engine AGORA untuk satu profil terkunci. Waktu tontonan diatur oleh renderer."""

import random
from collections import Counter
from copy import deepcopy
from datetime import datetime, timezone
from uuid import uuid4

import networkx as nx

from .population import generate_population, stance_label, validate_profile
from .replay import apply_event, release_arguments
from .report import build_report

RULESET_VERSION = "0.2.0"
K = 40
ROUNDS = 5


def social_graph(agent_ids: list[str], rng: random.Random) -> nx.DiGraph:
    """Edge i → j menyimpan kepercayaan i (pendengar) kepada j (pembicara)."""
    graph = nx.DiGraph()
    order = agent_ids.copy()
    rng.shuffle(order)
    for index, listener in enumerate(order):
        # Satu siklus melalui seluruh populasi memastikan graf terhubung kuat.
        neighbor = order[(index + 1) % len(order)]
        peers = [agent for agent in order if agent not in (listener, neighbor)]
        for speaker in [neighbor, *rng.sample(peers, rng.randint(2, 5))]:
            graph.add_edge(
                listener, speaker,
                relation_type=rng.choice(("friend", "colleague", "neighbor", "same_group")),
                trust=round(rng.uniform(0.25, 1), 3),
                influence_weight=round(rng.random(), 3),
                interaction_likelihood=round(rng.uniform(0.25, 1), 3),
            )
    return graph


def relevance(state: dict, argument: dict) -> float:
    topics = argument["interests"]
    return sum(state["interests"][topic] for topic in topics) / len(topics)


def influence(speaker: dict, listener: dict, argument: dict, trust: float) -> tuple[int, dict]:
    strength = argument["strength"]
    direction = argument["direction"]
    relationship = trust * speaker["influence_strength"]
    receptivity = listener["persuadability"] * (1 - listener["confidence"])
    interest = relevance(listener, argument)
    raw_delta = K * direction * strength * relationship * receptivity * interest
    before = listener["stance_score"]
    after = max(-100, min(100, round(before + raw_delta)))
    return after, {
        "k": K, "strength": strength, "direction": direction, "trust": trust,
        "influence_strength": speaker["influence_strength"],
        "persuadability": listener["persuadability"], "confidence": listener["confidence"],
        "relevance": interest, "raw_delta": raw_delta, "applied_delta": after - before,
    }


def schedule_slot(graph, states, arguments, used, participation, rng):
    """Pilih diskusi yang legal; prioritaskan eksposur baru dan pemerataan giliran."""
    candidates = []
    for listener, speaker, edge in graph.edges(data=True):
        options = [
            argument_id for argument_id in states[speaker]["known_information"]
            if argument_id in arguments and (speaker, listener, argument_id) not in used
        ]
        if not options:
            continue

        def preference(argument_id):
            return (
                argument_id not in states[listener]["known_information"],
                relevance(states[speaker], arguments[argument_id]),
            )

        choice = max(options, key=preference)
        priority = (
            choice not in states[listener]["known_information"],
            -max(participation[speaker], participation[listener]),
            rng.random() * edge["interaction_likelihood"],
        )
        candidates.append((priority, speaker, listener, choice))

    occupied = set()
    for _, speaker, listener, argument_id in sorted(candidates, reverse=True):
        if speaker not in occupied and listener not in occupied:
            occupied.update((speaker, listener))
            yield speaker, listener, argument_id


class _Run:
    def __init__(self, profile: dict, seed: int):
        self.run_id = f"run_{uuid4().hex}"
        self.profile = profile
        self.rng = random.Random(seed)
        self.cast, self.states = generate_population(profile, self.rng)
        self.graph = social_graph(list(self.states), self.rng)
        self.arguments = {a["argument_id"]: a for a in profile["arguments"]}
        self.styles = {agent["agent_id"]: agent["speech_style"] for agent in self.cast}
        self.used = set()
        self.participation = Counter()
        self.first_exposure = {}
        self.recipients = []
        self.announcement_id = None
        self.events = []
        self.snapshots = []

    def record(self, round_no, kind, *, actors=(), targets=(), zone=None, payload, causes=(), patch=None):
        sequence = len(self.events) + 1
        event = {
            "schema_version": "1.1", "event_id": f"evt_{sequence:04d}",
            "run_id": self.run_id, "sequence_no": sequence, "round": round_no, "type": kind,
            "actor_ids": list(actors), "target_ids": list(targets), "zone_id": zone,
            "cause_event_ids": list(causes), "payload": payload, "state_patch": patch or {},
            "created_at": datetime.now(timezone.utc).isoformat(),
        }
        apply_event(self.states, event)
        self.events.append(event)
        return event["event_id"]

    def snapshot(self, round_no):
        self.snapshots.append({
            "run_id": self.run_id, "round": round_no, "through_sequence_no": len(self.events),
            "agents_state": deepcopy(self.states),
        })

    def announce(self):
        self.recipients = self.rng.sample(list(self.states), k=len(self.states) // 3)
        self.announcement_id = self.record(
            1, "ANNOUNCEMENT", targets=self.recipients, zone="center",
            payload={"text": self.profile["announcement"], "argument_id": "arg_announcement"},
        )

    def discuss(self, round_no, slot, speaker, listener, argument_id):
        argument = self.arguments[argument_id]
        edge = self.graph[listener][speaker]
        listener_state = self.states[listener]
        before = listener_state["stance_score"]
        after, factors = influence(self.states[speaker], listener_state, argument, edge["trust"])
        meeting = {"actors": [speaker], "targets": [listener], "zone": listener_state["zone_id"]}
        prefix = "Menurut saya, " if self.styles[speaker] == "formal" else "Menurut gue, "
        summary = argument["summary"]
        causes = [self.announcement_id] if speaker in self.recipients else []
        exposure = self.first_exposure.get((speaker, argument_id))
        if exposure:
            causes.append(exposure)
            origin = {"event_id": exposure}
        else:
            origin = {"role_id": self.states[speaker]["role_id"], "release_round": argument["release_round"]}

        is_new = argument_id not in listener_state["known_information"]
        discussion = self.record(
            round_no, "DISCUSSION", **meeting, causes=causes,
            payload={
                "argument_id": argument_id, "argument_origin": origin,
                "dialogue": prefix + summary[:1].lower() + summary[1:],
                "dialogue_source": "fallback", "slot": slot,
                "edge": {"source_agent_id": listener, "target_agent_id": speaker, **edge},
                "influence_factors": factors,
            },
        )
        if is_new:
            self.first_exposure[listener, argument_id] = discussion
        if after != before:
            self.record(
                round_no, "STANCE_CHANGE", **meeting, causes=[discussion],
                payload={
                    "argument_id": argument_id, "influence_factors": factors,
                    "reason_code": "NEW_ARGUMENT" if is_new else "KNOWN_ARGUMENT_NEW_SOURCE",
                },
                patch={listener: {
                    "stance_before": before, "stance_after": after,
                    "label_before": stance_label(before), "label_after": stance_label(after),
                }},
            )
        self.record(
            round_no, "LLM_FALLBACK", causes=[discussion],
            payload={"reason": "OFFLINE_MODE", "related_event_id": discussion},
        )
        self.used.add((speaker, listener, argument_id))
        self.participation.update((speaker, listener))

    def run_round(self, round_no):
        release_arguments(self.profile, self.states, round_no)
        remaining = self.rng.randint(10, 20)
        slot = 0
        while remaining:
            slot += 1
            pairs = list(schedule_slot(
                self.graph, self.states, self.arguments, self.used, self.participation, self.rng,
            ))[:remaining]
            if not pairs:
                break
            for speaker, listener, argument_id in pairs:
                self.discuss(round_no, slot, speaker, listener, argument_id)
            remaining -= len(pairs)
        self.snapshot(round_no)


def simulate(profile: dict, seed: int = 42) -> dict:
    """Hitung satu run dari profil. Semua keputusan sosial memakai PRNG lokal."""
    if type(seed) is not int:
        raise ValueError("Seed harus berupa bilangan bulat.")
    profile, corrections = validate_profile(profile)
    run = _Run(profile, seed)
    run.snapshot(0)
    run.announce()
    for round_no in range(1, ROUNDS + 1):
        run.run_round(round_no)

    metrics, report = build_report(profile, seed, RULESET_VERSION, run.snapshots, run.events)
    edges = [
        {"source_agent_id": i, "target_agent_id": j, **edge}
        for i, j, edge in run.graph.edges(data=True)
    ]
    return {
        "run_id": run.run_id, "status": "completed", "seed": seed,
        "schema_version": "1.1", "ruleset_version": RULESET_VERSION, "profile_version": "1.0",
        "population_version": "1.0", "coefficients": {"k": K},
        "model_config": {"dialogue": "offline_template"}, "llm_call_count": 0,
        "llm_fallback_count": sum(e["type"] == "LLM_FALLBACK" for e in run.events),
        "profile": profile, "profile_corrections": corrections, "agents": run.cast,
        "edges": edges, "events": run.events, "snapshots": run.snapshots,
        "metrics": metrics, "report": report,
    }

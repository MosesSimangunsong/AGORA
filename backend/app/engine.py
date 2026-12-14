"""Engine AGORA untuk satu profil terkunci. Waktu tontonan diatur oleh renderer."""

import random
import zlib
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


# Pembuka kalimat cadangan. Pilihan memakai hash stabil, bukan PRNG engine,
# sehingga variasi dialog tidak menggeser jadwal atau skor.
OPENERS = {
    "formal": ("Menurut saya, ", "Sebagai {role}, saya melihat ", "Saya kira ", "Coba kita pertimbangkan: "),
    "informal": ("Menurut gue, ", "Sebagai {role}, gue ngerasa ", "Jujur ya, ", "Coba deh pikir, "),
}
MAX_DIALOGUE_CHARS = 280


def fallback_dialogue(speaker: dict, listener_id: str, argument: dict) -> str:
    """Kalimat cadangan dari ringkasan argumen dan gaya bicara pembicara."""
    openers = OPENERS[speaker["speech_style"]]
    key = f'{speaker["agent_id"]}|{listener_id}|{argument["argument_id"]}'
    opener = openers[zlib.crc32(key.encode()) % len(openers)].format(role=speaker["role_label"].lower())
    summary = argument["summary"]
    return opener + summary[:1].lower() + summary[1:]


class _Run:
    def __init__(self, profile: dict, seed: int, write_dialogue=None):
        self.run_id = f"run_{uuid4().hex}"
        self.profile = profile
        self.rng = random.Random(seed)
        self.cast, self.states = generate_population(profile, self.rng)
        self.graph = social_graph(list(self.states), self.rng)
        self.arguments = {a["argument_id"]: a for a in profile["arguments"]}
        self.agents = {agent["agent_id"]: agent for agent in self.cast}
        self.write_dialogue = write_dialogue
        self.llm_calls = 0
        self.used = set()
        self.participation = Counter()
        self.first_exposure = {}
        self.recipients = []
        self.announcement_id = None
        self.events = []
        self.snapshots = []
        self.sent = 0

    def drain(self):
        """Event yang dicatat sejak pemanggilan sebelumnya, untuk dialirkan live."""
        fresh = self.events[self.sent:]
        self.sent = len(self.events)
        return fresh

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

    def dialogue(self, round_no, speaker, listener, argument):
        """Kalimat dari penulis dialog jika tersedia, selain itu kalimat cadangan.

        Penulis hanya menerima salinan konteks dan argumen yang sudah diketahui pembicara,
        jadi ia tidak bisa mengubah state atau membocorkan argumen lain.
        """
        fallback = fallback_dialogue(self.agents[speaker], listener, argument)
        if self.write_dialogue is None:
            return fallback, "OFFLINE_MODE"
        known = self.states[speaker]["known_information"]
        context = deepcopy({
            "round": round_no,
            "main_question": self.profile["main_question"],
            "speaker": self.agents[speaker],
            "listener": self.agents[listener],
            "argument": argument,
            "known_arguments": [self.arguments[a] for a in known if a in self.arguments],
            "fallback": fallback,
        })
        try:
            text = self.write_dialogue(context)
        except Exception:  # Penulis dialog eksternal tidak boleh menggagalkan run.
            return fallback, "WRITER_ERROR"
        if text is None:
            return fallback, "WRITER_SKIPPED"
        text = str(text).strip()
        if not text or len(text) > MAX_DIALOGUE_CHARS:
            return fallback, "WRITER_INVALID"
        self.llm_calls += 1
        return text, None

    def discuss(self, round_no, slot, speaker, listener, argument_id):
        argument = self.arguments[argument_id]
        edge = self.graph[listener][speaker]
        listener_state = self.states[listener]
        before = listener_state["stance_score"]
        after, factors = influence(self.states[speaker], listener_state, argument, edge["trust"])
        meeting = {"actors": [speaker], "targets": [listener], "zone": listener_state["zone_id"]}
        text, fallback_reason = self.dialogue(round_no, speaker, listener, argument)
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
                "dialogue": text,
                "dialogue_source": "fallback" if fallback_reason else "llm", "slot": slot,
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
        if fallback_reason:
            self.record(
                round_no, "LLM_FALLBACK", causes=[discussion],
                payload={"reason": fallback_reason, "related_event_id": discussion},
            )
        self.used.add((speaker, listener, argument_id))
        self.participation.update((speaker, listener))

    def run_round(self, round_no):
        """Generator: berhenti sesudah setiap diskusi agar event bisa dikirim satu per satu."""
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
                yield
            remaining -= len(pairs)
        self.snapshot(round_no)

    def recording(self, corrections):
        metrics, report = build_report(self.profile, self.seed_value, RULESET_VERSION, self.snapshots, self.events)
        edges = [
            {"source_agent_id": i, "target_agent_id": j, **edge}
            for i, j, edge in self.graph.edges(data=True)
        ]
        return {
            "run_id": self.run_id, "status": "completed", "seed": self.seed_value,
            "schema_version": "1.1", "ruleset_version": RULESET_VERSION, "profile_version": "1.0",
            "population_version": "1.0", "coefficients": {"k": K},
            "model_config": {"dialogue": "writer" if self.write_dialogue else "offline_template"},
            "llm_call_count": self.llm_calls,
            "llm_fallback_count": sum(e["type"] == "LLM_FALLBACK" for e in self.events),
            "profile": self.profile, "profile_corrections": corrections, "agents": self.cast,
            "edges": edges, "events": self.events, "snapshots": self.snapshots,
            "metrics": metrics, "report": report,
        }


def iter_simulate(profile: dict, seed: int = 42, write_dialogue=None):
    """Hasilkan event satu per satu begitu dicatat, untuk SSE atau tontonan live.

    Generator ini mengembalikan rekaman lengkap sebagai nilai akhirnya
    (`StopIteration.value`, atau `recording = yield from iter_simulate(...)`).
    `write_dialogue(context) -> str | None` opsional menulis kalimat diskusi; ia tidak
    memengaruhi jadwal maupun skor. Gagal, kosong, atau terlalu panjang memakai kalimat
    cadangan dan dicatat sebagai `LLM_FALLBACK`.
    """
    if type(seed) is not int:
        raise ValueError("Seed harus berupa bilangan bulat.")
    profile, corrections = validate_profile(profile)
    run = _Run(profile, seed, write_dialogue)
    run.seed_value = seed
    run.snapshot(0)
    run.announce()
    yield from run.drain()
    for round_no in range(1, ROUNDS + 1):
        for _ in run.run_round(round_no):
            yield from run.drain()
    return run.recording(corrections)


def simulate(profile: dict, seed: int = 42, write_dialogue=None) -> dict:
    """Hitung satu run dari profil. Semua keputusan sosial memakai PRNG lokal."""
    stream = iter_simulate(profile, seed, write_dialogue)
    while True:
        try:
            next(stream)
        except StopIteration as finished:
            return finished.value


def casting(profile: dict, seed: int = 42) -> list[dict]:
    """Agen awal sebuah run (10-50, sesuai `population` profil), sama dengan `agents` di rekamannya.

    Dipakai stream live agar dunia 3D bisa disiapkan sebelum event pertama.
    Harus memakai PRNG dengan urutan yang sama seperti `_Run.__init__`.
    """
    profile, _ = validate_profile(profile)
    return generate_population(profile, random.Random(seed))[0]

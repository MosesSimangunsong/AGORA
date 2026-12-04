"""Engine agen (MVP): agen aktif memutuskan lewat LLM, Python memvalidasi, menjalankan, dan menghitung opini.

Satu ronde: rilis argumen -> snapshot -> pilih agen aktif -> OBSERVE + RECALL -> DECIDE (LLM, paralel)
-> ACT (validasi, event) -> opini Friedkin-Johnsen dari snapshot -> snapshot akhir ronde.
Populasi, graf, pengumuman, event, snapshot, dan laporan memakai kode engine aturan (`engine._Run`).
"""

from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy
from typing import Literal

from pydantic import BaseModel, Field, ValidationError

from .engine import _Run
from .population import ZONES, stance_label, validate_profile
from .replay import release_arguments

ROUNDS = 5
ACTIVE_PER_ROUND = 10  # 50 agen x 5 ronde: setiap agen rata-rata mendapat satu giliran memutuskan
SELF_WEIGHT = 1.0
DEFAULT_TRUST = 0.25  # pendengar yang tidak punya edge ke pembicara (kenalan satu arah)
MEMORY_IN_PROMPT = 5


class Decision(BaseModel):
    action: Literal["idle", "speak", "approach", "leave"]
    target_id: str | None = None
    speech: str = Field("", max_length=280)
    argument_id: str | None = None
    expressed_stance: Literal["support", "neutral", "oppose"] = "neutral"
    emotion: str = Field("tenang", max_length=30)
    reason_summary: str = Field("", max_length=300)


def friedkin_johnsen(now: float, start: float, heard: list[tuple[float, float]], stubbornness: float) -> float:
    """Opini baru di [-1, 1]. `heard` = [(opini pembicara, trust)] dari snapshot awal ronde.

    Adaptasi MVP: hanya pembicara yang benar-benar berbicara ke agen ini yang ikut, dan opini agen sendiri
    ikut dengan bobot SELF_WEIGHT sebelum normalisasi. Tanpa bobot diri, satu pembicara selalu berbobot 1
    sehingga trust tidak berpengaruh dan opini saat ini terbuang.
    """
    if not heard:
        return now
    total = SELF_WEIGHT + sum(trust for _, trust in heard)
    social = (SELF_WEIGHT * now + sum(opinion * trust for opinion, trust in heard)) / total
    return max(-1.0, min(1.0, stubbornness * start + (1 - stubbornness) * social))


class AgentRun(_Run):
    def __init__(self, profile: dict, seed: int, llm):
        super().__init__(profile, seed)
        self.llm = llm
        self.initial = {agent_id: state["stance_score"] for agent_id, state in self.states.items()}
        self.spoken_to = set()  # agen yang diajak bicara ronde lalu: diprioritaskan agar bisa membalas
        self.by_id = {}

    def record(self, *args, **kwargs):
        event_id = super().record(*args, **kwargs)
        self.by_id[event_id] = self.events[-1]
        return event_id

    def contacts(self, agent_id: str) -> list[str]:
        return sorted(set(self.graph.successors(agent_id)) | set(self.graph.predecessors(agent_id)))

    def pick_active(self) -> list[str]:
        order = sorted(self.states, key=lambda a: (a not in self.spoken_to, self.participation[a], self.rng.random()))
        active = order[:ACTIVE_PER_ROUND]
        self.participation.update(active)
        return active

    def recall(self, agent_id: str, state: dict) -> list[dict]:
        memories = []
        for memory in state["memories"][-MEMORY_IN_PROMPT:]:
            event = self.by_id[memory["source_event_id"]]
            entry = {"round": event["round"]}
            if event["type"] == "ANNOUNCEMENT":
                entry["text"] = f"Pengumuman: {event['payload']['text']}"
            elif event["type"] == "DISCUSSION":
                speaker, listener = event["actor_ids"][0], event["target_ids"][0]
                if speaker == agent_id:
                    entry["text"] = f"Kamu berkata kepada {self.agents[listener]['display_name']}: {event['payload']['dialogue']}"
                else:
                    entry.update(from_id=speaker, text=f"{self.agents[speaker]['display_name']} berkata kepadamu: {event['payload']['dialogue']}")
            else:
                entry["text"] = memory["summary"]
            memories.append(entry)
        return memories

    def observe(self, agent_id: str, snap: dict, round_no: int) -> dict:
        """Hanya yang boleh diketahui agen: dirinya, kenalannya (tanpa opini mereka), argumen yang ia tahu, memorinya."""
        me, state = self.agents[agent_id], snap[agent_id]
        return {
            "round": round_no, "total_rounds": ROUNDS,
            "main_question": self.profile["main_question"],
            "self": {
                "agent_id": agent_id, "name": me["display_name"], "role": me["role_label"],
                "speech_style": me["speech_style"], "opinion": round(state["stance_score"] / 100, 2),
                "stance": stance_label(state["stance_score"]), "emotion": state.get("emotion", "tenang"),
                "zone": state["zone_id"],
            },
            "contacts": [
                {"agent_id": c, "name": self.agents[c]["display_name"], "role": self.agents[c]["role_label"],
                 "zone": snap[c]["zone_id"]}
                for c in self.contacts(agent_id)
            ],
            "known_arguments": [
                {"argument_id": a, "summary": self.arguments[a]["summary"]}
                for a in state["known_information"] if a in self.arguments
            ],
            "memories": self.recall(agent_id, state),
        }

    def decide_all(self, contexts: dict) -> dict:
        """Satu panggilan LLM per agen aktif, paralel. Kegagalan dikembalikan sebagai Exception."""
        def call(context):
            try:
                return self.llm.decide(deepcopy(context))
            except Exception as error:  # noqa: BLE001 - dicatat sebagai LLM_ERROR, tidak menghentikan run
                return error

        with ThreadPoolExecutor(max_workers=max(1, len(contexts))) as pool:
            results = dict(zip(contexts, pool.map(call, contexts.values())))
        self.llm_calls += len(contexts)
        return results

    def act(self, round_no: int, agent_id: str, raw, snap: dict, heard: dict):
        if isinstance(raw, Exception):
            self.record(round_no, "LLM_ERROR", actors=[agent_id], payload={"reason": f"{type(raw).__name__}: {raw}"[:300]})
            return
        try:
            decision = Decision.model_validate(raw)
        except ValidationError as error:
            self.record(round_no, "LLM_ERROR", actors=[agent_id], payload={"reason": f"Format keputusan salah: {error.error_count()} kesalahan"})
            return

        problem = self.check(agent_id, decision, snap)
        if problem:
            self.record(round_no, "ACTION_REJECTED", actors=[agent_id],
                        payload={"reason": problem, "decision": decision.model_dump()})
            return

        target = decision.target_id
        common = {"emotion": decision.emotion, "reason_summary": decision.reason_summary,
                  "expressed_stance": decision.expressed_stance}
        if decision.action == "speak":
            trust = self.graph[target][agent_id]["trust"] if self.graph.has_edge(target, agent_id) else DEFAULT_TRUST
            event_id = self.record(
                round_no, "DISCUSSION", actors=[agent_id], targets=[target], zone=snap[target]["zone_id"],
                payload={"argument_id": decision.argument_id, "dialogue": decision.speech.strip(),
                         "dialogue_source": "llm", "edge": {"trust": trust}, **common},
            )
            heard.setdefault(target, []).append((agent_id, trust, event_id))
            return
        if decision.action == "approach":
            zone = snap[target]["zone_id"]
        elif decision.action == "leave":
            zone = self.rng.choice([z for z in ZONES if z != snap[agent_id]["zone_id"]])
        else:
            zone = snap[agent_id]["zone_id"]
        self.record(round_no, "AGENT_ACTION", actors=[agent_id], targets=[target] if decision.action == "approach" else [],
                    zone=zone, payload={"action": decision.action, **common})

    def check(self, agent_id: str, decision: Decision, snap: dict) -> str | None:
        """Alasan penolakan, atau None jika tindakan sah."""
        if decision.action in ("speak", "approach"):
            if decision.target_id not in self.contacts(agent_id):
                return f"Target {decision.target_id} bukan kenalan agen ini."
        if decision.action == "speak":
            if not decision.speech.strip():
                return "Tindakan speak tanpa ucapan."
            known = snap[agent_id]["known_information"]
            if decision.argument_id is not None and decision.argument_id not in known:
                return f"Argumen {decision.argument_id} belum diketahui agen ini."
        return None

    def update_opinions(self, round_no: int, snap: dict, heard: dict):
        for listener in sorted(heard):
            state = snap[listener]
            influences = [(snap[s]["stance_score"] / 100, trust) for s, trust, _ in heard[listener]]
            before = self.states[listener]["stance_score"]
            after = round(100 * friedkin_johnsen(state["stance_score"] / 100, self.initial[listener] / 100,
                                                 influences, state["confidence"]), 2)
            if after == before:
                continue
            self.record(
                round_no, "STANCE_CHANGE", actors=[s for s, _, _ in heard[listener]], targets=[listener],
                zone=self.states[listener]["zone_id"], causes=[e for _, _, e in heard[listener]],
                payload={"reason_code": "FRIEDKIN_JOHNSEN", "influence_factors": {
                    "stubbornness": state["confidence"], "self_weight": SELF_WEIGHT,
                    "initial_opinion": self.initial[listener] / 100, "current_opinion": state["stance_score"] / 100,
                    "influences": [{"agent_id": s, "opinion": snap[s]["stance_score"] / 100, "trust": t}
                                   for s, t, _ in heard[listener]],
                }},
                patch={listener: {"stance_before": before, "stance_after": after,
                                  "label_before": stance_label(before), "label_after": stance_label(after)}},
            )
        self.spoken_to = set(heard)

    def run_round(self, round_no: int):
        release_arguments(self.profile, self.states, round_no)
        snap = deepcopy(self.states)
        active = self.pick_active()
        yield {"status": f"Ronde {round_no}: {len(active)} agen sedang memutuskan..."}
        decisions = self.decide_all({a: self.observe(a, snap, round_no) for a in active})
        heard = {}
        for agent_id in active:
            self.act(round_no, agent_id, decisions[agent_id], snap, heard)
        self.update_opinions(round_no, snap, heard)
        self.snapshot(round_no)


def iter_agents(profile: dict, seed: int, llm):
    """Yield {"status": ...} atau event (schema 1.1) begitu dicatat; nilai akhir = rekaman lengkap."""
    profile, corrections = validate_profile(profile)
    run = AgentRun(profile, seed, llm)
    run.seed_value = seed
    run.snapshot(0)
    run.announce()
    yield from run.drain()
    for round_no in range(1, ROUNDS + 1):
        for status in run.run_round(round_no):
            yield status
        yield from run.drain()
    recording = run.recording(corrections)
    recording["model_config"] = {"engine": "agents", "llm": type(llm).__name__.lower()}
    recording["llm_error_count"] = sum(e["type"] in ("LLM_ERROR", "ACTION_REJECTED") for e in run.events)
    scores = [state["stance_score"] / 100 for state in run.states.values()]
    mean = sum(scores) / len(scores)
    recording["report"]["final_variance"] = round(sum((s - mean) ** 2 for s in scores) / len(scores), 4)
    return recording


def simulate_agents(profile: dict, seed: int, llm) -> dict:
    stream = iter_agents(profile, seed, llm)
    while True:
        try:
            next(stream)
        except StopIteration as finished:
            return finished.value

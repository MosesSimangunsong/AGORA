"""Engine agen (MVP): agen aktif memutuskan lewat LLM, Python memvalidasi, menjalankan, dan menghitung opini.

Satu ronde: rilis argumen -> snapshot -> pilih agen aktif (bergilir) -> OBSERVE + RECALL -> DECIDE (LLM, paralel)
-> ACT (validasi, event, sebar pesan) -> opini Friedkin-Johnsen dari snapshot -> snapshot akhir ronde.

Aturan interaksi (asumsi MVP, terdokumentasi):
- Jangkauan agen = kenalan di graf sosial + orang di zona yang sama saat awal ronde. Daftar ini diacak per agen
  per ronde (dengan seed) karena LLM cenderung memilih opsi teratas.
- Penerima ucapan = target langsung + maksimal OVERHEAR_MAX orang lain di zona yang sama (ikut mendengar).
  Pengaruh pendengar sambil lalu = trust x OVERHEAR_WEIGHT.
- Agen aktif dipilih bergilir: yang paling sedikit mendapat giliran lebih dulu; seri dipecah dengan
  mendahulukan agen yang baru diajak bicara (agar bisa membalas), lalu acak dengan seed.
Populasi, graf, pengumuman, event, snapshot, dan laporan memakai kode engine aturan (`engine._Run`).
"""

import random
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy
from typing import Literal

from pydantic import BaseModel, Field, ValidationError, field_validator

from .engine import _Run
from .personas import persona_for_prompt
from .population import ZONES, stance_label, validate_profile
from .replay import release_arguments
from .scene import place_of

ROUNDS = 5
ACTIVE_SHARE = 5  # seperlima agen aktif tiap ronde: dalam 5 ronde setiap agen rata-rata mendapat satu giliran
ACTIVE_MIN = 3
SELF_WEIGHT = 1.0
DEFAULT_TRUST = 0.25  # pendengar yang tidak punya edge ke pembicara (kenalan satu arah)
MEMORY_IN_PROMPT = 5
OVERHEAR_MAX = 3
OVERHEAR_WEIGHT = 0.5  # mendengar sambil lalu lebih lemah daripada diajak bicara langsung


class Decision(BaseModel):
    action: Literal["idle", "speak", "approach", "leave"]
    target_id: str | None = None
    speech: str = Field("", max_length=500)  # prompt meminta <= 200; batas keras ini hanya menolak ucapan yang kebablasan
    argument_id: str | None = None
    expressed_stance: Literal["support", "neutral", "oppose"] = "neutral"
    emotion: str = Field("tenang", max_length=30)
    reason_summary: str = Field("", max_length=300)

    @field_validator("target_id", "argument_id", mode="before")
    @classmethod
    def empty_is_none(cls, value):
        # Model kadang menulis null sebagai teks "null".
        return None if isinstance(value, str) and value.strip().lower() in ("", "null", "none") else value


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
        self.seed = seed
        self.spoken_to = set()  # agen yang diajak bicara ronde lalu: pemecah seri giliran agar bisa membalas
        self.by_id = {}
        self.shown = {}  # urutan pilihan target yang diperlihatkan ke tiap agen aktif ronde ini

    def record(self, *args, **kwargs):
        event_id = super().record(*args, **kwargs)
        self.by_id[event_id] = self.events[-1]
        return event_id

    def contacts(self, agent_id: str) -> list[str]:
        return sorted(set(self.graph.successors(agent_id)) | set(self.graph.predecessors(agent_id)))

    def reachable(self, agent_id: str, snap: dict, round_no: int) -> list[str]:
        """Kenalan + orang di zona yang sama, diacak (dengan seed) agar urutan tidak menentukan pilihan LLM."""
        zone = snap[agent_id]["zone_id"]
        near = {a for a, state in snap.items() if state["zone_id"] == zone and a != agent_id}
        options = sorted(set(self.contacts(agent_id)) | near)
        random.Random(f"{self.seed}:{round_no}:{agent_id}").shuffle(options)
        return options

    def trust(self, listener: str, speaker: str) -> float:
        """Kepercayaan pendengar kepada pembicara: edge graf (atau DEFAULT_TRUST) x pengaruh persona pembicara, maks 1."""
        base = self.graph[listener][speaker]["trust"] if self.graph.has_edge(listener, speaker) else DEFAULT_TRUST
        return round(min(1.0, base * self.states[speaker].get("trust_factor", 1.0)), 4)

    def pick_active(self) -> list[str]:
        # Keaktifan persona membagi antrean: (giliran + 1) / bobot. Tanpa persona bobotnya 1, urutannya sama seperti dulu.
        order = sorted(self.states, key=lambda a: ((self.participation[a] + 1) / self.states[a].get("talk_weight", 1.0),
                                                   a not in self.spoken_to, self.rng.random()))
        active = order[:max(ACTIVE_MIN, -(-len(self.states) // ACTIVE_SHARE))]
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
                said, to = event["payload"]["dialogue"], self.agents[listener]["display_name"]
                if speaker == agent_id:
                    entry["text"] = f"Kamu berkata kepada {to}: {said}"
                elif listener == agent_id:
                    entry.update(from_id=speaker, text=f"{self.agents[speaker]['display_name']} berkata kepadamu: {said}")
                else:
                    entry.update(from_id=speaker, text=f"Kamu mendengar {self.agents[speaker]['display_name']} berkata kepada {to}: {said}")
            else:
                entry["text"] = memory["summary"]
            memories.append(entry)
        return memories

    def observe(self, agent_id: str, snap: dict, round_no: int) -> dict:
        """Hanya yang boleh diketahui agen: dirinya, orang dalam jangkauannya (tanpa opini mereka), argumen yang ia tahu, memorinya."""
        me, state = self.agents[agent_id], snap[agent_id]
        contacts = set(self.contacts(agent_id))
        memories = self.recall(agent_id, state)
        talked = {m["from_id"] for m in memories if "from_id" in m}
        self.shown[agent_id] = self.reachable(agent_id, snap, round_no)
        return {
            "round": round_no, "total_rounds": ROUNDS,
            "main_question": self.profile["main_question"],
            "self": {
                "agent_id": agent_id, "name": me["display_name"], "role": me["role_label"],
                "speech_style": me["speech_style"], "opinion": round(state["stance_score"] / 100, 2),
                "stance": stance_label(state["stance_score"]), "emotion": state.get("emotion", "tenang"),
                "zone": state["zone_id"], **place_of(self.profile, state["zone_id"]),
                **({"persona": persona_for_prompt(me["persona"])} if "persona" in me else {}),
            },
            "contacts": [  # urutan acak: bukan peringkat
                {"agent_id": c, "name": self.agents[c]["display_name"], "role": self.agents[c]["role_label"],
                 "zone": snap[c]["zone_id"], "relation": "kenalan" if c in contacts else "orang di dekatmu",
                 "your_trust": round(self.trust(agent_id, c), 2), "spoke_to_you": c in talked}
                for c in self.shown[agent_id]
            ],
            "known_arguments": [
                {"argument_id": a, "summary": self.arguments[a]["summary"]}
                for a in state["known_information"] if a in self.arguments
            ],
            "memories": memories,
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
            self.record(round_no, "LLM_ERROR", actors=[agent_id], payload={"reason": "Format keputusan salah: " + "; ".join(
                f"{'.'.join(map(str, e['loc']))}: {e['msg']}" for e in error.errors())[:280]})
            return

        problem = self.check(agent_id, decision, snap)
        if problem:
            self.record(round_no, "ACTION_REJECTED", actors=[agent_id],
                        payload={"reason": problem, "decision": decision.model_dump(), **self.choice_audit(agent_id, decision)})
            return

        target = decision.target_id
        common = {"emotion": decision.emotion, "reason_summary": decision.reason_summary,
                  "expressed_stance": decision.expressed_stance, **self.choice_audit(agent_id, decision)}
        if decision.action == "speak":
            zone = snap[target]["zone_id"]
            nearby = sorted(a for a, state in snap.items() if state["zone_id"] == zone and a not in (agent_id, target))
            overheard = sorted(self.rng.sample(nearby, min(OVERHEAR_MAX, len(nearby))))
            trust = self.trust(target, agent_id)
            event_id = self.record(
                round_no, "DISCUSSION", actors=[agent_id], targets=[target], zone=zone,
                payload={"argument_id": decision.argument_id, "dialogue": decision.speech.strip(),
                         "dialogue_source": "llm", "edge": {"trust": trust}, "overheard_by": overheard,
                         "internal_stance": stance_label(snap[agent_id]["stance_score"]), **common},
            )
            heard.setdefault(target, []).append((agent_id, trust, event_id, "direct"))
            for other in overheard:
                heard.setdefault(other, []).append((agent_id, self.trust(other, agent_id) * OVERHEAR_WEIGHT, event_id, "overheard"))
            return
        if decision.action == "approach":
            zone = snap[target]["zone_id"]
        elif decision.action == "leave":
            zone = self.rng.choice([z for z in ZONES if z != snap[agent_id]["zone_id"]])
        else:
            zone = snap[agent_id]["zone_id"]
        self.record(round_no, "AGENT_ACTION", actors=[agent_id], targets=[target] if decision.action == "approach" else [],
                    zone=zone, payload={"action": decision.action, **common})

    def choice_audit(self, agent_id: str, decision: Decision) -> dict:
        """Posisi target di daftar yang diperlihatkan, untuk mendeteksi bias urutan LLM."""
        shown = self.shown.get(agent_id, [])
        rank = shown.index(decision.target_id) if decision.target_id in shown else None
        return {"target_rank": rank, "options_shown": len(shown)}

    def check(self, agent_id: str, decision: Decision, snap: dict) -> str | None:
        """Alasan penolakan, atau None jika tindakan sah."""
        if decision.action in ("speak", "approach"):
            if decision.target_id not in self.shown.get(agent_id, ()):
                return f"Target {decision.target_id} bukan kenalan atau orang di dekat agen ini."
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
            influences = [(snap[s]["stance_score"] / 100, trust) for s, trust, _, _ in heard[listener]]
            before = self.states[listener]["stance_score"]
            after = round(100 * friedkin_johnsen(state["stance_score"] / 100, self.initial[listener] / 100,
                                                 influences, state["confidence"]), 2)
            if after == before:
                continue
            self.record(
                round_no, "STANCE_CHANGE", actors=[s for s, _, _, _ in heard[listener]], targets=[listener],
                zone=self.states[listener]["zone_id"], causes=[e for _, _, e, _ in heard[listener]],
                payload={"reason_code": "FRIEDKIN_JOHNSEN", "influence_factors": {
                    "stubbornness": state["confidence"], "self_weight": SELF_WEIGHT,
                    "initial_opinion": self.initial[listener] / 100, "current_opinion": state["stance_score"] / 100,
                    "influences": [{"agent_id": s, "opinion": snap[s]["stance_score"] / 100, "trust": round(t, 4),
                                    "influence_factor": snap[s].get("trust_factor", 1.0), "channel": c}
                                   for s, t, _, c in heard[listener]],
                }},
                patch={listener: {"stance_before": before, "stance_after": after,
                                  "label_before": stance_label(before), "label_after": stance_label(after)}},
            )
        self.spoken_to = {listener for listener, items in heard.items() if any(c == "direct" for *_, c in items)}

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
    recording["model_config"] = {"engine": "agents", "llm": llm.name}
    recording["llm_error_count"] = sum(e["type"] in ("LLM_ERROR", "ACTION_REJECTED") for e in run.events)
    report = recording["report"]
    scores = [state["stance_score"] / 100 for state in run.states.values()]
    mean = sum(scores) / len(scores)
    report["final_variance"] = round(sum((s - mean) ** 2 for s in scores) / len(scores), 4)
    report["average_by_round"] = [round(m["average_stance"] / 100, 3) for m in recording["metrics"]]
    report["opinion_changes"] = sorted((
        {"agent_id": a, "name": run.agents[a]["display_name"], "role": run.agents[a]["role_label"],
         "before": round(run.initial[a] / 100, 3), "after": round(run.states[a]["stance_score"] / 100, 3),
         "label_before": stance_label(run.initial[a]), "label_after": stance_label(run.states[a]["stance_score"])}
        for a in run.states if run.states[a]["stance_score"] != run.initial[a]
    ), key=lambda c: (c["label_before"] == c["label_after"], -abs(c["after"] - c["before"])))
    report["group_switches"] = sum(c["label_before"] != c["label_after"] for c in report["opinion_changes"])
    for point in report["turning_points"]:
        # Pendengar langsung atau hanya ikut mendengar ucapan yang ditujukan ke orang lain.
        cause = run.by_id[point["cause_event_ids"][0]]
        point["addressed_id"] = cause["target_ids"][0]
        point["channel"] = "direct" if point["agent_id"] == point["addressed_id"] else "overheard"
    report["action_counts"] = action_counts(run.events)
    report["audit"] = audit(run.events, len(run.states))
    return recording


def audit(events: list[dict], population: int) -> dict:
    """Pemeriksaan kewajaran run dari event log; `warnings` kosong berarti tidak ada pola janggal."""
    decided = [e for e in events if e["type"] in ("DISCUSSION", "AGENT_ACTION", "ACTION_REJECTED", "LLM_ERROR")]
    targeted = [e["payload"] for e in decided if e["payload"].get("target_rank") is not None]
    talks = [e for e in events if e["type"] == "DISCUSSION"]
    reached = {a for e in talks for a in e["target_ids"] + e["payload"].get("overheard_by", [])}
    pairs = Counter(tuple(sorted((e["actor_ids"][0], e["target_ids"][0]))) for e in talks)
    idle = sum(e["type"] == "AGENT_ACTION" and e["payload"]["action"] == "idle" for e in decided)
    invalid = sum(e["type"] in ("ACTION_REJECTED", "LLM_ERROR") for e in decided)
    stated = [e["payload"] for e in talks if "internal_stance" in e["payload"]]
    result = {
        "decisions": len(decided),
        "reach": round(len(reached) / population, 3),
        "direct_listeners": len({e["target_ids"][0] for e in talks}),
        "first_option_rate": round(sum(p["target_rank"] == 0 for p in targeted) / len(targeted), 3) if targeted else None,
        "first_option_expected": round(sum(1 / p["options_shown"] for p in targeted) / len(targeted), 3) if targeted else None,
        "top_pair_share": round(max(pairs.values()) / len(talks), 3) if talks else 0,
        "idle_rate": round(idle / len(decided), 3) if decided else 0,
        "invalid_rate": round(invalid / len(decided), 3) if decided else 0,
        # Bukan kesalahan: spec memisahkan opini internal dari sikap yang diucapkan. Dicatat agar bisa dibaca.
        "stance_mismatch_rate": round(sum(p["expressed_stance"] != p["internal_stance"] for p in stated) / len(stated), 3) if stated else 0,
    }
    warnings = []
    if result["first_option_rate"] is not None and len(targeted) >= 5 and result["first_option_rate"] > max(0.4, 3 * result["first_option_expected"]):
        warnings.append("AI cenderung memilih orang teratas di daftar, bukan berdasarkan alasan.")
    if result["reach"] < 0.5:
        warnings.append("Kurang dari separuh agen pernah menerima pesan; perubahan opini terbatas pada sedikit orang.")
    if len(talks) >= 5 and result["top_pair_share"] > 0.25:
        warnings.append("Percakapan menumpuk pada satu pasangan agen.")
    if result["idle_rate"] > 0.6:
        warnings.append("Lebih dari 60% keputusan adalah diam.")
    if result["invalid_rate"] > 0.1:
        warnings.append("Lebih dari 10% keputusan AI gagal atau ditolak engine.")
    result["warnings"] = warnings
    return result


def action_counts(events: list[dict]) -> dict:
    """Ringkasan tindakan dari event log; `replies` = ucapan kepada orang yang sebelumnya berbicara kepadanya."""
    counts = dict.fromkeys(("speak", "replies", "approach", "leave", "idle", "rejected", "errors"), 0)
    spoke_to = set()
    for event in events:
        kind = event["type"]
        if kind == "DISCUSSION":
            speaker, listener = event["actor_ids"][0], event["target_ids"][0]
            counts["speak"] += 1
            counts["replies"] += (listener, speaker) in spoke_to
            spoke_to.add((speaker, listener))
        elif kind == "AGENT_ACTION":
            counts[event["payload"]["action"]] += 1
        elif kind == "ACTION_REJECTED":
            counts["rejected"] += 1
        elif kind == "LLM_ERROR":
            counts["errors"] += 1
    return counts


def simulate_agents(profile: dict, seed: int, llm) -> dict:
    stream = iter_agents(profile, seed, llm)
    while True:
        try:
            next(stream)
        except StopIteration as finished:
            return finished.value

"""Bandingkan 2-3 run berdampingan: sebaran sikap, rata-rata opini per ronde, dan sikap tiap orang.

Run lanjutan di proyek (atau yang memakai orang dan tempat dari proyek lain) berisi orang yang sama, jadi sikap tiap
orang bisa dibandingkan langsung antar skenario. Orang dicocokkan lewat namanya; orang yang tidak ada di semua run
tidak masuk tabel per orang.
"""

import json
from collections import defaultdict
from pathlib import Path

from . import history
from .population import stance_label
from .scene import place_name

MIN_RUNS, MAX_RUNS = 2, 3
TOP_INFLUENCERS = 2


def _load(run_id: int, path: Path) -> dict:
    db = history.connect(path)
    row = db.execute("SELECT id, created_at, prompt, status, setup, recording FROM runs WHERE id = ?", (run_id,)).fetchone()
    db.close()
    if row is None:
        raise LookupError(f"Run {run_id} tidak ditemukan.")
    run_id, created_at, prompt, status, setup, recording = row
    if not recording:
        raise ValueError(f"Run {run_id} belum selesai, jadi belum bisa dibandingkan.")
    return {"id": run_id, "created_at": created_at, "prompt": prompt, "status": status,
            "setup": json.loads(setup), "recording": json.loads(recording)}


def _people(run: dict) -> dict[str, dict]:
    """Sikap awal dan akhir tiap orang di satu run, hal yang dipedulikannya, dan siapa yang paling memengaruhinya."""
    setup, recording = run["setup"], run["recording"]
    final_state = recording["snapshots"][-1]["agents_state"]
    worries = {p["name"]: p.get("worry") for p in setup["profile"].get("personas", [])}
    names = {a["agent_id"]: a["display_name"] for a in setup["agents"]}
    # Bobot pengaruh tiap pembicara pada tiap pendengar: jumlah kepercayaan x faktor pengaruh di semua perubahan opini.
    weight: dict[str, dict[str, float]] = defaultdict(lambda: defaultdict(float))
    heard: dict[str, dict[str, int]] = defaultdict(lambda: defaultdict(int))
    for event in recording["events"]:
        if event["type"] != "STANCE_CHANGE":
            continue
        influences = event["payload"].get("influence_factors", {}).get("influences", [])
        for listener in event.get("state_patch", {}):
            for item in influences:
                weight[listener][item["agent_id"]] += item.get("trust", 0) * item.get("influence_factor", 1)
                heard[listener][item["agent_id"]] += 1
    people = {}
    for agent in setup["agents"]:
        agent_id, name = agent["agent_id"], agent["display_name"]
        start, end = agent["stance_score"], round(final_state[agent_id]["stance_score"], 2)
        top = sorted(weight[agent_id].items(), key=lambda kv: -kv[1])[:TOP_INFLUENCERS]
        people[name] = {
            "role": agent["role_label"], "start": start, "end": end,
            "label_start": stance_label(start), "label_end": stance_label(end), "worry": worries.get(name),
            "influencers": [{"name": names.get(other, other), "times": heard[agent_id][other]} for other, _ in top],
        }
    return people


def build_compare(run_ids: list[int], path: Path = history.DB_PATH) -> dict:
    """Data perbandingan. LookupError: run tidak ada; ValueError: jumlah run salah atau run belum selesai."""
    run_ids = list(dict.fromkeys(run_ids))
    if not MIN_RUNS <= len(run_ids) <= MAX_RUNS:
        raise ValueError(f"Pilih {MIN_RUNS} sampai {MAX_RUNS} skenario yang berbeda.")
    runs = [_load(run_id, path) for run_id in run_ids]
    people_by_run = [_people(run) for run in runs]
    shared = [name for name in people_by_run[0] if all(name in people for people in people_by_run[1:])]
    columns = []
    for run in runs:
        profile, report = run["setup"]["profile"], run["recording"]["report"]
        columns.append({
            "id": run["id"], "created_at": run["created_at"], "prompt": run["prompt"],
            "main_question": profile.get("main_question"), "place": place_name(profile),
            "population": len(run["setup"]["agents"]),
            "initial_distribution": report["initial_distribution"], "final_distribution": report["final_distribution"],
            "average_by_round": report["average_by_round"], "group_switches": report.get("group_switches", 0),
            "roles": [{"label": role["label"], "impact": role["impact"]} for role in profile["roles"]],
        })
    people = []
    for name in shared:
        per_run = [people_by_run[i][name] for i in range(len(runs))]
        people.append({"name": name, "role": per_run[0]["role"], "runs": per_run,
                       "differs": len({p["label_end"] for p in per_run}) > 1})
    return {
        "runs": columns, "people": people,
        "same_people": all(set(p) == set(people_by_run[0]) for p in people_by_run[1:]),
        "differing": sum(p["differs"] for p in people),
    }


def facts_for_ai(comparison: dict) -> dict:
    """Angka yang boleh disebut AI saat menjelaskan perbedaannya (dicek lagi dengan unsupported_numbers)."""
    return {
        "skenario": [{"nomor": i + 1, "pertanyaan": run["main_question"], "prompt": run["prompt"],
                      "sebaran_awal": run["initial_distribution"], "sebaran_akhir": run["final_distribution"],
                      "rata_rata_opini_awal": run["average_by_round"][0], "rata_rata_opini_akhir": run["average_by_round"][-1],
                      "pindah_kelompok": run["group_switches"],
                      "sikap_kelompok": run["roles"]} for i, run in enumerate(comparison["runs"])],
        "orang_sama": comparison["same_people"],
        "jumlah_orang_beda_sikap_akhir": comparison["differing"],
        "orang_beda_sikap_akhir": [{"nama": p["name"], "peran": p["role"],
                                    "sikap_akhir": [r["label_end"] for r in p["runs"]]}
                                   for p in comparison["people"] if p["differs"]][:8],
    }

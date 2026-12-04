"""Jalankan dari root repo dengan python -m backend.app.demo --help."""

import argparse
import json
from pathlib import Path
from tempfile import NamedTemporaryFile

from .engine import simulate
from .explain import agent_history

DEFAULT_PROFILE = Path(__file__).resolve().parents[1] / "examples" / "campus-motor.json"
INDONESIAN_LABELS = {"support": "setuju", "neutral": "netral", "oppose": "menolak"}


def save_recording(recording: dict, output: Path) -> None:
    """Ganti rekaman lama hanya sesudah file baru selesai ditulis."""
    output.parent.mkdir(parents=True, exist_ok=True)
    temporary = NamedTemporaryFile(
        dir=output.parent, mode="w", encoding="utf-8", newline="\n", delete=False
    )
    temporary_path = Path(temporary.name)
    try:
        with temporary:
            json.dump(recording, temporary, ensure_ascii=False, indent=2, allow_nan=False)
            temporary.write("\n")
        temporary_path.replace(output)
    finally:
        temporary_path.unlink(missing_ok=True)


def print_run(recording: dict) -> None:
    report = recording["report"]
    print(report["main_question"])
    print(
        f'{len(recording["agents"])} agen sintetis | Seed {report["seed"]} '
        f'| Ruleset {report["ruleset_version"]}\n'
    )
    print("Ronde  Setuju  Netral  Menolak  Diskusi  Skor berubah  Pindah kategori")
    for row in recording["metrics"]:
        counts = row["distribution"]
        print(
            f'{row["round"]:>5}  {counts["support"]:>6}  {counts["neutral"]:>6}  '
            f'{counts["oppose"]:>7}  {row["interaction_count"]:>7}  '
            f'{row["stance_update_count"]:>12}  {row["stance_switch_count"]:>15}'
        )
    print("\nDistribusi akhir (perubahan jumlah agen sejak ronde 0)")
    for label, name in INDONESIAN_LABELS.items():
        count = report["final_distribution"][label]
        percent = report["final_percentages"][label]
        difference = report["distribution_change"][label]
        print(f"{name.capitalize()}: {count} agen, {percent:g}% ({difference:+d})")

    names = {agent["agent_id"]: agent["display_name"] for agent in recording["agents"]}
    print("\nJejak perubahan sikap")
    for point in report["turning_points"]:
        speaker, listener = names[point["speaker_id"]], names[point["agent_id"]]
        before = INDONESIAN_LABELS[point["label_before"]]
        after = INDONESIAN_LABELS[point["label_after"]]
        print(
            f'Ronde {point["round"]}  {speaker} kepada {listener}: "{point["dialogue"]}"\n'
            f'  {listener}: {point["stance_before"]} ({before}) -> '
            f'{point["stance_after"]} ({after}). '
            f'{point["cause_event_ids"][0]} -> {point["event_id"]}'
        )
    if not report["turning_points"]:
        print("Seluruh agen mempertahankan skor awal selama simulasi.")
    if report["assumptions"]:
        print("\nAsumsi profil")
        for assumption in report["assumptions"]:
            print(f"- {assumption}")
    print(f'\n{report["synthetic_warning"]}')


def print_dialogues(recording: dict) -> None:
    agents = {agent["agent_id"]: agent for agent in recording["agents"]}
    changes = {e["cause_event_ids"][0]: e for e in recording["events"] if e["type"] == "STANCE_CHANGE"}
    print("\nSeluruh percakapan")
    for event in recording["events"]:
        if event["type"] != "DISCUSSION":
            continue
        speaker, listener = (agents[event[key][0]] for key in ("actor_ids", "target_ids"))
        line = (f'R{event["round"]} {event["event_id"]}  {speaker["display_name"]} ({speaker["role_label"]}) '
                f'-> {listener["display_name"]} ({listener["role_label"]}): "{event["payload"]["dialogue"]}"')
        change = changes.get(event["event_id"])
        if change:
            patch = change["state_patch"][event["target_ids"][0]]
            line += f'  [{patch["stance_before"]} -> {patch["stance_after"]}]'
        print(line)


def print_agent(recording: dict, query: str) -> None:
    match = next((a for a in recording["agents"]
                  if query in (a["agent_id"], a["display_name"])), None)
    if match is None:
        raise ValueError(f"Agen '{query}' tidak ditemukan. Pakai agent_id atau nama tampilan.")
    history = agent_history(recording, match["agent_id"])
    agent = history["agent"]
    print(f'\nRiwayat {agent["display_name"]} ({agent["role_label"]}, {agent["agent_id"]})')
    print("Skor per ronde: " + ", ".join(
        f'R{row["round"]} {row["stance_score"]} ({INDONESIAN_LABELS[row["stance_label"]]})'
        for row in history["stance_by_round"]))
    for item in history["conversations"]:
        arrow = "->" if item["role"] == "speaker" else "<-"
        print(f'R{item["round"]} {item["event_id"]}  {arrow} {item["with"]["display_name"]}: "{item["dialogue"]}"')
    for change in history["stance_changes"]:
        factors = change["influence_factors"]
        detail = change["stance_change"]
        print(f'Berubah {detail["stance_before"]} -> {detail["stance_after"]} karena '
              f'{change["speaker"]["display_name"]} ({change["discussion_event_id"]}): '
              f'trust {factors["trust"]}, kekuatan {factors["strength"]}, relevansi {round(factors["relevance"], 2)}')


def main() -> None:
    parser = argparse.ArgumentParser(description="Demo engine Python AGORA dari profil skenario.")
    parser.add_argument("--profile", type=Path, default=DEFAULT_PROFILE, help="File JSON profil skenario.")
    parser.add_argument("--seed", type=int, default=42, help="Seed untuk mengulang simulasi (default 42).")
    parser.add_argument("--output", type=Path, help="Tujuan rekaman JSON untuk replay.")
    parser.add_argument("--dialog", action="store_true", help="Tampilkan seluruh percakapan.")
    parser.add_argument("--agent", help="Tampilkan riwayat satu agen (agent_id atau nama).")
    args = parser.parse_args()

    try:
        if args.output and args.output.resolve() == args.profile.resolve():
            raise ValueError("Pilih file keluaran yang berbeda dari file profil.")
        profile = json.loads(args.profile.read_text(encoding="utf-8"))
        recording = simulate(profile, args.seed)
        if args.output:
            save_recording(recording, args.output)
    except (OSError, ValueError) as error:
        parser.exit(2, f"Demo gagal: {error}\n")

    print_run(recording)
    if args.dialog:
        print_dialogues(recording)
    if args.agent:
        try:
            print_agent(recording, args.agent)
        except ValueError as error:
            parser.exit(2, f"Demo gagal: {error}\n")
    if args.output:
        print(f"\nRekaman JSON: {args.output}")


if __name__ == "__main__":
    main()

"""Jalankan dari root repo dengan python -m backend.app.demo --help."""

import argparse
import json
from pathlib import Path
from tempfile import NamedTemporaryFile

from .engine import simulate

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


def main() -> None:
    parser = argparse.ArgumentParser(description="Demo engine Python AGORA dari profil skenario.")
    parser.add_argument("--profile", type=Path, default=DEFAULT_PROFILE, help="File JSON profil skenario.")
    parser.add_argument("--seed", type=int, default=42, help="Seed untuk mengulang simulasi (default 42).")
    parser.add_argument("--output", type=Path, help="Tujuan rekaman JSON untuk replay.")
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
    if args.output:
        print(f"\nRekaman JSON: {args.output}")


if __name__ == "__main__":
    main()

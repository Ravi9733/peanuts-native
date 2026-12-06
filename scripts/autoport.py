#!/usr/bin/env python3
"""Inspect a Switch dump and optionally run Peanuts Native's survey-only pipeline.

This is a safe first step for AutoPort: it never edits game files or repository
profiles, and it does not claim that a survey means a game is playable.
"""
import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TITLE_ID_RE = re.compile(r"(?<![0-9A-Fa-f])([0-9A-Fa-f]{16})(?![0-9A-Fa-f])")


def title_id_from_path(path):
    match = TITLE_ID_RE.search(str(path))
    return match.group(1).upper() if match else None


def dump_layout(path):
    if (path / "base" / "exefs").is_dir() and (path / "base" / "romfs").is_dir():
        return "base-layout", path / "base" / "exefs", path / "base" / "romfs"
    if (path / "exefs").is_dir() and (path / "romfs").is_dir():
        return "direct-layout", path / "exefs", path / "romfs"
    return "unknown", None, None


def inventory(romfs):
    count = 0
    total = 0
    for item in romfs.rglob("*"):
        if item.is_file():
            count += 1
            try:
                total += item.stat().st_size
            except OSError:
                pass
    return {"romfs_files": count, "romfs_bytes": total}


def inspect_game(game, requested_id):
    layout, exefs, romfs = dump_layout(game)
    title_id = requested_id or title_id_from_path(game)
    modules = []
    if exefs:
        modules = sorted(
            item.name for item in exefs.iterdir()
            if item.is_file() and (
                item.name in {"main", "rtld", "sdk"} or
                item.name.startswith("subsdk")
            )
        )
    profile = ROOT / "dm" / "games" / (title_id or "") / "game.tsv"
    result = {
        "game_path": str(game),
        "title_id": title_id,
        "layout": layout,
        "modules": modules,
        "profile_found": bool(title_id and profile.is_file()),
        "survey_available": layout != "unknown" and bool(title_id),
    }
    if romfs:
        result.update(inventory(romfs))
    return result, exefs, romfs


def prepare_survey_input(game, layout, exefs, romfs, work_dir):
    if layout == "base-layout":
        return game
    staged = work_dir / "survey-input"
    base = staged / "base"
    base.mkdir(parents=True, exist_ok=True)
    for name, source in (("exefs", exefs), ("romfs", romfs)):
        target = base / name
        if target.is_symlink() or target.exists():
            if target.is_dir() and not target.is_symlink():
                raise RuntimeError(f"refusing to replace non-symlink staging path: {target}")
            target.unlink()
        target.symlink_to(source, target_is_directory=True)
    return staged


def main():
    parser = argparse.ArgumentParser(description="Inspect a game dump and optionally run its survey.")
    parser.add_argument("game", type=Path, help="extracted game folder")
    parser.add_argument("--title-id", help="16-digit title ID; inferred from the folder name when possible")
    parser.add_argument("--work-dir", type=Path, help="AutoPort work directory (default: sibling <title-id>_autoport)")
    parser.add_argument("--survey", action="store_true", help="run the existing survey-only pipeline")
    parser.add_argument("--json", action="store_true", help="print the inspection report as JSON")
    args = parser.parse_args()

    game = args.game.expanduser().resolve()
    if not game.is_dir():
        parser.error(f"game folder does not exist or is not a directory: {game}")

    report, exefs, romfs = inspect_game(game, args.title_id)
    title_id = report["title_id"]
    work_dir = (args.work_dir or game.parent / f"{title_id or 'unknown'}_autoport").expanduser().resolve()
    report["work_dir"] = str(work_dir)

    if args.json:
        print(json.dumps(report, indent=2))
    else:
        print("AutoPort input inspection")
        for key, value in report.items():
            print(f"{key}: {value}")

    if report["layout"] == "unknown":
        print("ERROR: expected base/exefs + base/romfs, or direct exefs + romfs.", file=sys.stderr)
        return 2
    if not title_id:
        print("ERROR: provide --title-id or include a 16-digit ID in the folder name.", file=sys.stderr)
        return 2
    if not args.survey:
        print("Inspection complete. Add --survey to run the survey-only stage.")
        return 0

    work_dir.mkdir(parents=True, exist_ok=True)
    survey_input = prepare_survey_input(game, report["layout"], exefs, romfs, work_dir)
    command = [
        sys.executable,
        str(ROOT / "scripts" / "build_ipa_from_nsp.py"),
        str(survey_input),
        "--title-id", title_id,
        "--survey-only",
        "--progress", "lines",
    ]
    print("Running survey-only stage:", " ".join(command), flush=True)
    completed = subprocess.run(command, cwd=ROOT, check=False)
    survey_file = survey_input / f"{title_id}_survey" / "survey.md"
    print(f"survey_exit_code: {completed.returncode}")
    print(f"survey_report: {survey_file}")
    return completed.returncode


if __name__ == "__main__":
    raise SystemExit(main())

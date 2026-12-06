#!/usr/bin/env python3
"""Inspect, survey and optionally prepare an Android pack for a Switch game dump.

AutoPort never edits source game files. Generated profiles are copied into the
repository only when no profile exists; existing hand-maintained profiles are
never overwritten automatically.
"""
import argparse
import json
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import autoport_compat
import autoport_profiles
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
    count = total = 0
    for item in romfs.rglob("*"):
        if item.is_file():
            count += 1
            try:
                total += item.stat().st_size
            except OSError:
                pass
    return {"romfs_files": count, "romfs_bytes": total}


def inspect_game(game, requested_id, compat_database=None):
    layout, exefs, romfs = dump_layout(game)
    title_id = (requested_id or title_id_from_path(game) or "").upper() or None
    modules = []
    if exefs:
        modules = sorted(
            item.name for item in exefs.iterdir()
            if item.is_file() and (
                item.name in {"main", "rtld", "sdk"} or item.name.startswith("subsdk")
            )
        )
    profile = ROOT / "dm" / "games" / (title_id or "") / "game.tsv"
    result = {
        "game_path": str(game),
        "title_id": title_id,
        "layout": layout,
        "modules": modules,
        "profile_found": bool(title_id and profile.is_file()),
        "survey_available": layout != "unknown" and bool(title_id) and "main" in modules,
    }
    if romfs:
        result.update(inventory(romfs))
    if exefs and title_id and re.fullmatch(r"[0-9A-Fa-f]{16}", title_id):
        try:
            current = autoport_compat.fingerprint(exefs, title_id)
            database = autoport_compat.load_database(compat_database or autoport_compat.DB_DEFAULT)
            result["compatibility"] = {
                "fingerprint": current,
                **autoport_compat.match_fingerprint(current, database),
            }
            result["profile_suggestions"] = autoport_profiles.suggest(
                exefs, title_id, compat_database or autoport_compat.DB_DEFAULT, ROOT
            )
        except (OSError, ValueError) as error:
            result["compatibility"] = {"match": "unavailable", "reason": str(error)}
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



def default_pack_path(game_path, title_id):
    """Default output used by pack_android.py for AutoPort's full Android pack."""
    return Path(game_path).resolve().parent / f"{title_id}-work" / "android-pack"


def save_state(work_dir, state):
    work_dir.mkdir(parents=True, exist_ok=True)
    tmp = work_dir / "autoport-state.json.tmp"
    tmp.write_text(json.dumps(state, indent=2) + "\n", encoding="utf-8")
    tmp.replace(work_dir / "autoport-state.json")


def run_stage(name, command, root, work_dir, state):
    log = work_dir / f"{name}.log"
    state["stage"] = name
    state["status"] = "running"
    state["updated_unix"] = int(time.time())
    save_state(work_dir, state)
    print(f"[AutoPort] {name}: started", flush=True)
    with log.open("w", encoding="utf-8") as stream:
        result = subprocess.run(command, cwd=root, stdout=stream, stderr=subprocess.STDOUT, check=False)
    state["updated_unix"] = int(time.time())
    state.setdefault("stages", {})[name] = {"exit_code": result.returncode, "log": str(log)}
    state["status"] = "failed" if result.returncode else "running"
    save_state(work_dir, state)
    print(f"[AutoPort] {name}: exit={result.returncode}; log={log}", flush=True)
    return result.returncode


def main():
    parser = argparse.ArgumentParser(description="AutoPort game inspection and Android preparation.")
    parser.add_argument("game", type=Path, help="extracted game folder")
    parser.add_argument("--title-id", help="16-digit title ID; inferred from folder name when possible")
    parser.add_argument("--compat-database", type=Path, help="local compatibility database JSON")
    parser.add_argument("--work-dir", type=Path, help="work directory (default: sibling <title-id>_autoport)")
    parser.add_argument("--survey", action="store_true", help="run survey and generate a provisional profile")
    parser.add_argument("--android-pack", action="store_true", help="generate/reuse a profile, then run the Android packer")
    parser.add_argument("--no-shaders", action="store_true", help="skip shader-library compilation in the Android packer")
    parser.add_argument("--code-only", action="store_true", help="rewrite code modules only; do not finalize the Android pack")
    parser.add_argument("-j", "--jobs", type=int, default=1, help="parallel module jobs for the Android packer (default: 1)")
    parser.add_argument("--json", action="store_true", help="print inspection report as JSON")
    args = parser.parse_args()

    game_path = args.game.expanduser().resolve()
    if not game_path.is_dir():
        parser.error(f"game folder does not exist or is not a directory: {game_path}")
    if args.jobs < 1:
        parser.error("--jobs must be at least 1")

    report, exefs, romfs = inspect_game(game_path, args.title_id, args.compat_database)
    title_id = report["title_id"]
    if title_id and not re.fullmatch(r"[0-9A-F]{16}", title_id):
        parser.error("--title-id must be exactly 16 hexadecimal characters")
    work_dir = (args.work_dir or game_path.parent / f"{title_id or 'unknown'}_autoport").expanduser().resolve()
    report["work_dir"] = str(work_dir)
    if args.json:
        print(json.dumps(report, indent=2))
    else:
        print("AutoPort input inspection")
        for key, value in report.items():
            print(f"{key}: {value}")

    if not report["survey_available"]:
        print("ERROR: need a valid title ID, ExeFS main, and RomFS.", file=sys.stderr)
        return 2

    work_dir.mkdir(parents=True, exist_ok=True)
    survey_input = prepare_survey_input(game_path, report["layout"], exefs, romfs, work_dir)
    state = {
        "schema": 1, "title_id": title_id, "game_path": str(game_path),
        "survey_input": str(survey_input), "work_dir": str(work_dir),
        "status": "running", "stages": {},
    }
    save_state(work_dir, state)

    profile_dir = ROOT / "dm" / "games" / title_id
    profile_exists = (profile_dir / "game.tsv").is_file()
    need_profile = args.survey or (args.android_pack and not profile_exists)
    if need_profile and not profile_exists:
        command = [
            sys.executable, str(ROOT / "scripts" / "build_ipa_from_nsp.py"),
            str(survey_input), "--title-id", title_id, "--profile-only", "--progress", "lines",
        ]
        code = run_stage("profile_survey", command, ROOT, work_dir, state)
        if code:
            state["status"] = "failed"
            save_state(work_dir, state)
            return code

    if args.android_pack:
        if not profile_exists:
            candidate = survey_input / f"{title_id}_build" / "profile" / title_id
            if not (candidate / "game.tsv").is_file():
                print(f"ERROR: survey did not produce a candidate profile at {candidate}", file=sys.stderr)
                state["status"] = "needs_profile_review"
                save_state(work_dir, state)
                return 3
            profile_dir.parent.mkdir(parents=True, exist_ok=True)
            try:
                shutil.copytree(candidate, profile_dir)
            except FileExistsError:
                print(f"ERROR: profile appeared during preparation; refusing to overwrite {profile_dir}", file=sys.stderr)
                state["status"] = "profile_conflict"
                save_state(work_dir, state)
                return 3
            state["generated_profile"] = str(profile_dir)
            save_state(work_dir, state)
        else:
            state["reused_profile"] = str(profile_dir)

        command = [
            sys.executable, str(ROOT / "scripts" / "pack_android.py"),
            str(survey_input), "-j", str(args.jobs),
        ]
        if args.no_shaders:
            command.append("--no-shaders")
        if args.code_only:
            command.append("--code-only")
        code = run_stage("android_pack", command, ROOT, work_dir, state)
        if code:
            state["status"] = "failed"
            save_state(work_dir, state)
            return code
        if args.code_only:
            state["status"] = "code_prepared"
            save_state(work_dir, state)
            return 0

        pack_dir = default_pack_path(game_path, title_id)
        validate_command = [
            sys.executable, str(ROOT / "scripts" / "autoport_validate.py"),
            str(pack_dir),
        ]
        validation_code = run_stage("static_validation", validate_command, ROOT, work_dir, state)
        state["pack_path"] = str(pack_dir)
        state["status"] = "validated" if validation_code == 0 else "validation_failed"
        save_state(work_dir, state)
        print(f"[AutoPort] {state['status']}; pack={pack_dir}; state={work_dir / 'autoport-state.json'}")
        return validation_code

    state["status"] = "profile_ready" if need_profile else "inspection_complete"
    save_state(work_dir, state)
    print(f"[AutoPort] {state['status']}; state={work_dir / 'autoport-state.json'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

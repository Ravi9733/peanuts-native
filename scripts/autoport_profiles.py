#!/usr/bin/env python3
"""Suggest profile reuse only for an exact executable fingerprint.

Suggestions are read-only. This command never copies a profile or modifies a
game dump. Database profile paths are restricted to dm/games/<title-id>/.
"""
import argparse
import hashlib
import json
import re
from pathlib import Path

import autoport_compat

ROOT = Path(__file__).resolve().parents[1]
PROFILE_RE = re.compile(r"^dm/games/([0-9A-Fa-f]{16})/game\.tsv$")


def file_sha256(path):
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def resolve_profile(root, record):
    relative = record.get("profile_path")
    expected = record.get("profile_sha256")
    if not isinstance(relative, str) or not isinstance(expected, str):
        return None, "record has no reviewed profile reference"
    match = PROFILE_RE.fullmatch(relative)
    if not match or match.group(1).upper() != record["title_id"].upper():
        return None, "profile path is outside the matching title directory"
    path = (root / relative).resolve()
    allowed = (root / "dm" / "games" / match.group(1).upper()).resolve()
    if path.parent != allowed or not path.is_file():
        return None, "referenced profile is missing or resolves outside its title directory"
    actual = file_sha256(path)
    if actual != expected:
        return None, "profile hash mismatch; candidate rejected"
    return path, None


def suggest(exefs, title_id, database_path, root=ROOT):
    current = autoport_compat.fingerprint(exefs, title_id)
    database = autoport_compat.load_database(database_path)
    match = autoport_compat.match_fingerprint(current, database)
    suggestions = []
    rejected = []
    if match["match"] == "exact":
        for record in match["records"]:
            profile, reason = resolve_profile(root, record)
            if reason:
                rejected.append({"record_title_id": record["title_id"], "reason": reason})
                continue
            suggestions.append({
                "title_id": record["title_id"].upper(),
                "profile_path": str(profile),
                "profile_sha256": record["profile_sha256"],
                "validation": record["validation"],
                "reuse_allowed": record["validation"] in ("device_smoke", "gameplay"),
            })
    return {
        "fingerprint_match": match["match"],
        "confidence": match["confidence"],
        "suggestions": suggestions,
        "rejected_records": rejected,
        "automatic_copy_performed": False,
    }


def main():
    parser = argparse.ArgumentParser(description="Read-only exact-build profile candidate matching.")
    sub = parser.add_subparsers(dest="command", required=True)
    command = sub.add_parser("suggest")
    command.add_argument("--exefs", type=Path, required=True)
    command.add_argument("--title-id", required=True)
    command.add_argument("--database", type=Path, default=autoport_compat.DB_DEFAULT)
    command.add_argument("--root", type=Path, default=ROOT)
    args = parser.parse_args()
    try:
        result = suggest(args.exefs, args.title_id, args.database, args.root.resolve())
        print(json.dumps(result, indent=2))
        return 0 if result["suggestions"] else 3
    except (OSError, ValueError, json.JSONDecodeError) as error:
        parser.error(str(error))


if __name__ == "__main__":
    raise SystemExit(main())

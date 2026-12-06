#!/usr/bin/env python3
"""Build and query conservative compatibility fingerprints for AutoPort.

Only executable module hashes and profile metadata are indexed. Game data,
keys, shaders, firmware and generated binaries are never copied or uploaded.
"""
import argparse
import hashlib
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DB_DEFAULT = ROOT / "dm" / "tools" / "autoport_compatibility.json"
TITLE_RE = re.compile(r"^[0-9A-Fa-f]{16}$")
MODULE_NAMES = ("main", "rtld", "sdk", "subsdk0", "subsdk1", "subsdk2", "subsdk3", "subsdk4")


def sha256(path):
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def fingerprint(exefs, title_id):
    if not TITLE_RE.fullmatch(title_id):
        raise ValueError("title ID must be exactly 16 hexadecimal characters")
    exefs = Path(exefs).resolve()
    modules = {}
    for name in MODULE_NAMES:
        path = exefs / name
        if path.is_file():
            modules[name] = sha256(path)
    if "main" not in modules:
        raise ValueError(f"missing ExeFS main in {exefs}")
    return {
        "schema": 1,
        "title_id": title_id.upper(),
        "modules": modules,
        "module_set": sorted(modules),
    }


def load_database(path):
    path = Path(path)
    if not path.exists():
        return {"schema": 1, "records": []}
    data = json.loads(path.read_text(encoding="utf-8"))
    if data.get("schema") != 1 or not isinstance(data.get("records"), list):
        raise ValueError("unsupported compatibility database schema")
    return data


def validate_record(record):
    if not isinstance(record, dict):
        raise ValueError("database records must be objects")
    tid = record.get("title_id", "")
    if not TITLE_RE.fullmatch(tid):
        raise ValueError(f"invalid record title_id: {tid!r}")
    mods = record.get("modules")
    if not isinstance(mods, dict) or "main" not in mods:
        raise ValueError(f"record {tid} needs a main module hash")
    for name, value in mods.items():
        if name not in MODULE_NAMES or not re.fullmatch(r"[0-9a-f]{64}", str(value)):
            raise ValueError(f"invalid module hash in record {tid}: {name}")
    if record.get("validation") not in ("static", "device_smoke", "gameplay"):
        raise ValueError(f"record {tid} has invalid validation level")
    profile_path = record.get("profile_path")
    profile_hash = record.get("profile_sha256")
    if (profile_path is None) != (profile_hash is None):
        raise ValueError(f"record {tid} must provide both profile_path and profile_sha256")
    if profile_path is not None:
        expected = f"dm/games/{tid.upper()}/game.tsv"
        if profile_path != expected:
            raise ValueError(f"record {tid} profile_path must be {expected}")
        if not re.fullmatch(r"[0-9a-f]{64}", str(profile_hash)):
            raise ValueError(f"record {tid} has invalid profile_sha256")
    return record


def match_fingerprint(current, database):
    exact = []
    same_title = []
    same_main = []
    for raw in database["records"]:
        record = validate_record(raw)
        if record["title_id"].upper() == current["title_id"]:
            same_title.append(record)
            if record["modules"] == current["modules"]:
                exact.append(record)
        elif record["modules"].get("main") == current["modules"].get("main"):
            same_main.append(record)
    if exact:
        return {"match": "exact", "confidence": "high", "records": exact}
    if same_title:
        return {"match": "same_title_different_build", "confidence": "low", "records": same_title}
    if same_main:
        return {"match": "same_main_hash_other_title", "confidence": "review_only", "records": same_main}
    return {"match": "none", "confidence": "none", "records": []}


def add_record(database, record):
    record = validate_record(record)
    for existing in database["records"]:
        if (existing.get("title_id", "").upper() == record["title_id"].upper()
                and existing.get("modules") == record["modules"]):
            raise ValueError("identical fingerprint already exists")
    database["records"].append(record)
    database["records"].sort(key=lambda item: (item["title_id"], item["modules"]["main"]))
    return database


def main():
    parser = argparse.ArgumentParser(description="Fingerprint a game and query the local AutoPort compatibility index.")
    sub = parser.add_subparsers(dest="command", required=True)
    inspect = sub.add_parser("match")
    inspect.add_argument("--exefs", type=Path, required=True)
    inspect.add_argument("--title-id", required=True)
    inspect.add_argument("--database", type=Path, default=DB_DEFAULT)
    args = parser.parse_args()
    try:
        current = fingerprint(args.exefs, args.title_id)
        database = load_database(args.database)
        report = {"fingerprint": current, **match_fingerprint(current, database)}
        print(json.dumps(report, indent=2))
        return 0
    except (OSError, ValueError, json.JSONDecodeError) as error:
        parser.error(str(error))


if __name__ == "__main__":
    raise SystemExit(main())

#!/usr/bin/env python3
"""Static pack validation and optional explicitly-requested Android launch smoke test."""
import argparse
import json
import re
import shutil
import subprocess
import time
from pathlib import Path, PurePosixPath

TITLE_RE = re.compile(r"^[0-9A-F]{16}$")


def read_tsv(path):
    rows = {}
    for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        if not line or line.startswith("#"):
            continue
        key, sep, value = line.partition("\t")
        if not sep:
            raise ValueError(f"{path}:{number}: expected tab-separated key/value")
        rows.setdefault(key, []).append(value)
    return rows


def validate_pack(pack):
    pack = Path(pack).resolve()
    manifest = pack / "pack.tsv"
    if not manifest.is_file():
        raise ValueError(f"missing {manifest}")
    rows = read_tsv(manifest)
    title_id = (rows.get("title_id") or [""])[0]
    if not TITLE_RE.fullmatch(title_id):
        raise ValueError("pack.tsv has missing or invalid title_id")
    if (rows.get("target") or [""])[0] != "android":
        raise ValueError("pack target is not android")
    modules = (rows.get("modules") or [""])[0].split()
    if not modules or "main" not in modules:
        raise ValueError("pack manifest has no main module")
    missing = []
    for module in modules:
        for suffix in (".patched.bin", ".android.key"):
            artifact = pack / f"{module}{suffix}"
            if not artifact.is_file() or artifact.stat().st_size == 0:
                missing.append(f"{module}{suffix}")
    # RomFS paths in pack.tsv are relative to the original dump, not the pack.
    # Validate syntax only; the dump may be on another storage volume.
    for value in rows.get("romfs", []):
        rel = PurePosixPath(value)
        if rel.is_absolute() or ".." in rel.parts:
            raise ValueError(f"unsafe romfs path in manifest: {value}")
    shader_rows = rows.get("shaders", [])
    if len(shader_rows) > 1:
        raise ValueError("pack.tsv contains more than one shaders row")
    shader_report = None
    for value in shader_rows:
        rel = PurePosixPath(value)
        if rel.is_absolute() or ".." in rel.parts:
            raise ValueError(f"unsafe shaders path in manifest: {value}")
        shader_lib = pack / Path(*rel.parts)
        if not shader_lib.is_file() or shader_lib.stat().st_size == 0:
            missing.append(value)
            continue
        if shader_lib.name != "dmsh_vk.lib" or not shader_lib.parent.name.startswith("v-"):
            raise ValueError(f"unexpected shader library layout: {value}")
        stamp_path = shader_lib.parent / "inputs.tsv"
        if not stamp_path.is_file():
            raise ValueError(f"shader library inputs.tsv stamp is missing: {value}")
        stamp = {}
        for line in stamp_path.read_text(encoding="utf-8").splitlines():
            key, sep, item = line.partition("\t")
            if sep and not line.startswith("#"):
                stamp[key] = item
        embedded_game = stamp.get("game", "")
        embedded_inputs = stamp.get("inputs", "")
        if embedded_game.upper() != title_id:
            raise ValueError(f"shader library game stamp does not match pack title ID: {value}")
        if not re.fullmatch(r"[0-9a-f]{12}", embedded_inputs):
            raise ValueError(f"shader library inputs stamp is invalid: {value}")
        shader_report = {"library": value, "game_stamp": embedded_game, "inputs_stamp": embedded_inputs}
    return {
        "title_id": title_id, "modules": modules, "missing_artifacts": missing,
        "static_valid": not missing, "shader_library": shader_report, "device_launch_tested": False,
    }


def smoke_test(package, device, seconds, output):
    adb = shutil.which("adb")
    if not adb:
        raise RuntimeError("adb is not installed; device smoke test unavailable")
    base = [adb]
    if device:
        base += ["-s", device]
    subprocess.run(base + ["get-state"], check=True, capture_output=True, text=True)
    subprocess.run(base + ["logcat", "-c"], check=True, capture_output=True, text=True)
    subprocess.run(base + ["shell", "monkey", "-p", package, "1"], check=True, capture_output=True, text=True)
    time.sleep(max(1, min(seconds, 120)))
    log = subprocess.run(base + ["logcat", "-d", "-t", "3000"], check=True, capture_output=True, text=True)
    text = log.stdout
    output.write_text(text, encoding="utf-8")
    pid = subprocess.run(base + ["shell", "pidof", package], check=False, capture_output=True, text=True)
    process_alive = bool(pid.stdout.strip())
    crash = any(token in text for token in ("FATAL EXCEPTION", "Fatal signal", "SIGSEGV", "SIGABRT"))
    return {"launch_requested": True, "package": package, "device": device, "logcat": str(output),
            "process_alive_after_observation": process_alive, "crash_signature_found": crash,
            "smoke_test_passed": process_alive and not crash}


def main():
    parser = argparse.ArgumentParser(description="Validate an Android pack and optionally request a device launch.")
    parser.add_argument("pack", type=Path)
    parser.add_argument("--package", help="Android package name; required for device launch")
    parser.add_argument("--device", help="adb serial; omit to use the sole connected device")
    parser.add_argument("--smoke-test", action="store_true")
    parser.add_argument("--seconds", type=int, default=10, help="seconds to observe after launch (1-120; default 10)")
    parser.add_argument("--log", type=Path, default=Path("autoport-smoke-logcat.txt"))
    args = parser.parse_args()
    try:
        report = validate_pack(args.pack)
        if args.smoke_test:
            if not args.package:
                parser.error("--package is required with --smoke-test")
            report["device_smoke"] = smoke_test(args.package, args.device, args.seconds, args.log)
        print(json.dumps(report, indent=2))
        return 0 if report["static_valid"] and report.get("device_smoke", {}).get("smoke_test_passed", True) else 3
    except (OSError, ValueError, RuntimeError, subprocess.CalledProcessError) as error:
        parser.error(str(error))


if __name__ == "__main__":
    raise SystemExit(main())

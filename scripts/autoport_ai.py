#!/usr/bin/env python3
"""Consent-gated AI repair planning with bounded context and isolated patch testing.

Provider calls are opt-in. Model output is treated as untrusted data and may only
be applied as a guarded unified diff in a disposable repair worktree.
"""
import argparse
import json
import re
import sys
import subprocess
import tempfile
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

import autoport_diagnose
import autoport_repair

ROOT = Path(__file__).resolve().parents[1]
MAX_LOG_CHARS = 24000
MAX_SOURCE_CHARS = 18000
MAX_RESPONSE_CHARS = 300000

SOURCE_MAP = {
    "missing_shader_map": ("scripts/pack_android.py", "dm/gfx/tools/shader_split.py"),
    "spirv_validation": ("scripts/pack_android.py", "dm/gfx/tools/dmsh_build.py"),
    "memory_pool_overflow": ("scripts/pack_android.py", "dm/nso.py"),
    "illegal_instruction": ("dm/nso.py", "scripts/pack_android.py"),
    "vulkan_device_lost": ("scripts/pack_android.py", "dm/gfx/tools/dmsh_build.py"),
    "missing_tool": ("scripts/pack_android.py", "scripts/build_ipa_from_nsp.py"),
    "compiler_failure": ("scripts/pack_android.py", "dm/gfx/tools/dmsh_build.py"),
    "process_oom": ("scripts/pack_android.py", "scripts/autoport.py"),
}

SECRET_PATTERNS = (
    re.compile(r"(?i)\b(api[_-]?key|access[_-]?token|refresh[_-]?token|password|passwd|authorization|bearer)\b(\s*[:=]\s*)(?:bearer\s+)?([^\s,;]+)"),
    re.compile(r"(?i)\b(gh[pousr]_[A-Za-z0-9_]{20,}|sk-[A-Za-z0-9_-]{20,})\b"),
    re.compile(r"(?i)(https?://[^\s?]+)\?[^\s]+"),
    re.compile(r"(?m)(?:^|[\s=])([A-Za-z0-9+/]{100,}={0,2})(?=$|[\s])"),
)


def sanitize(text):
    result = str(text)
    result = SECRET_PATTERNS[0].sub(lambda m: m.group(1) + m.group(2) + "<REDACTED>", result)
    result = SECRET_PATTERNS[1].sub("<REDACTED_SECRET>", result)
    result = SECRET_PATTERNS[2].sub(r"\1?<REDACTED_QUERY>", result)
    result = SECRET_PATTERNS[3].sub("<REDACTED_BLOB>", result)
    return result


def source_context(root, classification):
    snippets = []
    total = 0
    for relative in SOURCE_MAP.get(classification, ()):
        path = (root / relative).resolve()
        try:
            path.relative_to(root.resolve())
        except ValueError:
            continue
        if not path.is_file() or path.suffix != ".py":
            continue
        try:
            source = path.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        remaining = MAX_SOURCE_CHARS - total
        if remaining <= 0:
            break
        excerpt = source[:min(remaining, 9000)]
        snippets.append({"path": relative, "content": sanitize(excerpt)})
        total += len(excerpt)
    return snippets


def prepare_request(log_text, stage="unknown", root=ROOT):
    safe_log = sanitize(log_text)[-MAX_LOG_CHARS:]
    diagnosis = autoport_diagnose.diagnose(safe_log, stage)
    classification = diagnosis["classification"]
    context = source_context(Path(root), classification)
    contract = (
        "You are a constrained Android game-porting repair planner. Return ONLY JSON with "
        "schema=1, classification, summary, and patch. patch must be a unified diff or an "
        "empty string. Never propose shell commands, game-data edits, key/firmware changes, "
        "shader/cache/binary edits, or changes outside existing Python files under scripts/ "
        "and dm/. Use only evidence supplied. If evidence is insufficient, return an empty "
        "patch and explain what evidence is missing. Do not claim a build or game works."
    )
    return {
        "schema": 1,
        "provider_call_performed": False,
        "diagnosis": diagnosis,
        "planner_contract": contract,
        "source_context": context,
        "log_excerpt": safe_log,
        "response_schema": {
            "schema": 1,
            "classification": classification,
            "summary": "short explanation",
            "patch": "unified diff string, or empty string",
        },
    }


def validate_response(response, expected_classification=None):
    if isinstance(response, str):
        if len(response) > MAX_RESPONSE_CHARS:
            raise ValueError("AI response exceeds size limit")
        try:
            response = json.loads(response)
        except json.JSONDecodeError as error:
            raise ValueError(f"response is not valid JSON: {error}") from error
    if not isinstance(response, dict) or response.get("schema") != 1:
        raise ValueError("response must be a JSON object with schema=1")
    classification = response.get("classification")
    if not isinstance(classification, str) or classification not in {
        "missing_shader_map", "spirv_validation", "memory_pool_overflow",
        "illegal_instruction", "vulkan_device_lost", "missing_tool",
        "compiler_failure", "process_oom", "unclassified",
    }:
        raise ValueError("response classification is invalid")
    if expected_classification and classification != expected_classification:
        raise ValueError("response classification does not match the diagnosed failure")
    summary = response.get("summary")
    patch = response.get("patch")
    if not isinstance(summary, str) or len(summary) > 2000:
        raise ValueError("response summary must be a string of at most 2000 characters")
    if not isinstance(patch, str):
        raise ValueError("response patch must be a string")
    if not patch.strip():
        return {"accepted": True, "patch_present": False, "classification": classification,
                "summary": summary, "reason": "planner supplied no patch"}
    details = autoport_repair.inspect_patch(patch)
    return {"accepted": True, "patch_present": True, "classification": classification,
            "summary": summary, "patch_validation": details, "patch": patch}




def extract_responses_text(payload):
    """Extract text output from a Responses API JSON object."""
    chunks = []
    for item in payload.get("output", []):
        if item.get("type") != "message":
            continue
        for part in item.get("content", []):
            if part.get("type") == "output_text" and isinstance(part.get("text"), str):
                chunks.append(part["text"])
    if not chunks:
        raise ValueError("provider response contained no output_text")
    return "\n".join(chunks)


def call_openai_responses(request_artifact, api_key=None, model=None, timeout=90):
    """Explicit opt-in OpenAI Responses API call; secrets are read from environment."""
    import os
    api_key = api_key or os.environ.get("OPENAI_API_KEY")
    if not api_key:
        raise ValueError("OPENAI_API_KEY is not set; no provider request was sent")
    model = model or os.environ.get("AUTOPORT_AI_MODEL")
    if not model:
        raise ValueError("AUTOPORT_AI_MODEL is not set; choose a model available to your API project")
    if not isinstance(request_artifact, dict) or request_artifact.get("schema") != 1:
        raise ValueError("invalid AutoPort request artifact")
    if request_artifact.get("provider_call_performed") is not False:
        raise ValueError("request artifact must be a local prepared artifact")
    prompt = (
        request_artifact.get("planner_contract", "") + "\n\n"
        "Return a JSON object only. Do not use markdown fences.\n"
        + json.dumps(request_artifact, ensure_ascii=False)
    )
    body = json.dumps({
        "model": model,
        "input": prompt,
        "max_output_tokens": 12000,
        "text": {"format": {"type": "json_object"}},
        "store": False,
    }).encode("utf-8")
    req = urllib.request.Request(
        "https://api.openai.com/v1/responses",
        data=body,
        headers={"Authorization": "Bearer " + api_key,
                 "Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=max(5, min(int(timeout), 180))) as response:
            raw = response.read(MAX_RESPONSE_CHARS + 1)
    except urllib.error.HTTPError as error:
        # Do not include request headers or API credentials in the raised message.
        detail = error.read(4000).decode("utf-8", errors="replace")
        raise RuntimeError(f"OpenAI Responses API HTTP {error.code}: {sanitize(detail)}") from None
    except (urllib.error.URLError, TimeoutError) as error:
        raise RuntimeError(f"OpenAI Responses API request failed: {sanitize(error)}") from None
    if len(raw) > MAX_RESPONSE_CHARS:
        raise ValueError("provider response exceeds size limit")
    try:
        payload = json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as error:
        raise ValueError("provider returned invalid JSON envelope") from error
    return extract_responses_text(payload)



def apply_response_in_worktree(response, expected_classification, root=ROOT, worktree_parent=None):
    """Apply a validated response in a new disposable worktree; never touch the caller's checkout."""
    checked = validate_response(response, expected_classification)
    if not checked["patch_present"]:
        return {"applied": False, "reason": checked["reason"], "worktree": None}
    root = Path(root).resolve()
    def git(*args, check=True):
        result = subprocess.run(["git", "-C", str(root), *args], text=True,
                                stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=False)
        if check and result.returncode:
            raise RuntimeError(result.stderr.strip() or "git command failed")
        return result
    top = Path(git("rev-parse", "--show-toplevel").stdout.strip()).resolve()
    if top != root:
        raise ValueError("--root must be the exact repository worktree root")
    branch_now = git("branch", "--show-current").stdout.strip()
    if branch_now.startswith("autoport-repair/"):
        raise ValueError("cannot create a repair worktree from another repair worktree")
    if git("status", "--porcelain").stdout.strip():
        raise ValueError("source checkout must be clean; it will not be modified")
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    branch = f"autoport-repair/ai-{stamp}"
    parent = Path(worktree_parent).resolve() if worktree_parent else root.parent
    parent.mkdir(parents=True, exist_ok=True)
    worktree = parent / f"{root.name}-repair-{stamp}"
    if worktree.exists():
        raise FileExistsError(f"repair worktree path already exists: {worktree}")
    git("worktree", "add", "-b", branch, str(worktree), "HEAD")
    patch_path = None
    try:
        with tempfile.NamedTemporaryFile("w", encoding="utf-8", suffix=".diff", delete=False) as stream:
            stream.write(checked["patch"])
            patch_path = Path(stream.name)
        runner = ROOT / "scripts" / "autoport_repair.py"
        result = subprocess.run(
            [sys.executable, str(runner), str(patch_path), "--root", str(worktree), "--apply"],
            text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, check=False,
        )
        try:
            detail = json.loads(result.stdout)
        except json.JSONDecodeError:
            detail = {"runner_output": result.stdout[-12000:]}
        if result.returncode == 0 and detail.get("applied"):
            return {"applied": True, "branch": branch, "worktree": str(worktree),
                    "source_checkout_unchanged": True, "runner": detail}
        git("worktree", "remove", "--force", str(worktree), check=False)
        git("branch", "-D", branch, check=False)
        return {"applied": False, "branch": branch, "worktree_removed": True,
                "source_checkout_unchanged": True, "runner": detail}
    except Exception:
        git("worktree", "remove", "--force", str(worktree), check=False)
        git("branch", "-D", branch, check=False)
        raise
    finally:
        if patch_path and patch_path.exists():
            patch_path.unlink()




def rebuild_in_worktree(worktree, game_path, jobs=1, no_shaders=False, code_only=False):
    """Run the real AutoPort pack pipeline only when the caller explicitly requests it."""
    worktree = Path(worktree).resolve()
    game_path = Path(game_path).expanduser().resolve()
    if not game_path.is_dir():
        raise ValueError(f"rebuild game folder does not exist: {game_path}")
    if jobs < 1:
        raise ValueError("rebuild jobs must be at least 1")
    entry = worktree / "scripts" / "autoport.py"
    if not entry.is_file():
        raise ValueError("repair worktree has no AutoPort entry point")
    command = [sys.executable, str(entry), str(game_path), "--android-pack", "-j", str(jobs)]
    if no_shaders:
        command.append("--no-shaders")
    if code_only:
        command.append("--code-only")
    log_path = worktree / "autoport-rebuild.log"
    with log_path.open("w", encoding="utf-8") as stream:
        result = subprocess.run(command, cwd=worktree, stdout=stream,
                                stderr=subprocess.STDOUT, check=False)
    return {"exit_code": result.returncode, "log": str(log_path),
            "game_path": str(game_path), "code_only": bool(code_only),
            "static_validation_requested": not code_only,
            "command": command}



def main():
    parser = argparse.ArgumentParser(description="Prepare or validate a constrained AI repair request.")
    sub = parser.add_subparsers(dest="command", required=True)
    prepare = sub.add_parser("prepare")
    prepare.add_argument("log", type=Path)
    prepare.add_argument("--stage", default="unknown")
    prepare.add_argument("--root", type=Path, default=ROOT)
    prepare.add_argument("--output", type=Path, required=True)
    plan = sub.add_parser("plan", help="send a prepared request to OpenAI (explicit consent required)")
    plan.add_argument("request", type=Path)
    plan.add_argument("--output", type=Path, required=True)
    plan.add_argument("--model")
    plan.add_argument("--consent-send", action="store_true", help="confirm sanitized logs/source context may be sent to OpenAI")
    repair = sub.add_parser("repair-once", help="one explicit AI proposal and guarded isolated apply; no automatic rebuild")
    repair.add_argument("log", type=Path)
    repair.add_argument("--stage", default="unknown")
    repair.add_argument("--root", type=Path, default=ROOT)
    repair.add_argument("--worktree-parent", type=Path)
    repair.add_argument("--model")
    repair.add_argument("--consent-send", action="store_true", help="confirm sanitized logs/source context may be sent to OpenAI")
    repair.add_argument("--request-output", type=Path, default=Path("repair-request.json"))
    repair.add_argument("--response-output", type=Path, default=Path("repair-response.json"))
    repair.add_argument("--rebuild-game", type=Path, help="explicitly rebuild this extracted game after a patch passes tests")
    repair.add_argument("--rebuild-jobs", type=int, default=1)
    repair.add_argument("--rebuild-no-shaders", action="store_true")
    repair.add_argument("--rebuild-code-only", action="store_true")
    validate = sub.add_parser("validate-response")
    validate.add_argument("response", type=Path)
    validate.add_argument("--classification", required=True)
    validate.add_argument("--output", type=Path)
    apply = sub.add_parser("apply-response")
    apply.add_argument("response", type=Path)
    apply.add_argument("--classification", required=True)
    apply.add_argument("--root", type=Path, default=ROOT)
    apply.add_argument("--worktree-parent", type=Path)
    args = parser.parse_args()
    try:
        if args.command == "prepare":
            report = prepare_request(args.log.read_text(encoding="utf-8", errors="replace"),
                                     args.stage, args.root.resolve())
            args.output.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
            print(json.dumps({"written": str(args.output), "classification": report["diagnosis"]["classification"],
                              "provider_call_performed": False,
                              "source_files_included": [x["path"] for x in report["source_context"]]}, indent=2))
            return 0
        if args.command == "repair-once":
            if not args.consent_send:
                raise ValueError("refusing external transmission without --consent-send")
            artifact = prepare_request(args.log.read_text(encoding="utf-8", errors="replace"),
                                       args.stage, args.root.resolve())
            args.request_output.write_text(json.dumps(artifact, indent=2) + "\n", encoding="utf-8")
            raw = call_openai_responses(artifact, model=args.model)
            parsed = json.loads(raw)
            checked = validate_response(parsed, artifact["diagnosis"]["classification"])
            args.response_output.write_text(json.dumps(parsed, indent=2) + "\n", encoding="utf-8")
            if not checked["patch_present"]:
                print(json.dumps({"provider": "openai-responses", "classification": checked["classification"],
                                  "patch_present": False, "applied": False,
                                  "reason": checked["reason"], "request": str(args.request_output),
                                  "response": str(args.response_output)}, indent=2))
                return 0
            applied = apply_response_in_worktree(parsed, artifact["diagnosis"]["classification"],
                                                 args.root.resolve(), args.worktree_parent)
            rebuild = None
            if applied.get("applied") and args.rebuild_game:
                rebuild = rebuild_in_worktree(
                    applied["worktree"], args.rebuild_game, args.rebuild_jobs,
                    args.rebuild_no_shaders, args.rebuild_code_only,
                )
            print(json.dumps({"provider": "openai-responses", "classification": checked["classification"],
                              "patch_present": True, "request": str(args.request_output),
                              "response": str(args.response_output), "repair": applied,
                              "rebuild": rebuild}, indent=2))
            if not applied.get("applied"):
                return 4
            return rebuild["exit_code"] if rebuild else 0
        if args.command == "plan":
            if not args.consent_send:
                raise ValueError("refusing external transmission without --consent-send")
            artifact = json.loads(args.request.read_text(encoding="utf-8"))
            text = call_openai_responses(artifact, model=args.model)
            # Validate before writing the response artifact.
            parsed = json.loads(text)
            checked = validate_response(parsed, artifact.get("diagnosis", {}).get("classification"))
            args.output.write_text(json.dumps(parsed, indent=2) + "\n", encoding="utf-8")
            print(json.dumps({"provider": "openai-responses", "model": args.model or "environment default",
                              "response_saved": str(args.output), "patch_present": checked["patch_present"],
                              "patch_validation": checked.get("patch_validation")}, indent=2))
            return 0
        raw_response = args.response.read_text(encoding="utf-8")
        if args.command == "apply-response":
            result = apply_response_in_worktree(raw_response, args.classification,
                                                args.root, args.worktree_parent)
            print(json.dumps(result, indent=2))
            return 0 if result.get("applied") or result.get("reason") else 4
        response = validate_response(raw_response, args.classification)
        rendered = json.dumps(response, indent=2)
        if args.output:
            args.output.write_text(rendered + "\n", encoding="utf-8")
        print(rendered)
        return 0
    except (OSError, ValueError, RuntimeError) as error:
        print(json.dumps({"accepted": False, "error": str(error)}), file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())

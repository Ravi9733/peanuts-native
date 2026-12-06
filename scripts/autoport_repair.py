#!/usr/bin/env python3
"""Validate and optionally apply a tightly-scoped AutoPort source patch.

This tool is deliberately not an AI provider or shell executor. It accepts a
unified diff, validates every target, and only applies it in an explicitly
named disposable repair worktree.
"""
import argparse
import json
import re
import subprocess
import sys
from pathlib import Path, PurePosixPath

MAX_PATCH_BYTES = 256 * 1024
MAX_FILES = 8
MAX_CHANGED_LINES = 1200
ALLOWED_ROOTS = ("scripts/", "dm/")
ALLOWED_SUFFIXES = {".py"}
FORBIDDEN_PARTS = {
    ".git", "games", "romfs", "exefs", "shader", "shaders", "cache",
    "firmware", "keys", "title", "assets", "build", "dist", "__pycache__",
}


class PatchRejected(ValueError):
    pass


def git(root, *args, check=True):
    result = subprocess.run(
        ["git", "-C", str(root), *args], text=True,
        stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=False,
    )
    if check and result.returncode:
        raise RuntimeError(result.stderr.strip() or f"git {' '.join(args)} failed")
    return result


def safe_source_path(raw):
    if not raw or raw == "/dev/null" or raw.startswith(("/", "\\")):
        raise PatchRejected(f"absolute, empty, or create/delete path rejected: {raw!r}")
    if "\\" in raw or "\x00" in raw:
        raise PatchRejected(f"non-portable path rejected: {raw!r}")
    path = PurePosixPath(raw)
    if path.is_absolute() or any(part in ("", ".", "..") for part in path.parts):
        raise PatchRejected(f"path traversal rejected: {raw!r}")
    normalized = path.as_posix()
    if not normalized.startswith(ALLOWED_ROOTS):
        raise PatchRejected(f"path is outside allowed source roots: {normalized}")
    if path.suffix not in ALLOWED_SUFFIXES:
        raise PatchRejected(f"only Python source files may be patched: {normalized}")
    if any(part.lower() in FORBIDDEN_PARTS for part in path.parts):
        raise PatchRejected(f"generated/game-data path rejected: {normalized}")
    return normalized


def inspect_patch(data):
    encoded = data.encode("utf-8")
    if len(encoded) > MAX_PATCH_BYTES:
        raise PatchRejected(f"patch exceeds {MAX_PATCH_BYTES} bytes")
    if "\x00" in data:
        raise PatchRejected("NUL/binary patch rejected")
    if "GIT binary patch" in data or "Binary files " in data:
        raise PatchRejected("binary patch rejected")
    if re.search(r"(?m)^(?:new file mode|deleted file mode|old mode|new mode|rename from|rename to|copy from|copy to)\s", data):
        raise PatchRejected("file creation, deletion, mode changes, renames and copies are not allowed")

    files = []
    current = None
    changed = 0
    for line in data.splitlines():
        if line.startswith("diff --git "):
            match = re.fullmatch(r"diff --git a/(.+) b/(.+)", line)
            if not match:
                raise PatchRejected("malformed or quoted diff header")
            left = safe_source_path(match.group(1))
            right = safe_source_path(match.group(2))
            if left != right:
                raise PatchRejected("renames are not allowed")
            if left in files:
                raise PatchRejected(f"duplicate file section: {left}")
            files.append(left)
            current = left
        elif line.startswith("--- "):
            path = line[4:].split("\\t", 1)[0]
            if not path.startswith("a/"):
                raise PatchRejected("patch must modify existing files only")
            old_path = safe_source_path(path[2:])
            if current is None or old_path != current:
                raise PatchRejected("old-file path does not match diff header")
        elif line.startswith("+++ "):
            path = line[4:].split("\\t", 1)[0]
            if not path.startswith("b/"):
                raise PatchRejected("patch must modify existing files only")
            new_path = safe_source_path(path[2:])
            if current is None or new_path != current:
                raise PatchRejected("new-file path does not match diff header")
        elif line.startswith(("+", "-")) and not line.startswith(("+++", "---")):
            changed += 1
    if not files:
        raise PatchRejected("no unified-diff file sections found")
    if len(files) > MAX_FILES:
        raise PatchRejected(f"patch touches more than {MAX_FILES} files")
    if changed > MAX_CHANGED_LINES:
        raise PatchRejected(f"patch changes more than {MAX_CHANGED_LINES} lines")
    return {"files": files, "changed_lines": changed, "patch_bytes": len(encoded)}


def validate_worktree(root):
    top = Path(git(root, "rev-parse", "--show-toplevel").stdout.strip()).resolve()
    root = root.resolve()
    if top != root:
        raise PatchRejected("root must be the exact Git worktree root")
    branch = git(root, "branch", "--show-current").stdout.strip()
    if not branch.startswith("autoport-repair/"):
        raise PatchRejected("apply mode requires a disposable autoport-repair/* branch")
    status = git(root, "status", "--porcelain").stdout.strip()
    if status:
        raise PatchRejected("worktree must be clean before applying a patch")
    return branch


def run_tests(root, files):
    py_files = [name for name in files if name.endswith(".py")]
    compile_result = subprocess.run(
        [sys.executable, "-m", "py_compile", *py_files],
        cwd=root, text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
        check=False,
    )
    unit_result = subprocess.run(
        [sys.executable, "-m", "unittest", "dm/tools/tests/test_autoport.py", "-v"],
        cwd=root, text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
        check=False,
    )
    return {
        "py_compile": {"exit_code": compile_result.returncode, "output": compile_result.stdout[-12000:]},
        "unit_tests": {"exit_code": unit_result.returncode, "output": unit_result.stdout[-16000:]},
    }


def main():
    parser = argparse.ArgumentParser(description="Guard and test an AutoPort unified-diff repair.")
    parser.add_argument("patch", type=Path, help="UTF-8 unified diff file")
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument("--apply", action="store_true", help="apply only in a clean autoport-repair/* worktree")
    args = parser.parse_args()

    try:
        root = args.root.expanduser().resolve()
        patch_text = args.patch.expanduser().read_text(encoding="utf-8")
        details = inspect_patch(patch_text)
        details["mode"] = "apply" if args.apply else "validate-only"
        if not args.apply:
            print(json.dumps({"accepted": True, **details}, indent=2))
            return 0

        branch = validate_worktree(root)
        check = subprocess.run(
            ["git", "-C", str(root), "apply", "--check", "--whitespace=error", "-"],
            input=patch_text, text=True, stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT, check=False,
        )
        if check.returncode:
            raise PatchRejected("git apply --check failed: " + check.stdout[-4000:])
        apply = subprocess.run(
            ["git", "-C", str(root), "apply", "--whitespace=error", "-"],
            input=patch_text, text=True, stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT, check=False,
        )
        if apply.returncode:
            raise PatchRejected("git apply failed: " + apply.stdout[-4000:])

        tests = run_tests(root, details["files"])
        passed = all(item["exit_code"] == 0 for item in tests.values())
        if not passed:
            git(root, "reset", "--hard", "HEAD")
        print(json.dumps({
            "accepted": True, "applied": passed, "branch": branch,
            **details, "tests": tests,
            "rollback": "git reset --hard HEAD executed" if not passed else "available; worktree remains uncommitted",
        }, indent=2))
        return 0 if passed else 4
    except (OSError, RuntimeError, PatchRejected) as error:
        print(json.dumps({"accepted": False, "error": str(error)}, indent=2), file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())

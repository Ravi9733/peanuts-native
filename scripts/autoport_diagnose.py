#!/usr/bin/env python3
"""Classify common Peanuts Native build failures into machine-readable evidence.

This is a deterministic safety layer for the future AI repair planner. It never
executes commands or edits source files.
"""
import argparse
import json
import re
from pathlib import Path

RULES = [
    ("missing_shader_map", "shader", re.compile(r"shader_map\.tsv|missing shader (map|mapping)|no shader mapping", re.I),
     "Check whether the survey produced shader facts and whether every shader key has a verified mapping. Do not fabricate mappings."),
    ("spirv_validation", "shader", re.compile(r"spirv-val|SPIR-V.*(invalid|error)|invalid SPIR-V", re.I),
     "Isolate the failing shader and inspect its source, translation options and validator output before changing the shader pipeline."),
    ("memory_pool_overflow", "runtime", re.compile(r"SetHeapSize|app pool|memory pool.*(exceed|overflow)|out of memory|bad_alloc", re.I),
     "Compare requested heap, BSS and app-pool accounting against the profile and device limits; do not blindly increase guest memory."),
    ("illegal_instruction", "runtime", re.compile(r"SIGILL|illegal instruction|ILL_ILLOPC", re.I),
     "Capture the faulting PC and disassembly, identify the instruction and its originating module, then verify whether the rewriter or CPU feature assumption is wrong."),
    ("vulkan_device_lost", "graphics", re.compile(r"VK_ERROR_DEVICE_LOST|device lost", re.I),
     "Collect the Vulkan driver, device and preceding command-buffer errors; test a minimal graphics path before changing game shaders."),
    ("missing_tool", "environment", re.compile(r"command not found|No such file or directory.*(dotnet|spirv-val|glslangValidator)|ModuleNotFoundError|No module named", re.I),
     "Resolve the exact missing executable or Python module in the build environment, then rerun only the failed stage."),
    ("compiler_failure", "build", re.compile(r"fatal error:|error:.*(clang|cmake|ninja|linker)|undefined reference|ld\.lld", re.I),
     "Preserve the complete compiler context and fix the first causal diagnostic, not downstream errors."),
    ("process_oom", "environment", re.compile(r"process.*killed|Killed$|oom-kill|Cannot allocate memory", re.I),
     "Reduce worker concurrency and inspect available RAM/swap; retry from the last verified stage."),
]


def diagnose(text, stage="unknown", max_evidence=5):
    matches = []
    for code, area, pattern, action in RULES:
        found = [line.strip() for line in text.splitlines() if pattern.search(line)]
        if found:
            matches.append({
                "code": code,
                "area": area,
                "confidence": "high",
                "evidence": found[-max_evidence:],
                "next_action": action,
            })
    return {
        "schema": 1,
        "stage": stage,
        "classification": matches[0]["code"] if matches else "unclassified",
        "matches": matches,
        "repair_policy": "bounded_hypothesis_required",
        "automatic_edit_performed": False,
    }


def main():
    parser = argparse.ArgumentParser(description="Classify a Peanuts Native build log.")
    parser.add_argument("log", type=Path)
    parser.add_argument("--stage", default="unknown")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()
    try:
        content = args.log.read_text(encoding="utf-8", errors="replace")
    except OSError as error:
        parser.error(str(error))
    report = diagnose(content, args.stage)
    if args.json:
        print(json.dumps(report, indent=2))
    else:
        print(f"stage: {report['stage']}")
        print(f"classification: {report['classification']}")
        for match in report["matches"]:
            print(f"  {match['code']} ({match['confidence']}): {match['next_action']}")
            for evidence in match["evidence"]:
                print(f"    evidence: {evidence}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

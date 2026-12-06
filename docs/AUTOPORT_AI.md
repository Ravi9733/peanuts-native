# AutoPort AI Engine

AutoPort is a reusable Android-first pipeline for turning a user's own extracted Switch game dump into a validated Peanuts Native Android pack.

## Product goal

The normal path should be: select a game → inspect it → reuse known compatibility work → generate a profile → prepare code and shaders → build → validate → repair and retry. A game-specific failure should trigger a diagnosis and a bounded repair attempt, not an immediate dead-end.

The UI may keep routine diagnostics in the background, but it must never label a game or build successful unless the relevant build and launch checks actually passed.

## Pipeline

1. **Input inspection** — recognize supported dump layouts, title ID, executable modules, RomFS inventory, SDK/build IDs and update/DLC structure.
2. **Compatibility knowledge** — look up exact build IDs first, then engine/SDK/module fingerprints. Reuse only fixes whose preconditions match.
3. **Profile generation** — derive a candidate profile from survey evidence and known profiles. Keep generated profiles in the per-game work directory until validated.
4. **Code preparation** — call the existing Android NSO rewriter and retain per-module logs, fingerprints and resumable outputs.
5. **Shader preparation** — detect shader source/archive formats, split and validate mappings, then build the Vulkan shader library with the existing tools.
6. **Pack and validate** — package only after required artifacts exist; run static pack checks and, where a device is available, launch/smoke tests.
7. **Repair loop** — classify failures, propose a narrowly scoped patch, apply it in an isolated worktree, rerun the smallest relevant test, then rebuild. Bound retries and preserve every log/patch.
8. **Knowledge promotion** — promote a fix into shared compatibility rules only after it passes repeatable validation. Never learn from or publish a user's game dump, keys, shaders, caches or generated game binaries.

## AI repair contract

The AI layer is an optional diagnosis/patch planner, not an unrestricted shell executor. It receives sanitized logs, tool versions, fingerprints and source context. Every proposed change must:
- name the failing stage and evidence;
- list exact files/functions it intends to change;
- run in an isolated branch/worktree;
- pass syntax, unit and relevant regression tests;
- retain a rollback point and an auditable patch;
- avoid game content, keys, firmware, proprietary binaries and user data.

Unknown or fundamentally unsupported hardware/API requirements cannot be made compatible by wording or hiding an error. The system should keep retrying only when it has a testable repair hypothesis, and report the actual outcome honestly.

## Milestones

- [x] Create an isolated development branch without changing the user's Jump Force branch.
- [ ] Add a read-only game input inspector and survey launcher.
- [ ] Add machine-readable stage reports and resumable job state.
- [ ] Add compatibility fingerprint database and profile candidate generator.
- [ ] Integrate Android packer with verified profile hand-off.
- [ ] Add shader pipeline orchestration and validation.
- [ ] Add bounded AI diagnosis/patch/test loop.
- [ ] Add device smoke tests and performance regression checks.
- [ ] Add app UI integration.

## First implementation

`scripts/autoport.py` is the initial safe entry point. It inspects extracted dump layouts without changing game data or repository profiles. With `--survey`, it invokes the existing survey-only pipeline in a separate work directory. It does not claim that a survey or pack is a successful playable build.

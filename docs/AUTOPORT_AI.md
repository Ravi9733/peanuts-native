# AutoPort AI Engine

AutoPort is a reusable Android-first pipeline for turning a user's own extracted Switch game dump into a validated Peanuts Native Android pack.

## Product goal

The normal path is: select a game → inspect it → reuse verified compatibility work → generate a profile → prepare code and shaders → build → static-validate the pack → diagnose and attempt a guarded repair when explicitly requested. A game-specific failure should trigger a diagnosis and a bounded repair attempt, not an immediate dead-end.

The Android launcher exposes AutoPort under Settings › Help. It imports a selected text log into app-private storage, runs deterministic diagnosis locally, and offers an explicit-consent AI plan preview. The screen must never label a game or build successful unless the relevant build and launch checks actually passed.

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

The AI layer is an optional diagnosis/patch planner, not an unrestricted shell executor. The OpenAI Responses API adapter is opt-in and requires explicit consent. It receives sanitized logs and bounded source context. Every proposed change must:
- name the failing stage and evidence;
- list exact files/functions it intends to change;
- run in an isolated branch/worktree;
- pass syntax, unit and relevant regression tests;
- retain a rollback point and an auditable patch;
- avoid game content, keys, firmware, proprietary binaries and user data.

Unknown or fundamentally unsupported hardware/API requirements cannot be made compatible by wording or hiding an error. The system should keep retrying only when it has a testable repair hypothesis, and report the actual outcome honestly.

## Milestones

- [x] Create an isolated development branch without changing the user's Jump Force branch.
- [x] Add a read-only game input inspector and survey launcher.
- [x] Add machine-readable stage reports and resumable job state.
- [x] Add exact executable-module fingerprint database and conservative matching (profile candidate suggestions remain review-only).
- [x] Integrate fingerprint matching into inspection output; verified profile candidate hand-off remains review-only/pending.
- [x] Add pack artifact validation; shader source-to-library orchestration remains pending verified interfaces.
- [x] Add guarded unified-diff validation and isolated patch/test runner (AI patch generation provider remains to be connected).
- [x] Add opt-in adb launch/logcat smoke-test harness; sustained gameplay and FPS regression measurement remain pending.
- [x] Add native Android AutoPort screen under Settings › Help, with local log selection/diagnosis and an explicit-consent AI plan preview in an isolated `:autoport` process. The screen does not apply patches or rebuild games.

## Android launcher integration\n\n`android/app/src/main/java/dev/nxnative/android/AutoPortActivity.java` is declared in the manifest in its own `:autoport` process and opened from Settings › Help in `MainActivity`. It accepts a user-picked text log (24 MiB cap), copies it into app-private storage, runs `autoport_diagnose.py` locally, and prepares the sanitized request locally and shows the exact redacted JSON for review before opening a separate consent dialog. Transmission to the OpenAI Responses API happens only after the user explicitly taps Send to OpenAI and supplies an API model ID and key. The key is passed only to the native pack engine environment for that request and cleared afterwards. The UI displays a proposed summary/patch status only; it does not apply model patches, run a rebuild, or claim gameplay success. The Android Java compile is covered by the `android-java` CI job.\n\n## First implementation

`scripts/autoport.py` is the initial safe entry point. It inspects extracted dump layouts without changing game data or repository profiles. With `--survey`, it invokes the profile-only survey path in a separate work directory and writes a provisional profile without starting an iOS/macOS build. It does not claim that a survey or pack is a successful playable build.

## Current command-line entry points

- Inspect only: `python3 scripts/autoport.py "/path/to/game dump" --json`
- Inspect and generate a provisional profile: `python3 scripts/autoport.py "/path/to/game dump" --survey`
- Generate/reuse a profile and run Android code preparation: `python3 scripts/autoport.py "/path/to/game dump" --android-pack --code-only`
- Run the full Android pack pipeline (including shaders when tools/cache are available): `python3 scripts/autoport.py "/path/to/game dump" --android-pack` (runs static pack validation automatically after a successful full pack)
- Skip shader compilation for a code-only bring-up: `--android-pack --no-shaders`
- Classify a failed stage log: `python3 scripts/autoport_diagnose.py /path/to/android_pack.log --stage android_pack --json`

The `--profile-only` mode in `build_ipa_from_nsp.py` runs the existing survey/profile-guess logic and stops before any iOS/macOS platform build. AutoPort uses it so Android preparation does not depend on Xcode.

The diagnosis module provides deterministic triage. `scripts/autoport_ai.py` can now make an explicit, consent-gated OpenAI Responses API request, validate the JSON response and apply a proposed patch only in a clean isolated `autoport-repair/*` worktree. It is not an unrestricted shell executor. `scripts/autoport_repair.py` permits edits only to existing Python source under `scripts/` and `dm/`, rejects game data, shader/cache paths, binaries, renames, deletions and oversized patches, then runs Python compilation and the AutoPort unit suite. A failed test triggers a hard reset to the worktree HEAD. No game rebuild or device gameplay is claimed by this process.


## Guarded repair runner

- Validate a proposed patch without changing files: `python3 scripts/autoport_repair.py /path/to/repair.diff`
- Apply and test it: `python3 scripts/autoport_repair.py /path/to/repair.diff --root /path/to/clean/repair-worktree --apply`
- Apply mode requires a clean Git worktree on a branch named `autoport-repair/*`. It accepts existing Python files only under `scripts/` and `dm/`; no game dumps, title profiles, shader caches, keys, binaries, file deletions or renames are accepted.
- A successful patch remains uncommitted for review. If compile or unit tests fail, the runner resets that isolated worktree to its original HEAD.
- Patch generation by an external AI provider, compatibility-fingerprint reuse, and device-level launch validation are not implemented by this runner.


## Compatibility fingerprints and profile matching

- Local database: `dm/tools/autoport_compatibility.json`. It starts empty; no game compatibility is implied.
- Generate and query a fingerprint: `python3 scripts/autoport_compat.py match --exefs "/path/to/exefs" --title-id 0100DBF01000A000`
- Fingerprints hash only known executable modules (main, rtld, sdk and selected subsdk files). No game assets, RomFS, keys, firmware or shader data are indexed.
- Exact title ID + exact module hashes are the only high-confidence match. Same-title/different-build matches are low-confidence; cross-title main-hash matches are review-only. The matcher never silently copies or applies a profile.
- Records can be added only after a validation result is reviewed. Validation levels are `static`, `device_smoke`, and `gameplay`; the schema does not claim that an empty database contains supported games.

## Pack validation and device smoke test

- Static artifact check: `python3 scripts/autoport_validate.py "/path/to/android-pack"`
- Explicit device launch/logcat check: `python3 scripts/autoport_validate.py "/path/to/android-pack" --smoke-test --package dev.nxnative.android.peanuts`
- The optional smoke test requires adb and an already-installed app/device. It checks a launch request and crash signatures in logcat; it is not a gameplay, graphics correctness, frame-time or long-session stability test.
- Shader library generation remains delegated to the existing packer because its internal interfaces and game-specific shader inputs must be verified before adding another orchestration layer.


## Current implementation status (2026-12-06)

- The native Android UI is integrated for local diagnosis and AI proposal preview; on-device patch application/rebuild remains intentionally disabled until a secure, reviewable Git/worktree implementation is available in the APK.\n- `autoport.py` now includes local executable-module fingerprints and a compatibility match result in its JSON/text inspection report. Override the database with `--compat-database`.
- `autoport_compat.py` deliberately starts with an empty database. Exact title ID + all known module hashes are required for a high-confidence match; no match means no reuse. This is not a populated compatibility catalogue.
- `autoport_validate.py` checks pack manifest structure and required rewritten module artifacts. Its opt-in adb smoke test clears logcat, requests launch, waits 1–120 seconds, checks process liveness and crash signatures. It does not prove rendering or gameplay.
- Shader compilation and shader-map generation still use the existing Android packer. A separate shader orchestrator is intentionally deferred until the real shader tool interfaces and artifact contracts are verified.
- The optional OpenAI Responses API adapter is implemented in `autoport_ai.py`. It requires `OPENAI_API_KEY`, an explicitly configured `AUTOPORT_AI_MODEL`, and the `--consent-send` flag. CI tests mock the network; no real provider call is part of CI.


## Verified profile suggestions

- Read-only candidate matching: `python3 scripts/autoport_profiles.py suggest --exefs "/path/to/exefs" --title-id 0100DBF01000A000`.
- A candidate is considered only after an exact title ID + executable-module fingerprint match. Same-title different-build and cross-title matches never produce a profile suggestion.
- The profile reference must resolve to `dm/games/<same-title-id>/game.tsv`, and its SHA-256 must match the database record. A modified or missing profile is rejected.
- Static-only records may be shown for review but are not marked reusable. Only records with `device_smoke` or `gameplay` validation are marked as eligible for reuse.
- Suggestions are read-only. The tool never overwrites or copies a profile automatically. The compatibility catalogue remains empty until reviewed records are deliberately added.


## Shader-library pack validation

- Static validation checks the pack's shader library path when a `shaders` row exists, requires a non-empty `dmsh_vk.lib` and adjacent `inputs.tsv`, and validates the sidecar's game ID and 12-character shader-input digest. The packer writes this sidecar after a complete library build.
- A library stamped for another title, with a malformed input digest, or with a missing sidecar is rejected. Packs created with `--no-shaders` remain valid without a shader row.
- This validates pack integrity and identity only; it does not run SPIR-V validation again or prove that the device GPU can load/render the library.


## Constrained AI repair request workflow

- Prepare a privacy-filtered request artifact: `python3 scripts/autoport_ai.py prepare /path/to/build.log --stage android_pack --output repair-request.json`.
- The request contains deterministic diagnosis, bounded relevant Python source excerpts, a redacted log excerpt, and a strict response contract. It does not send data to an AI provider.
- After an external planner returns JSON, validate it: `python3 scripts/autoport_ai.py validate-response repair-response.json --classification vulkan_device_lost`.
- The response validator accepts only the expected diagnosis and a unified diff that passes `autoport_repair.py` path/type/size guards. It rejects game profiles, binaries, keys, firmware, shaders, cache data, shell commands as patch content, and out-of-scope files.
- A validated patch can be applied by `apply-response` or `repair-once` only in a clean disposable `autoport-repair/*` worktree and must pass the existing compile/unit-test rollback gate.
- The one-shot `repair-once` command now prepares a sanitized request, calls the configured provider, validates its patch, and attempts an isolated worktree apply. It does not automatically rebuild a game; a successful code patch still needs a separately requested pack/build and validation.


### Isolated repair application

- After validating a planner response, the tool can create a disposable branch/worktree and run the existing guarded patch/test runner:
  `python3 scripts/autoport_ai.py apply-response repair-response.json --classification vulkan_device_lost`.
- The source checkout must be clean. The command creates a new `autoport-repair/ai-*` branch and sibling worktree; it never edits the current checkout or pushes/merges changes.
- A passing patch is left uncommitted in that worktree for review. A rejected patch or failed tests cause the disposable worktree and branch to be removed; the runner also resets failed edits before cleanup.
- This completes the local prepare → validate → isolated apply/test stages. It still requires an external AI planner to supply the response JSON; no provider is called automatically.


## Explicit OpenAI Responses API integration

- Set both `OPENAI_API_KEY` and `AUTOPORT_AI_MODEL` in the local shell/secret manager (never commit either). Choose a model ID enabled for the API project; the tool deliberately has no guessed default.
- Prepare the sanitized request locally: `python3 scripts/autoport_ai.py prepare /path/to/build.log --stage android_pack --output repair-request.json`.
- External transmission is opt-in and requires the explicit flag: `python3 scripts/autoport_ai.py plan repair-request.json --consent-send --output repair-response.json`.
- The provider adapter uses the OpenAI Responses API, requests JSON output, sets `store=false`, enforces response-size/time limits, and validates the returned classification and patch before saving it.
- The request includes redacted logs and bounded Python source excerpts. Review the request artifact before consenting to send it. No API key is stored in the repository or written to the artifact.
- Apply only after reviewing the generated response: `python3 scripts/autoport_ai.py apply-response repair-response.json --classification <classification>`.
- Provider calls are not made by CI tests. No real API call or Android game rebuild has been performed by GitHub Actions.


## One-shot AI repair command

For review before transmission, use the two-stage flow: first run `prepare`, open and inspect `repair-request.json`, then run `plan ... --consent-send`. Validate and apply the saved response separately. The shorter `repair-once` command below is a convenience path: the consent flag authorizes sending the newly generated sanitized request immediately, without a review pause.

```sh
python3 scripts/autoport_ai.py repair-once /path/to/android_pack.log \
  --stage android_pack --root /path/to/clean/peanuts-native \
  --consent-send --request-output repair-request.json \
  --response-output repair-response.json
```

It performs at most one provider request and one guarded isolated patch attempt. It never executes model-supplied shell commands. To explicitly rebuild after a patch passes tests, add `--rebuild-game "/path/to/extracted/game"` (optional `--rebuild-jobs N`, `--rebuild-no-shaders`, or `--rebuild-code-only`). The rebuild runs the real `autoport.py` from the repair worktree and its full-pack path automatically runs static pack validation. The rebuild is not a device launch or gameplay test. If the model returns an empty patch, the diagnostic and response artifacts remain available for review.


## Automatic pack validation

A successful full `autoport.py --android-pack` run now invokes `autoport_validate.py` against the packer's documented default output, `<game folder>/../<title ID>-work/android-pack`. The final job state is `validated` only when both packing and static validation succeed. `--code-only` deliberately stops at `code_prepared` because it does not create a complete pack. Static validation still does not equal a device launch or gameplay test.


Example: one AI repair proposal followed by an explicitly requested rebuild of the same extracted dump:

```sh
python3 scripts/autoport_ai.py repair-once /path/to/android_pack.log \
  --stage android_pack --root /path/to/clean/peanuts-native \
  --consent-send --rebuild-game "/path/to/extracted/game"
```

The rebuilt pack is written to the packer's normal per-title work folder. The isolated repair branch and logs are retained for inspection; nothing is committed or pushed automatically.

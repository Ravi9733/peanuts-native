# Assassin's Creed IV: Black Flag — Android bring-up investigation

- **Title ID:** `010044700DEB0000`
- **Target:** Android native host, Vulkan renderer; this is not an iOS/IPA task.
- **Input identified by the user:** base NSP, filename identifies the base game. The repository survey script does not read NSP/XCI/NSZ; it expects an extracted dump or supported `.nup` container. No game data or keys belong in this repository.

## Verified game facts from the upstream bring-up

The upstream Rebel Collection profile work identifies the Switch build as base v0 / 1.0.0, Ubisoft AnvilNext on NVN, SDK 8, with `main` and `sdk` modules. The collection shell starts Black Flag by calling `nn::oe::ExecuteProgram(0, ...)`; it first opens the named display `Default` through `nn::vi::OpenDisplay`.

The upstream profile notes 28 `.forge` archives (about 11.2 GB) and 45,853 shader-library records whose payloads are not decoded by the current shader splitter. The file-derived shader map has 326 programs; additional programs are captured at runtime. The upstream profile PR explicitly depends on the shader-dump reader/manual-pair work and the host shell hooks, and its test report is macOS-only, not Android.

References:
- Upstream profile PR: https://github.com/seedds/nxnative/pull/750
- Shader dump/manual-pair PR: https://github.com/seedds/nxnative/pull/747
- Collection shell host-hook PR: https://github.com/seedds/nxnative/pull/749
- Dump-directory diagnostics PR: https://github.com/seedds/nxnative/pull/745

## Android-specific gaps found in this branch

1. `dm/host/hle_oe.c` currently answers `TryPopLaunchParameter` with “none” and logs/ignores `ExecuteProgram`. That prevents the collection shell from transitioning into Black Flag.
2. The named `nn::vi::OpenDisplay` hook is not present in the Android branch's host sources; the existing default-display hook alone does not satisfy the SDK 8 call.
3. The upstream `ExecuteProgram` implementation uses Apple-only process APIs (`TargetConditionals`, `crt_externs`, `mach-o/dyld`). It cannot be copied into Android as-is. Android needs a host/launcher-level transition that preserves the launch parameter without trying to `execv` the app process.
4. The current shader splitter has the runtime dump output switch, but does not yet read dumped `.ctl`/`.code` pairs back as a shader source or merge the manual PSO pairs needed by this title.
5. The profile tables must be added only alongside the matching shader-split support and verified against the actual base dump. Do not invent module IDs, shader maps, or build-specific patches.

## Work order

1. Add and test the Android-compatible collection-shell transition and named-display hook.
2. Port the shader dump reader and manual-pair support with regression tests.
3. Add the base-v0 profile and its verified file-derived shader tables.
4. Survey the user's own extracted base dump, run the Android packer, and inspect first-boot logs on device.
5. Only claim a playable build after booting through the collection shell into Black Flag and verifying rendered gameplay, audio, controls, and stability.

Biomutant remains on its existing branch and is not modified by this work.

## Android launcher-transition design constraint

The Android host is not a standalone `dmhost` process. `GameActivity` calls `Native.start`, and `android/app/src/main/cpp/nxlaunch.c` starts `nxhost_main` on a detached 8 MiB pthread in the existing app process. `Native.start` is one-shot (`g_started` is atomic), and the host libraries keep process-global state. Therefore:

- Do **not** port the upstream macOS `_NSGetExecutablePath` / `execv` implementation into Android. Replacing the app process image would discard the Android runtime and Activity; simply re-running `nxhost_main` in-process is also invalid because the guest, loader, Vulkan and audio state are not reset and `Native.start` rejects a second start.
- The Android transition must be a coordinated **whole-app-process restart**: persist the launch-parameter bytes under the current `DM_TEMP`, arrange a relaunch of the same `GameActivity` with the original Intent/extras from the Android UI layer, then terminate the old process. The new process consumes the one-shot parameter file in `TryPopLaunchParameter` before continuing.
- Keep this behind an explicit Android launcher bridge. The host-side `ExecuteProgram` hook must fail closed (log and return) if the bridge cannot schedule the restart or if the parameter file cannot be written. Non-zero program indices must retain the existing unsupported-program behaviour.
- Required tests before enabling it: byte-exact parameter persistence/one-shot consumption; truncated file; too-small caller buffer; no `DM_TEMP`; failed relaunch scheduling; preservation of title ID, pack path, save path, and original Activity extras across process restart. Then build and run on Android; macOS results are not Android verification.

This note deliberately records the implementation contract before adding a process-restart path that could otherwise leave the game process half-alive or lose the active pack/session.

## User dump survey — 2026-11-29

The user's extracted base dump was surveyed locally with `scripts/build_ipa_from_nsp.py --survey-only`. The survey completed all three stages (RomFS manifest, code modules, imports vs host hooks) without writing game files. The report is at the user's local path `~/ac4-black-flag-dump/010044700DEB0000_survey/survey.md`; no proprietary game data is committed here.

Verified from that report:

- `main` build ID: `85f5d5ab6187f60289071e09d41163e2`; `sdk`: `3ae34e689d7a35f13cbf42bfd672af8b`; `rtld`: `285183cac95179371cc22cec3723f882`.
- SDK component/version: `8_2_0` (`NintendoSDK_NVN`, `gfx`, `libcurl`, `libz`, `nnSdk`); main imports NVN and contains Havok and Wwise markers.
- NPDM program ID matches `010044700DEB0000`; declared system resource is 0 MB.
- RomFS: 120 files, 10.95 GB; 28 `.forge`, 15 `.pck`, 65 `.bik`, 10 `.bk2`, one `.txt`, one `.lang`. The report counted 15 Wwise PCK headers (2.67 GB).
- Instruction census: main 11,066,561 AArch64 instructions decoded (443 undecodable words); sdk 1,376,579 (273 undecodable words). Main has 75 SVC #0x26 sites; sdk contains a broader SVC-number set. Both modules use x18 extensively.
- Import census: 607 main imports are new-only relative to the comparison game's imports. The report lists 1,199 host HLE hooks and 798 names present in the new game's SDK exports; this is a census, not proof that all 607 imports are unsupported.
- No top-level BNSH/BAHS headers were found. Shader payloads still need locating inside Forge/container data or the code modules; do not create a shader map from guesses.
- Provisional profile guess: modules `main sdk`, `mem_reserve=0x100000000`, `mem_alias=0x10000000`, `mem_stack=0x10000000`, `app_pool=0xCD500000`, `sys_resource=0`. These are survey-derived starting values, not a validated game profile or Android memory proof.

## Survey-driven next work

1. Audit the SDK 8.2 NVN ABI against the exact SDK 8 headers/layouts before using the host's SDK 16 object sizes. Add compile-time size guards and focused tests where source/header evidence is available; do not change global layouts based only on the SDK number.
2. Implement and test the Android whole-process collection-shell restart bridge described above. The bridge must persist and consume the launch parameter byte-exactly and fail closed. Do not re-enter `nxhost_main` in the same process.
3. Locate and decode the game's shader records in the 28 Forge archives and/or module data. Keep the upstream shader profile and its 326 file-derived programs as a reference only until the local dump is matched.
4. Add a base-v0 game profile only after build IDs, shader keys/pairs, module list, and memory settings are validated against this dump.
5. Run Android build and device bring-up only after the above gates; this survey is not evidence of a bootable or playable APK.

## Forge archive reconnaissance tool

A read-only first-pass signature scanner is available at `dm/gfx/tools/forge_probe.py`. It scans the user's extracted `.forge` files for exact embedded signatures (BNSH/BAHS, common archive markers, Zstd and LZ4 frame headers, and a few audio/media markers) and prints byte offsets as TSV. It deliberately does not decompress, unpack, or modify the archives; the output is evidence for designing the correct container parser, not a shader extraction result.

Run from the repository root on the device after pulling this branch:

```sh
python dm/gfx/tools/forge_probe.py "/path/to/extracted/romfs" > "$HOME/ac4-forge-signatures.tsv"
```

The scanner and its synthetic tests were added in commits `c670a4e` and `bf10d3d`. The synthetic signature/offset and empty-file checks were exercised in the development environment; the scanner has not yet been run against the user's 10.95 GB dump. It uses read-only memory mapping and does not alter game files.


## Black Flag Forge v27 shader extraction integration

The actual Black Flag RomFS scan reported 28 Forge archives; the inspected archive headers identify the Scimitar format as version 27 (scimitar magic, little-endian version 27). The shader splitter now indexes these archives through dm/gfx/tools/forge.py and schedules indexed entry ranges through forge_jobs. For v27, each entry's LZO1X blocks are decoded and the resulting data is passed through the existing recursive BNSH scanner. This is the AC III Remastered v27 path; it does not attempt to interpret raw BNSH signature offsets as entry boundaries.

Run the focused parser regression test with:

```sh
python -m unittest dm/gfx/tests/test_forge_v27.py
```

The v27 decoder uses the system liblzo2 through ctypes for compressed chunks. Chunks whose stored and decoded lengths are equal are read without a decoder. This integration is source-level only until the focused test and the full shader split are run against the user's extracted RomFS; it is not an APK or a device-tested build.

## User shader extraction result — 2026-11-29 (follow-up)

The user's local `shader_split.py` run completed against the extracted base RomFS and ExeFS main:

- 120 RomFS files read; 79 archive jobs and 92 plain-file jobs scheduled; 171/171 completed.
- 33,147 NVN stage records detected: 10,813 pixel and 22,334 vertex.
- 32,821 records came from RomFS sources and 326 from `main`.
- The generated `shader_map.tsv` is 4.4 MB / 33,150 lines and is local build output, not committed game content.
- `shader_answers.tsv` and `shader_pairs.tsv` contain headers only (zero compute answers and zero reviewed vertex/pixel pairs).

**Interpretation:** archive decompression and stage extraction are now demonstrated on the user's dump, but this is not yet a Vulkan shader library. Detection does not prove that the NVN control/code records are valid translator inputs, and the empty pair table means vertex input reflection/padding cannot be assumed correct. The next shader milestone is to validate extracted records through `dmsh_build.py` / `vk_android_build.py`, derive only evidence-backed PSO pairs (or capture them at runtime), and run the Android SPIR-V validator. Do not package the 33,147 count as a completed/working shader set.

The profile's `game.tsv` is present, but a full Android pack still requires profile-local shader tables and generated package data from the user's dump. Those local files are not in this repository branch and must not be fabricated or replaced with guessed rows.

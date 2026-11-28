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

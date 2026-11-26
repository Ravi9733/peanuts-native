# JUMP FORCE Deluxe Edition (`0100183010F12000`)

## Bring-up status

**Not supported yet.** This is an investigation record, not a game profile. Do not add this title to the supported-game list or generate a pack from guessed settings.

## Survey

- Base game only: v0; no update or DLC was included in the survey.
- Engine and graphics: Unreal Engine 4, NVN, CRIWARE.
- SDK: Nintendo SDK 7.7.0.
- Loaded code modules: `main`, `subsdk0` (`NintendoSDK_movie`), `sdk`; load order is `main subsdk0 sdk`.
- `main.npdm` declares 40 MiB of system resource.
- The RomFS contains 407 files (about 9.69 GiB), predominantly under `J5/Content`.
- Two Unreal PAK archives were found. They use PAK version 11 and keep shaders compressed in shader code archives.
- No top-level BNSH or BAHS shader container was found by the initial survey.
- The survey's provisional profile guesses a 62 GiB Unreal engine region and the generic Unreal shader groups. These values are **not measured** and must not be treated as a tested profile.

## Blocking work

1. **Shader extraction:** PAK version 11 shader code archives require the game's own Oodle decoder. The repository's Unreal shader path decodes these through the host's Oodle tool mode. A full shader split and a non-zero shader census have not been completed for this title.
2. **SDK 7 NVN compatibility:** the host's NVN object layouts and service handling must be checked against SDK 7.7.0. Do not assume the SDK 14/16 profiles or newer NVN layouts apply.
3. **HLE coverage:** the survey reports 770 imports in the game's main module that are not covered by the current host-hook set. These must be classified and implemented or explicitly shown to be unused before boot can be considered.
4. **Memory layout:** measure the actual heap request and allocator behaviour before registering `mem_reserve`, `mem_alias`, `app_pool`, or `sys_resource` values as final.
5. **Device bring-up:** after the above, build a provisional test pack and inspect startup logs, then test on Android with both the system Vulkan driver and Turnip.

## Data handling

The NSP, NUP, extracted modules, RomFS files, keys, shader dumps and generated packs stay outside this repository. This note records survey conclusions only.

## Completion criteria

Add `game.tsv` and any game-specific patches only after shader tables are generated, the host reaches the frame loop, and the profile has been checked on a real Android device. Until then this title remains experimental and unsupported.

## Android shader-decode route

The repository already has an Android-side implementation: `dm/gfx/tools/ue_ondevice.py`. The on-device packer calls it from `shader_split.py` when `DM_UE_DECODE` is set. It extracts shader code archives with `uepak.job`; LZ4 shader records are decoded in Python, while Oodle records are sent to the title's Android host library in tool mode (`DM_UE_HOST`, `DM_UE_HOST_LIB`, `DM_UE_MODULES`).

This means a Mac is not inherently required for the phone's eventual shader split. However, the Android Oodle route requires a built title-specific host library and rewritten module pack. Those do not exist for this unsupported title yet. The next measurable step is to run the repository's `uepak.job` against the complete RomFS and main NSO, then report each archive's shader count and compression type. Do not run this against the survey-only `--heads` extraction: its PAK files contain only their first 32 bytes.

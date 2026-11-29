# Star Overdrive — Android bring-up

Base title ID: `010047E01EA24000`
Update title ID: `010047E01EA24800`
User-reported update version: `v1.0.7` (`458752`)

## Status

**Base-build shader source routing is now registered; the title is not yet supported or validated.**

The base profile records the surveyed module build IDs, module order, RomFS marker and 20 MB NPDM system resource. It also routes `GlobalShaderCache-` records to the global shader group and the main `StarOverdrive-Switch.utoc` cooked packages to the game shader group. These group rules follow the observed PAK/IoStore layout; they do not assert that the shader payloads have been decoded or accepted.

## Confirmed base dump evidence

- Unreal Engine 4 using NVN; SDK `17_5_0`.
- Main build ID: `a4098da7ab77a165d4a6a8b91a25efc1`.
- `subsdk0`: `788e548d346186f491ba349a0238cafd`; SDK: `849bbf194a39b4092420bfebf4e97323`.
- Main PAK contains `Engine/GlobalShaderCache-SP_GLSL_SWITCH_MOBILE.bin`.
- Main IoStore contains 9,521 export-bundle chunks; 7,857 chunks touch Oodle-compressed blocks.
- The five runtime NRO/NRR pairs are EOSSDK, kitt, kitt_data_eos, kitt_support and kitt_webkit.

## Implemented in the profile

`shader_groups` now maps `GlobalShaderCache-` to `global` and `StarOverdrive-Switch.utoc#` to `game`. The existing `ue_legacy_jobs()` route scans the PAK global cache and IoStore export bundles; `ue_legacy_shaders()` and `ue_io_shaders()` pass Oodle blocks to the shared `shader_split.oodle()` decoder. On Android, that decoder can use the title host through the `DM_UE_HOST`, `DM_UE_HOST_LIB` and `DM_UE_MODULES` environment set by PackService.

## Remaining validation gates

1. Build/rewrite the base modules and produce the title host library/pack required by PackService.
2. Run the split on-device and confirm the Oodle host successfully decodes the PAK cache and IoStore blocks.
3. Confirm the decoded shader records pass the existing LSLG/NVN validation; adjust the reader only from actual failing payload evidence.
4. Audit SDK 17 NVN layouts, services and unimplemented imports against runtime logs.
5. Verify NRO/NRR registration and `nn::ro` loading.
6. Register update v1.0.7 only after its own extracted ExeFS/RomFS build IDs are surveyed.
7. Build the Android app and validate boot, title/menu and an in-game scene on the target device.

The base/update game files are user-owned inputs and are not committed to this repository. Do not label the title playable or add it to the supported-games catalog until the Android in-game test passes.

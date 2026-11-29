# Star Overdrive — Android bring-up

Base title ID: `010047E01EA24000`
Update title ID: `010047E01EA24800`
User-provided update package: `v1.0.7`

## Status

**Provisional base profile added; not supported or validated.** This is a bring-up profile, not a playable release.

`game.tsv` now registers the surveyed base build IDs, module order, RomFS marker and 20 MB NPDM system resource. Memory-region values follow the repository's existing Unreal virtual-address bring-up layout; final memory sizing still requires rewritten-module and Android runtime logs. The profile does not register update v1.0.7, shader groups, executable patches, shader tables or Vulkan prewarm data.

Do not add this title to the shipped games catalog or label it playable before Android boot and in-game rendering tests pass.

## Current evidence and next work

The base dump has been surveyed. See [INPUT_ASSESSMENT.md](INPUT_ASSESSMENT.md) for module IDs, IoStore inventory, Oodle block counts and compatibility risks.

The main IoStore contains 9,521 export-bundle chunks; 7,857 chunks reference Oodle-compressed blocks (66,038 blocks in total). This confirms that the existing `ue_io_shaders()` route will need the title's Android host Oodle worker. It does not yet prove that the decoded payloads contain shader records recognized by `ue_inline_shaders()`.

Next gates:
1. Validate the new profile with `game.py header` and the runtime-profile generator.
2. Run the shader split through the Android PackService so `DM_UE_HOST`, `DM_UE_HOST_LIB`, `DM_UE_MODULES` and the generic/per-title profile environment are configured as designed.
3. Confirm LSLG shader records are found in decoded IoStore export bundles; identify global/game shader grouping from actual container names.
4. Audit SDK 17 NVN and the five runtime NRO/NRR modules.
5. Add only build-specific patches supported by logs, then build and test title/menu and an in-game scene on Android.

The base and update NSP files are user-owned inputs and are not committed to this repository.

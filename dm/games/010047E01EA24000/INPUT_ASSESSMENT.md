# Star Overdrive — input and survey assessment

Base title ID: `010047E01EA24000`  
Update title ID: `010047E01EA24800`  
User-provided update version: `458752` (hex `0x70000`, reported as v1.0.7)

## Confirmed base dump

The base dump is available in the repository's flattened layout:

```
base/
  exefs/
    main
    main.npdm
    rtld
    sdk
    subsdk0
  romfs/
    StarOverdrive/Content/Paks/
    Engine/Content/
    nro/
```

The survey completed successfully with `--survey-only`. It reports:

- Main build ID: `a4098da7ab77a165d4a6a8b91a25efc1`
- subsdk0 build ID: `788e548d346186f491ba349a0238cafd`
- SDK build ID: `849bbf194a39b4092420bfebf4e97323`
- SDK: `17_5_0` (components include NintendoSDK_NVN-17_5_0)
- Engine / graphics: Unreal Engine 4 and NVN
- Modules: `main`, `subsdk0` (NintendoSDK_movie), `sdk`; surveyed order `main subsdk0 sdk`
- Program ID: `010047E01EA24000`
- NPDM system resource: 20 MB
- RomFS: 20 files, approximately 2.44 GB
- Runtime NRO/NRR pairs: five of each; NROs are EOSSDK, kitt, kitt_data_eos, kitt_support and kitt_webkit
- Imports: 954 imports in main not seen in the older comparison title; 841 exports in the new SDK are present among the host's 1,200 HLE hooks. This is a gap inventory, not proof that every import is required at startup.

## Provisional profile

`game.tsv` is now present for the **base build only**. It records the three surveyed module build IDs, module order, program ID, RomFS marker and confirmed 20 MB system resource. It uses the repository's existing Unreal virtual-address memory layout as a bring-up starting point; the actual `mem_used` allowance must be confirmed after module rewriting. No update v1.0.7 build row is registered yet. The base profile now also maps `GlobalShaderCache-` to the `global` shader group and `StarOverdrive-Switch.utoc#` to the `game` group, based on the observed PAK/IoStore split.

## Unreal container inventory

The base RomFS contains:

| File | Bytes |
|---|---:|
| `StarOverdrive-Switch.pak` | 60,841,318 |
| `StarOverdrive-Switch.ucas` | 2,483,417,696 |
| `StarOverdrive-Switch.utoc` | 2,460,646 |
| `global.ucas` | 2,180,464 |
| `global.utoc` | 611 |

The read-only IoStore inspection reports:

- Main TOC version 6, 11,596 chunks, 106,733 compression blocks, 65,536-byte block size.
- Main container is not encrypted; its compression method list contains Oodle.
- 9,521 export-bundle chunks: 7,857 chunks touch Oodle blocks and 1,664 do not.
- Those export bundles account for 66,038 Oodle blocks.
- No UE5-style ShaderCodeLibrary or ShaderCode chunk types were identified.
- `global.utoc` has one non-export chunk and no export bundles.

The repository's `shader_split.py` already routes these containers through `ue_legacy_jobs()` and `ue_io_shaders()`. The latter calls `Toc.read(..., decode=oodle)` and scans decoded payloads with `ue_inline_shaders()`. That parser recognizes known UE4 inline LSLG record layouts (UE4.18 zlib and UE4.27 LZ4), but Star Overdrive's actual record layout has not yet been validated.

## Android Oodle host path

The phone-side split is configured in `android/app/src/ondevice/java/dev/nxnative/android/PackService.java`:

- `DM_UE_HOST` points to the app's `nxpack_worker` process.
- `DM_UE_HOST_LIB` selects `libnxhost.so` or the per-title host library.
- `DM_UE_MODULES` points to the rewritten module pack.
- `GenericProfile.envLines(...)` supplies the profile path/seed environment inherited by the worker.

`shader_split.oodle_ask()` already consumes these `DM_UE_*` variables on Android. A direct Termux invocation without this environment cannot test the game's Oodle decoder; the real smoke test must run through PackService after the profile is installed and the app is built.

## Compatibility risks to investigate

1. **SDK 17 NVN layouts and behavior.** SDK 16 object-size changes (for example `NVNtexture` and `NVNtextureView`) cannot be assumed to match SDK 17. Audit allocation sizes, prototypes, API version/device queries and service layouts against the game binary and SDK exports before changing shared host structs.
2. **Unreal runtime path.** The host has prior Unreal/NVN support, including command-buffer fence sync and texture/pool getters, but Star Overdrive's actual NVN call sequence and unimplemented calls are not yet observed.
3. **Shader payload format.** The source groups are provisionally routed from the observed paths: the PAK's `GlobalShaderCache-SP_GLSL_SWITCH_MOBILE.bin` is `global`, and cooked packages from `StarOverdrive-Switch.utoc` are `game`. Confirm that the decoded cache/export bundles contain LSLG records recognized by the existing parser; the group routing itself is not proof of successful extraction.
4. **NRO loading.** The five NRO/NRR pairs and `nn::ro` imports need a verified registration, rewrite and load path for this title.
5. **Update coverage.** No update dump was present in the current working dump. Only the base game was surveyed; v1.0.7 compatibility is unverified.

## Repository input constraints

The automatic survey/build workflow consumes an extracted dump. The repository's `scripts/nsp_extract.py` is limited to NSP-Box plaintext PFS0 with unsigned, unencrypted NCAs; it is not a retail NSP decryptor and does not accept prod.keys. If update content is needed, use a lawful dump from the user's own console and place its complete extracted snapshot under `updates/458752/`.

## Current status

**Base profile and provisional Unreal shader source groups registered; support is not implemented or validated.** No executable patches, shader tables, Vulkan prewarm data, or supported-games catalog entry has been added. Do not build or label the game playable until profile generation, Oodle/shader extraction, SDK/NVN, NRO and runtime gates are addressed and an Android in-game scene is validated.

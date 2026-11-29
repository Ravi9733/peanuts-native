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
- SDK: `17_5_0` (components include NintendoSDK_NVN-17_5_0)
- Engine / graphics: Unreal Engine 4 and NVN
- Modules: `main`, `subsdk0` (NintendoSDK_movie), `sdk`; load order inferred by the survey is `main subsdk0 sdk`
- Program ID: `010047E01EA24000`
- NPDM system resource: 20 MB
- RomFS: 20 files, approximately 2.44 GB
- Runtime NRO/NRR pairs: five of each; NROs are EOSSDK, kitt, kitt_data_eos, kitt_support and kitt_webkit
- Imports: 954 imports in main not seen in the older comparison title; 841 exports in the new SDK are present among the host's 1,200 HLE hooks. This is a gap inventory, not proof that every import is required at startup.

## Unreal container inventory

The base RomFS contains:

| File | Bytes |
|---|---:|
| `StarOverdrive-Switch.pak` | 60,841,318 |
| `StarOverdrive-Switch.ucas` | 2,483,417,696 |
| `StarOverdrive-Switch.utoc` | 2,460,646 |
| `global.ucas` | 2,180,464 |
| `global.utoc` | 611 |

The repository's `dm/gfx/tools/shader_split.py` already has an Unreal IoStore path (`ue_legacy_jobs`, `ue_io_shaders`) that reads export bundles from `.utoc/.ucas` containers beside a pak. Its separate `uepak.job` path reads shader code archives from Unreal paks and prepares Oodle-compressed shader jobs. This is useful existing infrastructure, but it does **not** establish that Star Overdrive's shader code archives are decoded: the survey specifically says version-11 shader code archives keep shaders compressed and require decoding through the game's runtime on the Mac workflow.

The survey found no top-level BNSH/BAHS signatures. Shader data must be located in the IoStore content, shader code archives, or executable before a shader table can be generated.

## Next read-only diagnostic

A repository helper, `scripts/inspect_unreal_iostore.py`, now inventories every `.utoc` without extracting payloads or requiring an Oodle decoder. Run it against the extracted base RomFS:

```sh
python scripts/inspect_unreal_iostore.py <path-to-base/romfs>
```

It reports TOC version, compression methods, chunk-type counts, export-bundle counts, directory-index names and (for UE5-style TOCs) shader-library/code chunk IDs. This distinguishes a UE4.27 export-bundle container from a UE5 IoStore shader-library layout before attempting any shader decode.

## Compatibility risks to investigate

1. **SDK 17 NVN layouts and behavior.** The current reference notes SDK 16 object-size changes (for example `NVNtexture` and `NVNtextureView`); these cannot be assumed to match SDK 17. Audit the SDK 17 allocation sizes, prototypes, API version/device queries and service layouts against the game binary and SDK exports before changing shared host structs.
2. **Unreal runtime path.** The host has prior Unreal/NVN support, including command-buffer fence sync and texture/pool getters, but Star Overdrive's actual NVN call sequence and unimplemented calls are not yet observed. The 954-import count is not a list of 954 missing implementations.
3. **Shader Code Archives.** Identify the global and game shader code archives inside the IoStore containers and determine whether the existing Mac game-runtime decoder can process them. Do not generate empty or guessed shader tables.
4. **NRO loading.** The five NRO/NRR pairs and `nn::ro` imports need a verified registration, rewrite and load path for this title.
5. **Update coverage.** No update dump was present in the user's current working dump. Only the base game was surveyed; v1.0.7 compatibility is unverified.

## Repository input constraints

The automatic survey/build workflow consumes an extracted dump. The repository's `scripts/nsp_extract.py` is limited to NSP-Box plaintext PFS0 with unsigned, unencrypted NCAs; it is not a retail NSP decryptor and does not accept prod.keys. If update content is needed, use a lawful dump from the user's own console and place its complete extracted snapshot under `updates/458752/`.

## Current status

**Survey passed; support not implemented or validated.** No game-specific `game.tsv`, executable patches, shader tables, Vulkan prewarm data, or supported-games catalog entry has been added. Do not build or label the game playable until the SDK/NVN, NRO, shader and runtime gates are addressed and an Android in-game scene is validated.

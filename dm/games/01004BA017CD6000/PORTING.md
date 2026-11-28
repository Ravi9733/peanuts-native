# Biomutant Android port status

Title ID: `01004BA017CD6000`  
Update: `01004BA017CD6800`, version `65536`  
Target: Android / arm64-v8a / Vulkan  
Engine: Unreal Engine 4 (survey identifies UE4; exact game build string still needs confirmation)  
Nintendo SDK: `15.3.0`  
Graphics API on Switch: NVN  
Modules: `main`, `subsdk0` (NintendoSDK_movie), `sdk`

## Source dump already prepared

The base and update NSPs were imported into a NUP and fully extracted. The resulting update tree contains:

- `updates/65536/exefs/main` — build ID `4b86fc4fdf7b1a7030d23e7a861e343d`
- `updates/65536/exefs/subsdk0` — build ID `34577ede441d6dddaa1af845b7869356`
- `updates/65536/exefs/sdk` — build ID `d5a1029a57d8cd4fdf4eacad87b0cfd0`
- `updates/65536/romfs/Biomutant/Content/Paks/Biomutant-Switch.pak`
- `updates/65536/romfs/Biomutant/Content/Paks/Biomutant-Switch_0_P.pak`
- `updates/65536/romfs/nro/hydra5-NX64-12.3.2.0.nro`

The two Unreal PAKs use version 11. The base PAK contains 229,825 entries; the update PAK contains 7,893 valid entries (48 sentinel entries are excluded by the local listing tool). Both contain Unreal shader archives:

- `ShaderArchive-Biomutant-SF_GLSL_SWITCH.ushaderbytecode`
- `ShaderArchive-Global-SF_GLSL_SWITCH.ushaderbytecode`
- `Engine/GlobalShaderCache-SF_GLSL_SWITCH.bin`

The archive directory/index records parse successfully. The base archive reports 16,400 game shader records and 1,548 global shader records; the update reports 15,782 game shader records and 1,531 global shader records.

## Preparation added on this branch

- `dm/gfx/tools/uepak.py` now skips the update PAK's `48` sentinel directory-index entries (the `-0x80000000` offsets that do not point to FPakEntry records).
- `scripts/prepare_biomutant_android.sh` builds the ARM64 Oodle helper, decodes the Unreal shader archives and generates the shader split tables from the existing extracted update dump in one Termux command. It uses two workers to limit memory pressure.

## Android work remaining

This is a porting record, **not a supported-game profile**. Do not add guessed memory constants or mark the title supported until these checks pass.

1. Decode every shader record from the PAK archives. The current Android packer expects a complete shader package and a generated Vulkan SPIR-V library. The game's own Oodle decoder is normally supplied by a title-specific Android host library, which Biomutant does not have yet; the optional OOZ route also needs to be verified.
2. Generate and validate the complete shader map/package from both base and update RomFS, then run the Android Vulkan shader translator and `spirv-val --target-env vulkan1.3`.
3. Confirm the SDK 15.3.0 and `subsdk0` rewrite/loader path on Android, including the runtime-loaded NRO and its NRR.
4. Derive the memory layout from the actual NSO/NPDM and runtime requirements. The survey's provisional memory values are guesses and must not be used as production settings.
5. Complete the Vulkan draw path required by this engine's shaders and render state, then build the Android host and test on a real Adreno device.
6. Only after the game reaches gameplay, verify audio, input, texture streaming, save/load, stability and memory use on the target 8 GB Android device.

## Current honest status

- NSP import and extraction: complete.
- PAK v11 indexing and shader archive directory parsing: complete.
- Full shader decoding and SPIR-V library: not yet verified.
- Android host profile and runtime-loaded NRO: not yet verified.
- Full Vulkan 3D rendering and on-device gameplay: not yet verified.

This file intentionally records the known work without presenting a provisional survey as a working Android port.

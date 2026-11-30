# World War Z (Switch) — Android port investigation

Target title ID: `010099F013898000`  
Working branch: `world-war-z-android-support` (based on `star-overdrive-android-support`)

## Verified dump and survey facts

- Base dump layout: `base/exefs` and `base/romfs`.
- The current survey reports zero updates and zero DLC. The retail update (title ID `010099F013898800`, version 7.0.0 / 458752) has not yet been incorporated into this dump.
- ExeFS modules: `main`, `subsdk0`, `sdk`, `rtld`.
- The survey identifies SDK 10. Do not reuse Mario's SDK 16 NVN object sizes or assume SDK 12/16 layouts.
- The game loads one NRO and one NRR. The RomFS NRO observed in the dump is `wwz_server_dllRetail.nro`.
- `subsdk0` and the NRO expose `glslcInitialize` / `glslcCompile`; the NRO also contains a message about an old prebuilt shader cache.
- The provisional module load order is `main subsdk0 sdk`.

## Shader and asset evidence

The following files were observed inside ZIP-readable PAK archives under
`romfs/preload/paks/client`:

- `initial.pak` contains `initial_debug/profile/release.spdb` and matching
  `.sslbundle` files.
- `initial.pak` also contains `[project]\\prebuild\\shaders_cache\\prebuild\\nx64\\*.sdc`.
- Examples include `common_nx64_base.sdc` (15,516,804 bytes),
  `common_nx64_grass.sdc` (8,686,441 bytes), and
  `nx64_glt.sdc` (53,753,742 bytes).
- The inspected SDC headers do not identify themselves as raw GLSL or SPIR-V.
  Their internal record format is not yet decoded.
- PAK files begin with ZIP local-file-header magic `PK\\x03\\x04`; the existing
  ZIP archive scanner is therefore a candidate path for examining their members.

## Implementation constraints / next investigation

1. Do not register a production game profile until the exact main NSO build ID
   from the survey is recorded.
2. Do not map `.sdc`, `.spdb`, or `.sslbundle` directly to GLSLC outputs
   without validating their record structure and shader payloads.
3. First test the existing ZIP-member scanner against WWZ's PAK entries and
   determine whether it finds standard GLSLC records (`91 68 86 19`), BNSH,
   or another known container.
4. If the SDC format wraps shader payloads, add a bounded reader and tests
   using small known samples before scheduling multi-gigabyte archives.
5. Treat runtime `glslcCompile` capture as a separate bring-up path; it may
   require a live game boot/capture and is not proven by the static survey.
6. Validate SDK 10 NVN object sizes and service layouts individually against
   `docs/reference/nvn-objects.md` before enabling runtime execution.
7. Add the v7.0.0 update only after its decrypted dump is available in the
   expected `updates/<version>/` layout; preserve the base dump unchanged.

This file records observations only. It does not claim that WWZ shaders are
decoded, that the Android host supports SDK 10, or that the game boots.

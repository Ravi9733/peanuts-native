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

1. A provisional Android bring-up profile is now registered using the exact main, subsdk0,
   and sdk build IDs from the survey. Keep its readiness status at `bring-up` until
   shader preparation and a real Android boot/render test succeed.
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


## Uploaded sample analysis (2026-12-01)

The supplied `common_nx64_base.sdc` was read in full (15,516,804 bytes).

- SHA-256: `16259c98dacca0b8d1b309ee76231d94675a542a2291aff8544bc7db5d388775`.
- The first four little-endian u32 values are `0x445`, `0x1a32e`, `0xd8fc24`, `0x1`; these are recorded as raw header observations only. Their meanings and record boundaries are not established.
- A whole-file signature scan found no GLSLC magic (`91 68 86 19`), SPIR-V magic (`03 02 23 07`), DXBC, or DXIL signatures.
- Bytes resembling zlib headers occur at offsets 49,668 (`78 9c`) and 75,805 (`78 da`), but neither offset decompresses as an independent zlib stream when tested to EOF. They may be coincidental bytes or embedded subrecords with additional framing; do not treat them as verified compression blocks.
- Therefore this sample does **not** yet establish an SDC decompression algorithm, shader payload layout, or a safe record iterator. No speculative parser has been added.

## Survey values confirmed from the uploaded report

- Main NSO build ID: `80067aeabd0c535c117993da74119851`.
- SDK: `10_4_1`; system resource: 32 MiB.
- `rtld` build ID: `c1ed34fd7d1962277a4555d9ec714657` (replaced by the host at runtime).
- Modules and IDs: `main` `80067aeabd0c535c117993da74119851`; `subsdk0` `ebedb2645cb8a961714ebc29e9eee0a9`; `sdk` `d9add76fc264863d85fbbd1d70076c76`; `rtld` `c1ed34fd7d1962277a4555d9ec714657`.
- The report lists 595 main imports not present in the old game, including new `nn::os`, `nn::audio`, `nn::socket`, `nn::fs`, `nn::account`, `nn::hid`, `nn::settings`, `nn::image`, `nn::ro`, and other APIs. The presence of a matching symbol name is not proof that the host implements its ABI or semantics.
- The survey's provisional memory values remain hypotheses pending runtime bring-up; they are not a boot-tested profile.


## Android APK bring-up wiring

- Added `readiness.tsv` with `status bring-up`; the game is included in the Android APK's profile registry and the on-device packer may perform a full shader scan from the user's dump.
- Added `010099F013898000` to `android/app/gradle.properties`' default `nxGames` list.
- Added `.github/workflows/world-war-z-android.yml`, which builds the native on-device packer stage and a single-game arm64 test APK, then uploads it as a workflow artifact.
- The workflow is a build attempt, not evidence of a successful APK until GitHub Actions completes. A successfully built bring-up APK still does not establish that WWZ boots or renders correctly.

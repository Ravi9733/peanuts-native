# World War Z (`010099F013898000`)

## Bring-up profile — not yet a playable-build claim

This profile is seeded from the supplied base-dump survey. The dump has no control data, so `v0` is only the repository workspace label; it is not a verified retail version.

| Module | Build ID |
|---|---|
| main | `80067aeabd0c535c117993da74119851` |
| subsdk0 (GLSLC) | `ebedb2645cb8a961714ebc29e9eee0a9` |
| sdk (nnSdk 10_4_1) | `d9add76fc264863d85fbbd1d70076c76` |

The provisional load order is `main subsdk0 sdk`. The NPDM declares 32 MB system resource / virtual address memory.

## Android Quick Play memory finding (2026-12-27)

- The supplied Turnip run reached the menu and rendered for about 70 seconds; the process then recorded `CRASH sig=11`, `SEGV_ACCERR`, a write into a `PROT_NONE` mapping.
- Before the fault, the alias-region high-water mark reached `+9.27 GiB` of the configured `9.375 GiB` (`mem_alias=0x258000000`). The crash stack includes the SDK's address-region placement path, and the faulting game path follows it.
- The existing profile finding is that this main build uses an `AllocateAddressRegion` output without checking failure. This run is consistent with another address-region allocation exceeding the nearly exhausted alias region; it is not evidence of an Android low-memory kill.
- The profile now reserves 2 GiB more virtual alias space: `mem_reserve=0x300000000`, `mem_alias=0x2D8000000` (11.375 GiB). The 256 MiB stack, 384 MiB heap, and 3.21 GiB physical application pool remain unchanged. This is a targeted address-space workaround for the game's unchecked allocation result, not additional physical RAM.
- **Open / not yet verified:** rebuild the APK, repeat Quick Play, and confirm that the alias high-water mark stays below the new limit and that a match loads. If it still crashes, collect the next full log; the faulting SDK instruction needs the matching game SDK image for exact disassembly.

## Shader findings

- `initial.pak` is a ZIP archive and contains `[project]\\prebuild\\shaders_cache\\prebuild\\nx64\\*.sdc`.
- The supplied `common_nx64_base.sdc` is 15,516,804 bytes. Its payload has not been proven to be the repository's GLSLC record format; do not parse it using guessed offsets.
- The current ZIP scanner already inflates ZIP members and passes each member through `scan_blob`; it also searches unrecognized member payloads for the known GLSLC magic `91 68 86 19`. The uploaded SDC sample did not expose that signature.
- The survey confirms GLSLC runtime compilation in `subsdk0`. A valid shader library therefore still requires a real runtime capture or a verified SDC decoder and a full shader-map comparison.

## Remaining blockers before a playable Android pack

1. Decode and validate the SDC record layout, or capture the game's runtime GLSLC outputs on a supported capture host.
2. Audit SDK 10.4.1 NVN structure sizes and the 595 main imports not present in the older game's import set; implement only ABI-verified host hooks.
3. Collect and rewrite the registered NRO and verify its module dependencies.
4. Run the Android packer, build the shader library, and verify a full Quick Play match on Android. No playable-build claim is made until that test passes.

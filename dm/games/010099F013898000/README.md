# World War Z (`010099F013898000`)

## Bring-up profile — not yet a playable-build claim

This profile is seeded from the supplied base-dump survey. The dump has no control data, so `v0` is only the repository workspace label; it is not a verified retail version.

| Module | Build ID |
|---|---|
| main | `80067aeabd0c535c117993da74119851` |
| subsdk0 (GLSLC) | `ebedb2645cb8a961714ebc29e9eee0a9` |
| sdk (nnSdk 10_4_1) | `d9add76fc264863d85fbbd1d70076c76` |

The provisional load order is `main subsdk0 sdk`. The NPDM declares 32 MB system resource / virtual address memory. The initial memory values follow the survey's provisional profile estimate and still need a successful Android boot and memory trace.

## Shader findings

- `initial.pak` is a ZIP archive and contains `[project]\\prebuild\\shaders_cache\\prebuild\\nx64\\*.sdc`.
- The supplied `common_nx64_base.sdc` is 15,516,804 bytes. Its payload has not been proven to be the repository's GLSLC record format; do not parse it using guessed offsets.
- The current ZIP scanner already inflates ZIP members and passes each member through `scan_blob`; it also searches unrecognized member payloads for the known GLSLC magic `91 68 86 19`. The uploaded SDC sample did not expose that signature.
- The survey confirms GLSLC runtime compilation in `subsdk0`. A valid shader library therefore still requires a real runtime capture or a verified SDC decoder and a full shader-map comparison.

## Remaining blockers before a playable Android pack

1. Decode and validate the SDC record layout, or capture the game's runtime GLSLC outputs on a supported capture host.
2. Audit SDK 10.4.1 NVN structure sizes and the 595 main imports not present in the older game's import set; implement only ABI-verified host hooks.
3. Collect and rewrite the registered NRO and verify its module dependencies.
4. Run the Android packer, build the shader library, and boot the game on Android. No APK or gameplay test is implied by this profile commit.


## v0.2.1 migration work

The migration branch carries the World War Z Swarm SDC reader into the v0.2.1 shader-split pipeline. The ZIP reader recognizes the game's `.sdc` cache members under `shaders_cache/.../nx64`, validates the grouped zlib records, and filters `.pct` texture payloads from the game's preload PAKs. The original `world-war-z-android-support` branch remains unchanged.

This is parser integration only. The SDC layout still needs validation against the full supplied cache set, then a complete shader-map/pair comparison, packer run, and Android boot test. It is not yet a playable-build claim.

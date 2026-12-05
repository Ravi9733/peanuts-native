# Shaggy Beta V3 — Jump Force compatibility investigation

Target title: `0100183010F12000`
Branch: `jump-force-shaggy-beta-v3`

## Mod archive inspected

Source archive: user-provided `shaggybetav3.rar`.

Selected the **Jump Force Updated** payload:
- `Shaggy/pakchunk0-WindowsNoEditor.pak` — 122,845,935 bytes
- `Shaggy/pakchunk0-WindowsNoEditor.sig` — 444,360 bytes

The RAR payload was extracted and the PAK footer/index were validated:
- Unreal PAK magic: `0x5A6F12E1`
- PAK version: `3`
- Index encryption: off
- Mount point: `../../../`
- Index SHA-1: valid
- Entries: 154
- Total uncompressed payload: 122,818,374 bytes
- All 154 entries report compression flags 0 (stored/uncompressed).

The file list is a replacement set under `JUMP_FORCE/Content/Character/chr0010/`, with related character material/texture assets and UI portrait assets. It includes `.uasset`, `.uexp`, and `.ubulk` files.

## Target-game facts

The Jump Force Switch survey in `README.md` records:
- Unreal Engine 4 / NVN
- Two Switch PAK archives, PAK version 11
- Game currently marked **Not supported yet**
- No final game profile; shader extraction, SDK 7.7 NVN compatibility, HLE coverage, memory measurement, and Android bring-up remain blockers.

## Compatibility assessment

**Not installable as-is.** The supplied payload is a WindowsNoEditor PAK, not a Peanuts `romfs/` or `exefs/` mod folder. The current Android mod importer accepts Atmosphère, Yuzu/Eden load-layout, or bare `romfs/`/`exefs/` folders; it does not import a standalone Unreal PAK.

The PAK-format mismatch (mod v3 vs surveyed Switch v11) is an additional compatibility risk. It does not, by itself, prove the Unreal runtime cannot read the older PAK, but the target's cooked asset/platform compatibility is unverified. In particular, the character's cooked materials and shader references must be checked against the Switch build before conversion or installation.

## Next required validation

1. Inspect the actual Switch PAK(s) from the user's local `JUMP_FORCE.nup` / game dump.
2. Check whether the Switch PAK contains the matching `chr0010` package paths and determine its cooked asset version/platform.
3. Compare the mod's package dependencies, materials, textures, skeleton, and UI references against the Switch versions.
4. Only if the cooked assets are compatible, produce a title-ID-scoped `romfs/` mod or a supported PAK replacement path and test it on device.

No game files, keys, or mod payload binaries are committed to this repository. No APK build or in-game test has been performed.

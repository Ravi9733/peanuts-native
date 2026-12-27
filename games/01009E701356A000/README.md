# Destroy All Humans! (`01009E701356A000`)
<!-- games table row: sdk=unknown | engine=Unreal Engine 4 / NVN -->

## Status
**Provisional profile only; not device-tested on Peanuts Native 0.2.3.** The previous branch had a shader archive scan and a 36,503-row shader map and 32,991 shader-pair rows. A structural audit of the carried-over files found 36,503 shader-map rows and 32,991 shader-pair rows, with no duplicate rows or malformed pair columns. This is only a file-integrity check: it does not establish that the tables match the current splitter or game dump. The current PAK reader, shader chain and targeted split still need verification.

## Tested on
None for this 0.2.3 profile. No boot, gameplay, frame-time or memory measurements are claimed.

## Builds
- Update v65536; the previous survey did not record a display version.
- Previous module build IDs: `main=72e8f20ebbdba29611a737a5e76006dc`, `sdk=b39add63421be525d352e576dab438d3`, `subsdk0=535249a546887cac875a099e9c8ef367`.
- RomFS marker: `DH/Content/Paks/pakchunk0-Switch.pak`.

## Files and shaders
The previous scan found Unreal shader code archives under `/ue_shaders/` in the game's PAK. The previous profile grouped `GlobalShaderCache` as `global` and `ShaderArchive` as `game`. Its generated shader map and shader-pair data are preserved provisionally. The current Peanuts Native split must be run against the actual game dump and compared byte-for-byte with a targeted split before these tables can be treated as verified.

## Open
- Run the current full split against the actual v65536 dump; verify the PAK decoder handles every archive and that no shader is missing.
- Run a targeted split using `shader_files.tsv`; compare `shader_map.tsv`, `shader_facts.tsv`, `shader_pairs.tsv` and `pso_pairs.tsv` against the full split.
- Validate the carried-over memory layout and module build IDs with the current host.
- Record an Android smoke route, then test boot and gameplay on the system driver and Turnip.
- Measure frame times, memory use, graphics correctness, audio and save/load behavior. Until then the profile is not a supported/playable claim.

Keep game dumps, keys, firmware, generated packs and files derived from the game outside this repository.

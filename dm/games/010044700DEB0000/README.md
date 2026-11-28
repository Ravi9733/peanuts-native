# Assassin's Creed IV: Black Flag — Android bring-up

- **Title ID:** `010044700DEB0000` (Black Flag base title; Rogue is a separate title).
- **Target:** Android native host, Vulkan path. This is not an iOS build.
- **Input expected:** the user's own extracted base-game dump, starting at version 1.0.0.
- **Status:** Android bring-up in progress; no playable Black Flag APK yet. Runtime shader-dump ingestion and manual-pair table support are present in `shader_split.py`; regression tests now cover their validation. The profile remains intentionally incomplete until the user's extracted base dump is surveyed.

## Bring-up plan

1. Survey the base dump and record the actual program metadata, module build IDs, SDK, memory layout, RomFS markers, and shader/archive formats.
2. Create `game.tsv` from the surveyed values; identify the game's engine and shader extraction path from evidence in the dump.
3. Add only verified Android/Vulkan compatibility changes and build a game pack from the user's local dump.
4. Validate boot stages, Vulkan rendering, audio, memory use, and gameplay on an Android device. Keep the profile marked bring-up until those checks pass.

## Shader coverage work\n\nThe splitter can ingest `DM_NVN_SHDUMP=<directory>` (or a `shdump/` directory beside the version's RomFS) as verified `<key>.ctl` + `<key>.code` pairs. It recomputes the shader key from the bytes and rejects interrupted or stale captures. Optional `pso_pairs_manual.tsv` rows are merged into generated supplemental pairs. Regression tests: `dm/gfx/tests/test_shader_split_dumps.py` and `dm/gfx/tests/test_shader_split_manual_pairs.py`.\n\n## Current blocker

The repository does not contain the game dump, and no game-specific profile should be fabricated from the title name alone. The first required artifact is the platform-independent survey generated from the user's extracted base dump. No NSP, keys, or game data belong in this repository.

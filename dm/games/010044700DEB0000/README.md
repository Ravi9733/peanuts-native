# Assassin's Creed IV: Black Flag — Android bring-up

- **Title ID:** `010044700DEB0000` (Black Flag base title; Rogue is a separate title).
- **Target:** Android native host, Vulkan path. This is not an iOS build.
- **Input:** the user's own extracted base-game NSP dump.
- **Status:** profile registered; Android bring-up remains incomplete. There is no playable Black Flag APK or successful device run yet.

## Verified base dump

- Main build ID: `85f5d5ab6187f60289071e09d41163e2`.
- SDK build ID: `3ae34e689d7a35f13cbf42bfd672af8b`; NintendoSDK 8.2.0.
- RTLD build ID: `285183cac95179371cc22cec3723f882` (handled by the loader, not listed as a game module).
- ExeFS modules: `main` and `sdk`.
- NPDM program ID matches the title ID; declared system resource is 0 MB.
- RomFS: 120 files, 28 Scimitar v27 `.forge` archives, 15 `.pck` audio archives, 65 `.bik`, 10 `.bk2`.
- Main imports include NVN; Havok and Wwise markers are present.

The current `game.tsv` profile uses the observed build IDs and the memory-layout guesser output. Memory values are provisional until runtime validation.

## Shader extraction result

The user's local `shader_split.py` run completed 171/171 scheduled jobs across 120 RomFS files and ExeFS main. It detected 33,147 NVN shader-stage records (10,813 pixel and 22,334 vertex). The local `shader_map.tsv` is 4.4 MB / 33,150 lines.

This confirms the Forge v27 archive read/decompression and stage-detection path reaches shader-like records. It does **not** establish successful NVN-to-SPIR-V translation or replay. The local `shader_answers.tsv` and `shader_pairs.tsv` currently contain headers only: zero compute answers and zero reviewed vertex/pixel pairs. The generated package and map remain on the user's device and are not committed here.

## Remaining release gates

1. **Vulkan shader library:** validate the extracted control/code records through `vk_android_build.py` using the Android translator and SPIR-V Tools validator. Establish vertex/pixel PSO pairs from evidence or runtime captures. Do not treat detection counts as a compiled library.
2. **Collection shell transition:** `dm/host/hle_oe.c` currently answers `nn::oe::TryPopLaunchParameter` with no parameter and logs/ignores `nn::oe::ExecuteProgram`. Black Flag must be launched from the Rebel Collection shell. Android needs a tested Activity/process restart bridge that persists and consumes launch parameters byte-for-byte. Do not re-enter `nxhost_main` in the same process.
3. **SDK 8.2 / NVN ABI:** audit the game's SDK 8.2 object layouts and calls against the host's ABI. The SDK build ID alone does not prove compatibility.
4. **Runtime/media:** validate Havok, Wwise/PCK audio, BIK/BK2 movies, input, save paths, and Android surface/lifecycle behaviour.
5. **Android build and device run:** include this title ID in the APK build (Gradle `-PnxGames=010044700DEB0000` or the project's equivalent build property), prepare the pack from the exact local dump, install on the target arm64 Vulkan device, and verify boot, rendered gameplay, audio, controls, memory use and stability.

The profile's registration removes the source profile lookup failure only in an APK that actually includes this title ID. It does not by itself remove every pack/readiness warning or make the game playable. Keep the status at bring-up until all release gates have evidence. Do not invent update/DLC build rows, shader pairs, or runtime offsets.

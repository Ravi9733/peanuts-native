# Destroy All Humans! (`01009E701356A000`)

## Status
This profile now follows the verified upstream Peanuts Native profile and merged `peanuts-kits` kit. The upstream maintainer tested update v1.0.1 (`v65536`) for multi-hour gameplay on a Samsung Galaxy S24 Ultra using Turnip 27.0.0-R2, reporting 59.8 fps median and no visual issues. That does **not** establish compatibility on this iQOO / Adreno device.

## Profile corrections
- Replaces the provisional shader map with the merged v1.0.0 and v1.0.1 map, including 389 version-specific optional shader keys.
- Adds the generated shader facts and verified supplemental shader pairs.
- Uses the verified grouping: `ShaderArchive-Global` as global and `ShaderArchive` as game.
- Sets baseline 2 and Unreal Engine texture pool to 1500 MB.
- Keeps the package and Android build on v1.0.1 (`v65536`).

## Tested upstream
- Samsung Galaxy S24 Ultra, Android 17, Snapdragon 8 Gen 3 / Adreno 750.
- Turnip 27.0.0-R2, Vulkan 1.4.367.
- v1.0.1: 59.8 fps median, multi-hour gameplay, no crashes or visual issues reported.
- The upstream System driver crashed at launch.

## Local device status
The iQOO log from 2026-12-28 still showed audio and Vulkan presentation but a black picture. The previous profile was explicitly provisional: 36,503 shader-map rows, no generated shader facts, and 32,991 shader-pair rows. The corrected profile must be rebuilt and retested on this device; no local success is claimed yet.

## Source
- Upstream profile: Peanuts Native PR #3570.
- Merged build kit: `davdxpx/peanuts-kits`, PR #197.

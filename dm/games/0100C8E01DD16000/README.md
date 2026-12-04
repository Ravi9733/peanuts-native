# Europa

- Title ID: `0100C8E01DD16000`
- Engine: Unreal Engine 4 (Switch)
- Graphics: NVN
- SDK: 17.5.0
- Build surveyed: base v0; main, subsdk0 and sdk module Build IDs are recorded in `game.tsv`

## Android bring-up

The Android profile and per-title native host are provisional. The profile uses a conservative Unreal memory layout that still needs validation on a phone. The PAK scan found 11,518 shader records and produced the generated scan tables outside this repository; four Oodle-compressed RomFS files could not be decoded by the available worker. No complete shader library is checked in, and no successful Android boot or Vulkan frame has been verified.

The profile is therefore `bring-up`, not playable. The on-device packer may perform a full scan from the user's dump; shader translation and first-boot behavior still require device testing.

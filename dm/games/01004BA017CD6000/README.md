# Biomutant — Android bring-up

- **Title ID:** `01004BA017CD6000`
- **Build:** update `v65536`; the NUP survey did not contain a display-version string.
- **Engine / graphics:** Unreal Engine 4 on NVN. The Android host replays NVN draws through Vulkan.
- **SDK:** 15.3.0.
- **Modules:** `main`, `subsdk0` (NintendoSDK_movie), `sdk`; `rtld` is supplied by the host.
- **Shaders:** Unreal shader-code archives in the base and update PAKs. The Android packer decodes them from the player's dump; the Termux prep script creates a union scan of both versions.
- **Memory:** 16 MiB NPDM system resource; 64 GiB alias region for Unreal's reserved address space; 3,285 MiB application pool. `mem_used` is currently a conservative 144 MiB estimate from the surveyed module segment sizes, not a measured post-rewrite value.

## Status

<badge>Android bring-up</badge>

The profile and generic-host registration are present, but no successful Android boot, rendered frame, audio session, or gameplay session has been verified. Treat the profile as provisional. First boot logs must be used to refine `mem_used`, any Unreal runtime settings, and any game-specific NSO patches. Do not advertise this as playable yet.

## Known input facts

The survey of update `65536` identified main build `4b86fc4fdf7b1a7030d23e7a861e343d`, SDK build `d5a1029a57d8cd4fdf4eacad87b0cfd0`, and `subsdk0` build `34577ede441d6dddaa1af845b7869356`. The RomFS contains the Unreal PAKs and the marker used by the launcher is `Biomutant/Content/Paks/Biomutant-Switch.pak`.

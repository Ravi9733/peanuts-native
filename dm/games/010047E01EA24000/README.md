# Star Overdrive — Android bring-up

Base title ID: `010047E01EA24000`
Update title ID: `010047E01EA24800`
User-provided update package: `v1.0.7`

## Status

**Bring-up started; not yet supported or validated.** This folder is a work log, not a playable profile.

No game-specific `game.tsv`, NSO patches, shader tables, or Vulkan prewarm data are added until the game's extracted dump has been surveyed. Do not add this title to the shipped games catalog or label it playable before the Android boot and rendering tests pass.

## Required next input

The NSP files alone are not enough for this repository's bring-up pipeline. The survey/build workflow consumes an extracted dump with:

- `base/exefs/`
- `base/romfs/`
- `updates/<version>/exefs/` (if present)
- `updates/<version>/romfs/` (if present)

Run the repository's survey on that dump for title ID `010047E01EA24000`. Keep the generated `010047E01EA24000_survey/survey.md` and the matching build logs. The survey is needed to identify the actual engine, executable build IDs, imports/services, shader source format, and required profile constants.

## Bring-up gates

1. Inspect the survey and identify the engine and graphics path from the files, not assumptions.
2. Add only evidence-backed profile constants and build-specific patches.
3. Complete shader extraction/translation for the game's actual shader format.
4. Build the Android package and capture the first-boot log.
5. Fix each reproducible CPU/HLE, memory, Vulkan, shader, audio, or input blocker.
6. Validate title/menu and an in-game scene on Android; only then promote the profile to playable/catalogued.

The base and update NSPs are user-owned inputs and are not committed to this repository.

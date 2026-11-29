# Star Overdrive — input and survey assessment

Base title ID: `010047E01EA24000`  
Update title ID: `010047E01EA24800`  
User-provided update version: `458752` (hex `0x70000`, reported as v1.0.7 by the user)

## What the repository can consume

The automatic survey in `scripts/build_ipa_from_nsp.py` requires an extracted dump folder. The expected flattened layout is:

```
<dump>/
  base/exefs/
  base/romfs/
  updates/458752/exefs/
  updates/458752/romfs/
```

The update RomFS must be the complete RomFS snapshot for that update, not a delta patch. The update's ExeFS may be absent if that update reuses the base executable; the packer resolves that case from the base.

The repository's `scripts/nsp_extract.py` is deliberately limited to NSP-Box plaintext NSPs (PFS0 with unsigned, unencrypted NCAs). It explicitly refuses encrypted retail NCAs and delta/patch content. It does not accept prod.keys and is not a retail NSP decryptor. Therefore, the user's two NSP files must not be assumed extractable by this script.

## Required next diagnostic

Before creating any game profile or changing host code:

1. Check each supplied NSP with the repository's read-only NSP inspector (`dm/tools/nsp.py <file.nsp>`).
2. If it identifies valid plaintext NSP-Box content, extract it with `scripts/nsp_extract.py` into a fresh dump folder and verify the package IDs and versions.
3. If it reports encrypted NCA / unsupported patch content, obtain a decrypted dump from the user's own console using a lawful dump workflow; do not try to bypass encryption or invent a profile.
4. Run `scripts/build_ipa_from_nsp.py <dump folder> --survey-only` (or the script's documented survey-only option) and retain the generated `010047E01EA24000_survey/survey.md` and logs.

## Support status

No engine, SDK, graphics API, shader container, module build ID, import set, or memory profile has been established for Star Overdrive yet. The game is **not supported** at this stage. A game-specific `game.tsv`, NSO patch, shader map, Vulkan prewarm table, or catalog entry must wait for the survey and subsequent Android validation.

This assessment records repository input constraints; it is not a playable profile or a claim that the game boots.

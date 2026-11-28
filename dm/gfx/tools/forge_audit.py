#!/usr/bin/env python3
"""Read-only audit of Scimitar v27 Forge indexes and a bounded sample of entries."""
import argparse
import mmap
import os
import sys
from pathlib import Path

TOOLS = Path(__file__).resolve().parent
sys.path.insert(0, str(TOOLS))
import forge


def audit(path, sample):
    with open(path, "rb") as f:
        if not os.fstat(f.fileno()).st_size:
            print(f"ERROR {path}: empty file")
            return
        with mmap.mmap(f.fileno(), 0, access=mmap.ACCESS_READ) as data:
            ver = forge.version(data, str(path))
            if ver != 27:
                print(f"SKIP {path}: Scimitar version {ver}, not v27")
                return
            rows = forge.entries(data, str(path))
            print(f"INDEX OK {path}: version={ver}, entries={len(rows):,}")
            named = [r for r in rows if any(k in r[2].lower() for k in ("shader", "material", "global", "template", "effect"))]
            for off, size, name in named[:12]:
                print(f"  NAME {name!r} offset=0x{off:x} size=0x{size:x}")
            # Sample the largest indexed entries first; do not decompress the whole archive.
            # Prioritize named shader/material/template/effect resources; fill remaining
            # slots with the largest entries. This tests likely shader-bearing assets,
            # not only large world/texture payloads.
            chosen, chosen_offsets = [], set()
            for entry in named + sorted(rows, key=lambda r: r[1], reverse=True):
                if entry[0] not in chosen_offsets:
                    chosen.append(entry)
                    chosen_offsets.add(entry[0])
                if len(chosen) >= sample:
                    break
            decoded_total = shader_total = block_total = 0
            for off, size, name in chosen:
                try:
                    chunks = forge.read(data, off, size, None, f"{path}:{name or hex(off)}", version=27)
                    block_total += len(chunks)
                    for blob in chunks:
                        decoded_total += len(blob)
                        shaders, malformed = forge.nvn_shaders(blob)
                        shader_total += len(shaders)
                        if shaders:
                            stages = {}
                            for _, control, code in shaders:
                                if code[:4] == forge.CS_MAGIC:
                                    stage = "cs"
                                elif code[:4] == forge.GFX_MAGIC and len(code) >= 0x34:
                                    slot = (int.from_bytes(code[0x30:0x34], "little") >> 10) & 0xF
                                    stage = {1: "vs", 2: "hs", 3: "ds", 4: "gs", 5: "ps"}.get(slot, f"unknown-{slot}")
                                else:
                                    stage = "unknown"
                                stages[stage] = stages.get(stage, 0) + 1
                            print(f"  SAMPLE {name!r}: blocks={len(chunks)} decoded={len(blob):,} NVN_shaders={len(shaders)} stages={stages}")
                        if malformed:
                            print(f"  SAMPLE NOTE {name!r}: {len(malformed)} control sections without a valid adjacent code area")
                except Exception as e:
                    print(f"  SAMPLE ERROR {name!r} offset=0x{off:x} size=0x{size:x}: {type(e).__name__}: {e}")
            print(f"  SAMPLE TOTAL: entries={len(chosen)} blocks={block_total} decoded_bytes={decoded_total:,} NVN_shaders={shader_total}")


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("romfs", type=Path, help="extracted RomFS directory")
    ap.add_argument("--sample", type=int, default=12, help="largest indexed entries to decode per archive (default: 12)")
    args = ap.parse_args()
    files = sorted(p for p in args.romfs.rglob("*.forge") if p.is_file())
    if not files:
        raise SystemExit(f"No .forge files found under {args.romfs}")
    print(f"Found {len(files)} .forge archives")
    for path in files:
        try:
            audit(path, max(1, args.sample))
        except Exception as e:
            print(f"ARCHIVE ERROR {path}: {type(e).__name__}: {e}")


if __name__ == "__main__":
    main()

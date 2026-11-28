#!/usr/bin/env python3
"""Read-only audit of Scimitar v27 Forge indexes and a bounded sample of entries."""
import argparse
import mmap
import os
import struct
import sys
from pathlib import Path

TOOLS = Path(__file__).resolve().parent
sys.path.insert(0, str(TOOLS))
import forge


def bnsh_stages(blob):
    """Count bounded BNSH stage descriptors in a decoded v27 entry."""
    stages = ("vs", "hs", "ds", "gs", "ps", "cs")
    counts = {}
    pos = 0
    while True:
        base = blob.find(b"BNSH\\0\\0\\0\\0", pos)
        if base < 0:
            break
        pos = base + 8
        if base + 0x84 > len(blob) or blob[base + 0x60:base + 0x64] != b"grsc":
            continue
        total = struct.unpack_from("<I", blob, base + 0x1c)[0]
        nvar, pvar = struct.unpack_from("<IQ", blob, base + 0x7c)
        if total < 0x84 or base + total > len(blob) or nvar > 100000 or pvar > total:
            continue
        for variation in range(nvar):
            at = base + pvar + 0x40 * variation + 0x10
            if at + 8 > base + total:
                break
            prog = struct.unpack_from("<Q", blob, at)[0]
            if not prog or prog + 8 + 6 * 8 > total:
                continue
            for slot, stage in enumerate(stages):
                sc = struct.unpack_from("<Q", blob, base + prog + 8 + 8 * slot)[0]
                if not sc or sc + 0x20 > total:
                    continue
                pctl, pcode, ncode, nctl = struct.unpack_from("<QQII", blob, base + sc + 8)
                if (nctl < 0x24 or ncode == 0 or pctl + nctl > total or
                        pcode + ncode > total):
                    continue
                ctl = blob[base + pctl:base + pctl + nctl]
                code = blob[base + pcode:base + pcode + ncode]
                if ctl[:4] != forge.CTL_MAGIC or len(ctl) < 0x24:
                    continue
                if stage == "cs":
                    if code[:4] not in (forge.CS_MAGIC, forge.GFX_MAGIC):
                        continue
                elif code[:4] != forge.GFX_MAGIC or len(code) < 0x34:
                    continue
                counts[stage] = counts.get(stage, 0) + 1
    return counts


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
                        stages = bnsh_stages(blob)
                        count = sum(stages.values())
                        shader_total += count
                        if count:
                            print(f"  SAMPLE {name!r}: blocks={len(chunks)} decoded={len(blob):,} NVN_shaders={count} stages={stages}")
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

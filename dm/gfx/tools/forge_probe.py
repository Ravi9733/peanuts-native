#!/usr/bin/env python3
"""Read-only first-pass scanner for Ubisoft AnvilNext .forge archives.

This does not unpack or decode Forge resources. It reports embedded signatures and
candidate compression-frame offsets so a game-specific parser can be based on
observed bytes rather than guessed archive layouts.
"""
from __future__ import annotations

import argparse
import mmap
import os
import sys
from pathlib import Path

# Exact byte signatures only. Generic zlib signatures are intentionally omitted:
# they are too common in arbitrary binary data to be useful as archive evidence.
MAGICS = (
    (b"BNSH\0\0\0\0", "BNSH"),
    (b"BAHS", "BAHS"),
    (b"SCNE", "NintendoWare_SCNE"),
    (b"SARC", "SARC"),
    (b"Yaz0", "Yaz0"),
    (bytes.fromhex("28b52ffd"), "Zstd_frame"),
    (bytes.fromhex("04224d18"), "LZ4_frame"),
    (b"BKHD", "Wwise_BKHD"),
    (b"RIFF", "RIFF"),
    (b"OggS", "OggS"),
)

def occurrences(data: mmap.mmap, needle: bytes):
    pos = 0
    while True:
        pos = data.find(needle, pos)
        if pos < 0:
            return
        yield pos
        pos += 1

def scan_file(path: Path):
    size = path.stat().st_size
    if not size:
        return
    with path.open("rb") as f:
        with mmap.mmap(f.fileno(), 0, access=mmap.ACCESS_READ) as data:
            for needle, label in MAGICS:
                for offset in occurrences(data, needle):
                    yield (path, size, offset, label, needle.hex())

def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("root", type=Path, help="extracted RomFS root or folder containing .forge files")
    ap.add_argument("--all-files", action="store_true", help="scan every regular file, not only .forge")
    ap.add_argument("--limit", type=int, default=0, help="maximum signatures reported per file (0 = unlimited)")
    args = ap.parse_args(argv)
    root = args.root
    if not root.exists():
        ap.error(f"not found: {root}")
    files = sorted(p for p in root.rglob("*") if p.is_file() and (args.all_files or p.suffix.lower() == ".forge"))
    print("file\tsize_bytes\toffset_hex\toffset_dec\tsignature\thex")
    total = 0
    for path in files:
        try:
            count = 0
            for p, size, off, label, hx in scan_file(path):
                print(f"{p}\t{size}\t0x{off:x}\t{off}\t{label}\t{hx}")
                total += 1
                count += 1
                if args.limit and count >= args.limit:
                    break
        except (OSError, ValueError) as e:
            print(f"[scan-error] {path}: {e}", file=sys.stderr)
    print(f"[forge-probe] files={len(files)} signatures={total}", file=sys.stderr)
    return 0

if __name__ == "__main__":
    raise SystemExit(main())

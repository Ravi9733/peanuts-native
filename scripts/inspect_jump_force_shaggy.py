#!/usr/bin/env python3
"""Inspect Jump Force's Switch Unreal PAK indexes inside a .nup without extracting the game."""
import argparse
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "dm" / "gfx" / "tools"))
sys.path.insert(0, str(ROOT / "dm" / "tools"))
import nup
import uepak


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("nup_file", type=Path)
    ap.add_argument("--selector", help="NUP package selector (default: newest update, else base)")
    args = ap.parse_args()

    container = nup.open_nup(str(args.nup_file))
    selectors = [p.selector for p in container.packages if p.selector]
    if not selectors:
        raise SystemExit("NUP has no base/update game package")
    selector = args.selector
    if selector is None:
        updates = sorted((s for s in selectors if s.startswith("update/")), key=lambda s: int(s.split("/", 1)[1]))
        selector = updates[-1] if updates else ("base" if "base" in selectors else selectors[0])
    if selector not in selectors:
        raise SystemExit(f"package {selector!r} not found; available: {', '.join(selectors)}")

    romfs = f"{args.nup_file.resolve()}:{selector}/romfs"
    main_nso = f"{args.nup_file.resolve()}:{selector}/exefs/main"
    pak_paths = uepak.paks(romfs)
    print(f"NUP: {args.nup_file}")
    print(f"Package: {selector}")
    print(f"Unreal PAK files: {len(pak_paths)}")
    keys = uepak.Keys([main_nso])
    found = 0
    for path in pak_paths:
        try:
            key = keys(path)
            pak = uepak.Pak(path, key)
            matching = [name for name in pak.files if "chr0010" in name.lower()]
            found += len(matching)
            print(f"PAK: {os.path.basename(path)}")
            print(f"  version={pak.version} encrypted_index={'yes' if key else 'no'} entries={len(pak.files)} chr0010_entries={len(matching)}")
            for name in matching[:12]:
                print(f"  {name}")
            if len(matching) > 12:
                print(f"  ... {len(matching) - 12} more chr0010 entries")
        except Exception as e:
            print(f"PAK: {os.path.basename(path)}")
            print(f"  ERROR: {type(e).__name__}: {e}")
    print(f"Total chr0010 entries across readable PAKs: {found}")


if __name__ == "__main__":
    main()

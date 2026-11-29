#!/usr/bin/env python3
"""Read-only inventory of Unreal IoStore TOCs; does not decrypt or extract game data.

Usage:
    python scripts/inspect_unreal_iostore.py <RomFS directory>

This reports TOC metadata, chunk-type counts, directory-index names and shader
library chunk IDs. It intentionally does not call Toc.read(), so it does not
need an Oodle decoder or encryption key.
"""
import argparse
import collections
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "dm", "gfx", "tools"))
import uepak  # noqa: E402


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("romfs", help="extracted RomFS directory")
    args = parser.parse_args()
    romfs = os.path.abspath(args.romfs)
    if not os.path.isdir(romfs):
        parser.error(f"not a directory: {romfs}")

    names = uepak.archive_names(romfs)
    print(f"RomFS: {romfs}")
    print("Shader archive names from manifests:")
    for name in names:
        print(f"  {name}")

    paths = sorted(
        os.path.join(dp, f)
        for dp, _, files in os.walk(romfs)
        for f in files
        if f.lower().endswith(".utoc")
    )
    if not paths:
        print("No .utoc containers found.")
        return 0

    for path in paths:
        rel = os.path.relpath(path, romfs).replace(os.sep, "/")
        try:
            toc = uepak.Toc(path)
            counts = collections.Counter(chunk[11] for chunk in toc.ids)
            file_names = toc.names()
        except (OSError, ValueError, struct.error) as exc:
            print(f"\n[{rel}] ERROR: {exc}")
            continue

        size = os.path.getsize(path)
        print(f"\n[{rel}]")
        print(
            f"  bytes={size} TOC_version={toc.version} "
            f"chunks={len(toc.ids)} blocks={len(toc.blocks)} "
            f"block_size={toc.block_size} encrypted={bool(toc.encrypted)} "
            f"partitions={toc.parts}"
        )
        print(f"  compression_methods={toc.methods or ['(stored only)']}")
        print(f"  directory_index={'yes' if toc.dir_index else 'no'} "
              f"named_chunks={len(file_names)}")
        print("  chunk_type_counts=" + ", ".join(
            f"{kind}:{count}" for kind, count in sorted(counts.items())
        ))
        print(f"  export_bundle_chunks={len(toc.export_bundles())}")

        if toc.version >= 4:
            for kind, label in (
                (uepak.IO_SHADER_LIBRARY, "shader_library"),
                (uepak.IO_SHADER_CODE, "shader_code"),
            ):
                indices = toc.of_type(kind)
                print(f"  {label}_chunks={len(indices)}")
                if kind == uepak.IO_SHADER_LIBRARY:
                    for i in indices:
                        archive = uepak.io_library_name(toc, i, names)
                        print(
                            f"    index={i} id={toc.ids[i].hex()} "
                            f"name={archive} "
                            f"raw_bytes={toc.ranges[i][1]} "
                            f"directory_name={file_names.get(i, '-')}"
                        )
        else:
            print("  shader_chunk_types=not_exposed_by_this_TOC_version")
    return 0


if __name__ == "__main__":
    try:
        import struct
        raise SystemExit(main())
    except (OSError, ValueError, struct.error) as exc:
        raise SystemExit(f"[ERROR] {exc}")

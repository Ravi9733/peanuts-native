#!/usr/bin/env python3
"""Read-only World War Z Switch PAK/SDC inventory for Peanuts Native.

Usage:
  python3 scripts/wwz_diagnose.py [World\ War\ Z.nup | extracted-romfs-folder]

This never extracts, edits, or deletes game data. For a NUP it reads the selected
RomFS in place through dm/tools/romfs.py and inspects ZIP central directories only.
"""
from __future__ import annotations

import os
import struct
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "dm" / "tools"))
import romfs  # noqa: E402


def find_input() -> Path | None:
    if len(sys.argv) > 1:
        return Path(sys.argv[1]).expanduser()
    candidates = [
        Path.home() / "storage/shared/Download/Swtich Game/World War Z/World War Z.nup",
        Path("/storage/emulated/0/Download/Swtich Game/World War Z/World War Z.nup"),
        Path.home() / "storage/shared/Download/Swtich Game/World War Z",
        Path("/storage/emulated/0/Download/Swtich Game/World War Z"),
    ]
    return next((p for p in candidates if p.exists()), None)


def choose_romfs(source: Path) -> str:
    if source.is_dir():
        if not (source / "preload" / "paks").is_dir():
            raise RuntimeError(f"{source} does not contain preload/paks")
        return str(source)
    if not source.is_file():
        raise RuntimeError(f"Input does not exist: {source}")
    if source.suffix.lower() not in (".nup", ".nsp"):
        raise RuntimeError("Input must be a NUP/NSP file or extracted RomFS directory")

    import nup
    package_file = nup.open_nup(str(source))
    packages = package_file.packages
    print("NUP packages:")
    for p in packages:
        print(f"  {p.selector or 'unknown'}  title={p.title_id:016X}  v{p.version}  romfs={'yes' if p.romfs != nup.NONE else 'no'}")
    selected = next((p for p in packages if p.selector == "update/458752" and p.romfs != nup.NONE), None)
    if selected is None:
        selected = next((p for p in packages if p.title_id == 0x010099F013898000 and p.romfs != nup.NONE), None)
    if selected is None:
        selected = next((p for p in packages if p.romfs != nup.NONE), None)
    if selected is None:
        raise RuntimeError("No package with a RomFS was found in this NUP")
    print(f"Using RomFS: {selected.selector}")
    return f"{source}:{selected.selector}/romfs"


def raw_member_prefix(archive, info, count=64):
    """Read bytes at the member's stored payload offset without decoding it."""
    fp = archive.fp
    fp.seek(info.header_offset)
    header = fp.read(30)
    if len(header) != 30 or header[:4] != b"PK\x03\x04":
        return b"", "invalid local ZIP header"
    name_len, extra_len = struct.unpack_from("<HH", header, 26)
    data_offset = info.header_offset + 30 + name_len + extra_len
    fp.seek(data_offset)
    return fp.read(min(count, info.compress_size)), f"payload_offset=0x{data_offset:x}"


def inspect_pak(path: str, rel: str):
    try:
        with romfs.open(path, "rb") as source:
            with zipfile.ZipFile(source) as archive:
                entries = [i for i in archive.infolist() if not i.is_dir()]
                sdc = [i for i in entries if i.filename.lower().endswith(".sdc")]
                print(f"PAK /{rel}: {len(entries)} files, {len(sdc)} SDC")
                for info in sdc[:12]:
                    raw, where = raw_member_prefix(archive, info)
                    decoded = b""
                    decode_note = "not decoded"
                    # Standard ZIP stored/deflate members are safe to peek. A stored
                    # member with unequal sizes is a game-specific packed stream;
                    # do not pass it to the unrelated Star Fox LZ4 decoder.
                    if info.compress_type == zipfile.ZIP_STORED and info.compress_size == info.file_size:
                        decoded, decode_note = raw[:64], "stored/raw"
                    elif info.compress_type == zipfile.ZIP_DEFLATED:
                        try:
                            with archive.open(info, "r") as member:
                                decoded = member.read(64)
                            decode_note = "ZIP deflate"
                        except Exception as exc:
                            decode_note = f"deflate peek failed: {type(exc).__name__}: {exc}"
                    elif info.compress_type == zipfile.ZIP_STORED and info.compress_size != info.file_size:
                        decode_note = "stored ZIP entry with unequal sizes (custom packed stream suspected)"
                    prefix = decoded or raw
                    words = struct.unpack("<4I", prefix[:16]) if len(prefix) >= 16 else ()
                    print(f"  SDC: {info.filename}")
                    print(f"    zip_method={info.compress_type} packed={info.compress_size} unpacked={info.file_size} {where}")
                    print(f"    decode={decode_note}")
                    print(f"    prefix={prefix[:64].hex(' ')}")
                    if words:
                        print("    first_u32=" + " ".join(f"0x{x:08x}" for x in words))
                return len(sdc)
    except Exception as exc:
        print(f"PAK /{rel}: cannot read ZIP directory: {type(exc).__name__}: {exc}")
        return 0


def main():
    source = find_input()
    if source is None:
        raise RuntimeError("World War Z NUP/RomFS not found. Pass its path as the first argument.")
    source = source.resolve()
    print("World War Z read-only diagnostic")
    print(f"Input: {source}")
    romfs_root = choose_romfs(source)

    pak_files = []
    for directory, _, files in romfs.os.walk(romfs_root):
        for name in files:
            if name.lower().endswith(".pak"):
                full = os.path.join(directory, name)
                rel = full[len(romfs_root):].lstrip("/")
                pak_files.append((full, rel))
    pak_files.sort(key=lambda item: item[1].lower())
    print(f"\nFound {len(pak_files)} PAK files")
    total_sdc = 0
    for full, rel in pak_files:
        if rel.lower().endswith("/initial.pak") or rel.lower() == "initial.pak":
            total_sdc += inspect_pak(full, rel)
    if total_sdc == 0:
        print("\nNo SDC member was decoded from initial.pak.")
        print("If initial.pak was not listed above, check whether the selected RomFS contains preload/paks/client/initial.pak.")
    print("\nDiagnostic finished. Original NUP/game files were only read; nothing was extracted or modified.")


if __name__ == "__main__":
    try:
        main()
    except (OSError, RuntimeError, ValueError, zipfile.BadZipFile) as exc:
        print(f"[ERROR] {exc}", file=sys.stderr)
        sys.exit(1)

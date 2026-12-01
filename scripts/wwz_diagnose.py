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
import zlib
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


def read_stored_member(archive, info):
    """Read a ZIP_STORED member's exact on-disk bytes, ignoring ZIP size quirks."""
    fp = archive.fp
    fp.seek(info.header_offset)
    header = fp.read(30)
    if len(header) != 30 or header[:4] != b"PK\\x03\\x04":
        raise ValueError("invalid local ZIP header")
    name_len, extra_len = struct.unpack_from("<HH", header, 26)
    fp.seek(info.header_offset + 30 + name_len + extra_len)
    data = fp.read(info.compress_size)
    if len(data) != info.compress_size:
        raise ValueError("truncated ZIP member")
    return data


def inspect_sdc(data: bytes, label: str):
    """Parse the documented Swarm SDC group table and validate each zlib block."""
    if len(data) < 16:
        raise ValueError("SDC shorter than header")
    groups, entries_total, bulk_size, sanity = struct.unpack_from("<4I", data, 0)
    if not groups or groups > 100000 or entries_total > 10000000:
        raise ValueError(f"implausible header groups={groups} entries={entries_total}")
    pos = 16
    table = []
    counted = 0
    for gi in range(groups):
        if pos + 8 > len(data):
            raise ValueError(f"group {gi}: truncated group header at 0x{pos:x}")
        packed_size, entry_count = struct.unpack_from("<2I", data, pos)
        pos += 8
        if entry_count > entries_total or counted + entry_count > entries_total:
            raise ValueError(f"group {gi}: invalid entry count {entry_count}")
        group_entries = []
        for ei in range(entry_count):
            if pos + 12 > len(data):
                raise ValueError(f"group {gi} entry {ei}: truncated entry header")
            key, raw_size, string_len = struct.unpack_from("<3I", data, pos)
            pos += 12
            if string_len > len(data) - pos:
                raise ValueError(f"group {gi} entry {ei}: invalid string length {string_len}")
            name = data[pos:pos + string_len]
            pos += string_len
            group_entries.append((key, raw_size, name))
        table.append((packed_size, group_entries))
        counted += entry_count
    if counted != entries_total:
        raise ValueError(f"header says {entries_total} entries, table has {counted}")
    bulk_start = pos
    packed_sum = sum(n for n, _ in table)
    if packed_sum != bulk_size:
        raise ValueError(f"header bulk size {bulk_size}, group sizes sum to {packed_sum}")
    if bulk_start + packed_sum > len(data):
        raise ValueError("group bulk data runs past end of SDC")
    stats = {"groups": groups, "entries": entries_total, "compressed": packed_sum,
             "inflated": 0, "shaders": 0, "four_byte": 0, "magic": {}, "leftover": 0}
    cursor = bulk_start
    for gi, (packed_size, group_entries) in enumerate(table):
        packed = data[cursor:cursor + packed_size]
        cursor += packed_size
        try:
            decoded = zlib.decompress(packed)
        except zlib.error as exc:
            raise ValueError(f"group {gi}: zlib failed: {exc}") from exc
        stats["inflated"] += len(decoded)
        off = 0
        for key, raw_size, name in group_entries:
            if raw_size > len(decoded) - off:
                raise ValueError(f"group {gi}: entry 0x{key:08x} size {raw_size} exceeds decoded block")
            item = decoded[off:off + raw_size]
            off += raw_size
            if raw_size == 4:
                stats["four_byte"] += 1
            if item:
                magic = item[:4].hex()
                stats["magic"][magic] = stats["magic"].get(magic, 0) + 1
                # DXBC, SPIR-V and common NVIDIA/NVN-like binary markers are counted
                # for inventory only; this does not assume they are directly usable.
                if item[:4] in (b"DXBC", b"DXIL", b"\\x03\\x02#\\x07"):
                    stats["shaders"] += 1
        if off > len(decoded):
            raise ValueError(f"group {gi}: decoded data underflow")
        stats["leftover"] += len(decoded) - off
    if cursor != bulk_start + bulk_size:
        raise ValueError("internal SDC payload accounting mismatch")
    common = sorted(stats["magic"].items(), key=lambda kv: (-kv[1], kv[0]))[:8]
    stats["common_magic"] = common
    return stats


def inspect_pak(path: str, rel: str):
    try:
        with romfs.open(path, "rb") as source:
            with zipfile.ZipFile(source) as archive:
                entries = [i for i in archive.infolist() if not i.is_dir()]
                sdc = [i for i in entries if i.filename.lower().endswith(".sdc")]
                print(f"PAK /{rel}: {len(entries)} files, {len(sdc)} SDC")
                for info in sdc:
                    print(f"  SDC: {info.filename}")
                    print(f"    zip_method={info.compress_type} packed={info.compress_size} unpacked={info.file_size}")
                    try:
                        if info.compress_type == zipfile.ZIP_STORED:
                            raw_data = read_stored_member(archive, info)
                        elif info.compress_type == zipfile.ZIP_DEFLATED:
                            with archive.open(info, "r") as member:
                                raw_data = member.read()
                        else:
                            raise ValueError(f"unsupported ZIP method {info.compress_type}")
                        print(f"    raw_prefix={raw_data[:32].hex(' ')}")
                        result = inspect_sdc(raw_data, info.filename)
                        print("    SDC OK: groups={groups} entries={entries} compressed={compressed} inflated={inflated} 4-byte-records={four_byte} leftover={leftover}".format(**result))
                        print("    common_record_magic=" + ", ".join(f"{m}:{n}" for m, n in result["common_magic"]))
                        print(f"    recognized_magic_records={result['shaders']}")
                    except Exception as exc:
                        print(f"    SDC parse failed: {type(exc).__name__}: {exc}")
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

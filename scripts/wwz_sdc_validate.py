#!/usr/bin/env python3
"""Validate embedded World War Z Switch SDC shader records with Peanuts' native shader checks."""
from __future__ import annotations
import collections, os, struct, zipfile, zlib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
import sys
os.environ.setdefault("DM_GAME", "010099F013898000")
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))
import wwz_diagnose as diag
from dm.gfx.tools import shader_split as ss

CTL, GFX, CS = ss.CTL_MAGIC, ss.GFX_MAGIC, ss.CS_MAGIC
TARGETS = ("common_nx64_base.sdc", "nx64_glt.sdc", "geom_collector.sdc", "compute.sdc")

def sdc_records(data):
    if len(data) < 16:
        raise ValueError("short SDC header")
    ng, total, bulk, sanity = struct.unpack_from("<4I", data)
    p, seen, groups = 16, 0, []
    for _ in range(ng):
        packed, count = struct.unpack_from("<2I", data, p); p += 8
        rows = []
        for _ in range(count):
            key, size, n = struct.unpack_from("<3I", data, p); p += 12
            if n > len(data) - p:
                raise ValueError("SDC name outside table")
            name = data[p:p+n].decode("utf-8", "replace"); p += n
            rows.append((key, size, name))
        groups.append((packed, rows)); seen += count
    if seen != total or sum(x[0] for x in groups) != bulk:
        raise ValueError("SDC table totals mismatch")
    cursor = p
    for gi, (packed, rows) in enumerate(groups):
        block = zlib.decompress(data[cursor:cursor+packed]); cursor += packed
        off = 0
        for key, size, name in rows:
            if size > len(block)-off:
                raise ValueError(f"group {gi} record exceeds decompressed block")
            yield gi, key, name, block[off:off+size]
            off += size
        if off != len(block):
            raise ValueError(f"group {gi} has {len(block)-off} unused bytes")

def validate_record(blob, label):
    found, rejected = [], collections.Counter()
    pos = 0
    while True:
        c = blob.find(CTL, pos)
        if c < 0: break
        pos = c + 4
        if c + 0x708 > len(blob):
            rejected["short control header"] += 1; continue
        nctl = struct.unpack_from("<I", blob, c + 0x20)[0]
        ncode = struct.unpack_from("<I", blob, c + 0x704)[0]
        if nctl < 0x760 or nctl & 3:
            rejected["control length out of supported range"] += 1; continue
        if not ncode or c + nctl + ncode > len(blob):
            rejected["code length/out of record bounds"] += 1; continue
        ctl, code = blob[c:c+nctl], blob[c+nctl:c+nctl+ncode]
        st = ss.glslc_stage(ctl, code)
        if not st:
            rejected["unknown shader stage or code header"] += 1; continue
        why = ss.check(label, st, ctl, code)
        if why:
            rejected[why] += 1; continue
        found.append((st, nctl, ncode, c))
    return found, rejected

def main():
    source = diag.find_input()
    if source is None: raise RuntimeError("World War Z NUP/RomFS not found")
    root = diag.choose_romfs(source.resolve())
    totals, stages, rejected, found_names = collections.Counter(), collections.Counter(), collections.Counter(), set()
    for directory, _, files in diag.romfs.os.walk(root):
        for fn in files:
            if not fn.lower().endswith(".pak"): continue
            path = os.path.join(directory, fn)
            try:
                with diag.romfs.open(path, "rb") as src, zipfile.ZipFile(src) as z:
                    for info in z.infolist():
                        low = info.filename.lower()
                        if not low.endswith(".sdc") or not any(t in low for t in TARGETS): continue
                        data = diag.read_stored_member(z, info) if info.compress_type == zipfile.ZIP_STORED else z.read(info)
                        label = f"{fn}:{info.filename}"
                        count = 0
                        for gi, key, name, record in sdc_records(data):
                            ok, bad = validate_record(record, label)
                            totals["records"] += 1
                            totals["valid_shader_records"] += len(ok)
                            totals["rejected_candidates"] += sum(bad.values())
                            rejected.update(bad)
                            for st, nctl, ncode, off in ok:
                                stages[st] += 1; count += 1
                                if totals["valid_shader_records"] <= 25:
                                    print(f"VALID {label} group={gi} key={key:08x} name={name!r} stage={st} record_off=0x{off:x} ctl=0x{nctl:x} code=0x{ncode:x}")
                        print(f"SDC {label}: {count} validated shaders")
                        found_names.add(low.rsplit("/", 1)[-1])
            except Exception as e:
                print(f"PAK READ WARNING {path}: {type(e).__name__}: {e}")
    print("\n===== VALIDATION SUMMARY =====")
    print(dict(totals))
    print("STAGES:", dict(stages))
    print("REJECTIONS:", dict(rejected))
    print("SDC names found:", ", ".join(sorted(found_names)))
    print("Validation is read-only; no game files or source dump changed.")

if __name__ == "__main__":
    main()

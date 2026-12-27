#!/usr/bin/env python3
# CI trigger: World War Z Android APK workflow.
"""Read-only detailed inventory of World War Z Switch SDC payload records."""
from __future__ import annotations
import collections, os, struct, sys, zipfile, zlib
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
import wwz_diagnose as diag

def inspect(data, label):
    if len(data) < 16: raise ValueError('short SDC')
    ng, total, bulk, sanity = struct.unpack_from('<4I', data)
    p, seen, groups = 16, 0, []
    for gi in range(ng):
        packed, count = struct.unpack_from('<2I', data, p); p += 8
        rows = []
        for ei in range(count):
            key, size, n = struct.unpack_from('<3I', data, p); p += 12
            name = data[p:p+n].decode('utf-8', 'replace'); p += n
            rows.append((key, size, name))
        groups.append((packed, rows)); seen += count
    if seen != total or sum(x[0] for x in groups) != bulk: raise ValueError('SDC table mismatch')
    cursor, allrows, magic = p, [], collections.Counter()
    for gi, (packed, rows) in enumerate(groups):
        block = zlib.decompress(data[cursor:cursor+packed]); cursor += packed; off = 0
        for key, size, name in rows:
            if size > len(block)-off: raise ValueError(f'group {gi} record exceeds block')
            b = block[off:off+size]; off += size
            if b: magic[b[:8].hex()] += 1
            allrows.append((size, key, name, b, gi))
        if off != len(block):
            print(f'WARN {label} group={gi} unused={len(block)-off}')
    print(f'\n=== {label}: {ng} groups, {total} records, {len(allrows)} records ===')
    print('COMMON FIRST 8 BYTES:', magic.most_common(20))
    print('MAGIC COUNTS:', {m:sum(1 for _,_,_,b,_ in allrows if b.startswith(bytes.fromhex(m))) for m in ('4c534c47','4e564e32','44584243','4458494c','03022307')})
    print('LARGEST RECORDS (size | group | key | name | first 64 bytes):')
    for size,key,name,b,gi in sorted(allrows, reverse=True, key=lambda x:x[0])[:35]:
        print(f'{size:9d} | {gi:5d} | {key:08x} | {name[:140]} | {b[:64].hex(" ")}')
    # Look for Peanuts/NVN shader structures anywhere inside a record, not only at byte zero.
    signatures = {
        'CTL_MAGIC': bytes.fromhex('34127698'),
        'GFX_MAGIC': bytes.fromhex('78563412'),
        'CS_MAGIC': bytes.fromhex('79563412'),
        'BTCDBTCD': b'BTCDBTCD',
        'SPIRV': bytes.fromhex('03022307'),
        'DXBC': b'DXBC', 'DXIL': b'DXIL',
        'NVN2': b'NVN2', 'GLSLG': b'GLSLG',
    }
    hits = collections.Counter()
    examples = []
    for size,key,name,b,gi in allrows:
        for sig, needle in signatures.items():
            start = 0
            while True:
                at = b.find(needle, start)
                if at < 0: break
                hits[sig] += 1
                if len(examples) < 80:
                    examples.append((sig, size, gi, key, name, at, b[max(0,at-16):at+32].hex(' ')))
                start = at + 1
    print('EMBEDDED SIGNATURE COUNTS:', dict(hits))
    print('EMBEDDED SIGNATURE EXAMPLES (type | size | group | key | name | offset | context):')
    for sig,size,gi,key,name,at,context in examples:
        print(f'{sig:10s} | {size:9d} | {gi:5d} | {key:08x} | {name[:100]} | 0x{at:x} | {context}')
    print('NAMED SAMPLES:')
    for size,key,name,b,gi in [r for r in allrows if any(t in r[2].lower() for t in ('shader','global','vertex','pixel','compute','material'))][:30]:
        print(f'{size:8d} | {name[:160]} | {b[:48].hex(" ")}')

def main():
    source = diag.find_input()
    if source is None: raise RuntimeError('World War Z NUP/RomFS not found')
    root = diag.choose_romfs(source.resolve())
    targets = ('common_nx64_base.sdc','nx64_glt.sdc','geom_collector.sdc','compute.sdc')
    found = set()
    for directory, _, files in diag.romfs.os.walk(root):
        for fn in files:
            if not fn.lower().endswith('.pak'): continue
            path = os.path.join(directory, fn)
            try:
                with diag.romfs.open(path, 'rb') as src, zipfile.ZipFile(src) as z:
                    for info in z.infolist():
                        low = info.filename.lower()
                        if not low.endswith('.sdc') or not any(t in low for t in targets): continue
                        if info.compress_type == zipfile.ZIP_STORED: data = diag.read_stored_member(z, info)
                        else: data = z.read(info)
                        label = f'{fn}:{info.filename}'
                        inspect(data, label); found.add(low.rsplit('/',1)[-1])
            except Exception as e:
                print(f'PAK READ WARNING {path}: {type(e).__name__}: {e}')
    missing = set(targets) - found
    if missing: print('NOT FOUND:', ', '.join(sorted(missing)))
    print('\nRead-only inspection complete; original NUP and game data unchanged.')
if __name__ == '__main__':
    main()
# CI trigger: retry the corrected WWZ Android SDK workflow.

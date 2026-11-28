"""Focused regression tests for Ubisoft Scimitar Forge v27 parsing."""
import struct
import sys
from pathlib import Path
import unittest

TOOLS = Path(__file__).resolve().parents[1] / "tools"
sys.path.insert(0, str(TOOLS))
import forge


def make_v27(entries):
    """Build a minimal v27 archive: entries are (name, payload)."""
    count = len(entries)
    header = 0x20
    table = header + 0x30
    index = table + 0x30
    names = index + 20 * count
    data_at = names + 0xc0 * count
    out = bytearray(forge.MAGIC + struct.pack("<Iq", 27, header))
    out += bytes(header - len(out))
    out += struct.pack("<IIqqII", count, 1, 0, -1, 5000, 1)
    out += bytes(4) + struct.pack("<q", table)
    out += bytes(4)  # align the first table header at its declared 0x50 offset
    out += struct.pack("<IIqqIIqq", count, 1, index, -1, 0, 4999, names, data_at)
    offsets = []
    cursor = data_at
    for _, payload in entries:
        offsets.append(cursor)
        cursor += len(payload)
    for (_, payload), offset in zip(entries, offsets):
        out += struct.pack("<QQI", offset, 0x100000000, len(payload))
    for name, payload in entries:
        record = struct.pack("<IQ", len(payload), 0x1234) + bytes(forge.NAME_AT - 12) + name.encode()
        out += record + bytes(0xc0 - len(record))
    for _, payload in entries:
        out += payload
    return bytes(out)


class ForgeV27Tests(unittest.TestCase):
    def test_version_and_indexed_names(self):
        raw = make_v27([("GlobalMeta", b"meta"), ("TitleMat", b"material-data")])
        self.assertEqual(forge.version(raw), 27)
        rows = forge.entries(raw, "fixture.forge")
        self.assertEqual([name for _, _, name in rows], ["GlobalMeta", "TitleMat"])
        for (off, size, _), expected in zip(rows, (b"meta", b"material-data")):
            self.assertEqual(raw[off:off + size], expected)

    def test_rejects_truncated_entry(self):
        raw = make_v27([("TitleMat", b"material-data")])
        with self.assertRaises(ValueError):
            forge.entries(raw[:-1], "truncated.forge")


if __name__ == "__main__":
    unittest.main()

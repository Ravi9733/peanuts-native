"""Runtime shader dump ingestion: only complete, hash-verified pairs enter a shader map."""
import hashlib
import os
import shutil
import struct
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import shader_split as split

CTL_LEN = 0x880


def shader_pair(stage="ps", code_len=0x80):
    ctl = bytearray(CTL_LEN)
    struct.pack_into("<I", ctl, 0, 0x98761234)
    struct.pack_into("<I", ctl, 0x20, CTL_LEN)
    struct.pack_into("<I", ctl, 0x704, code_len)
    code = bytearray(code_len)
    if stage == "cs":
        struct.pack_into("<I", code, 0, 0x12345679)
    else:
        struct.pack_into("<I", code, 0, 0x12345678)
        struct.pack_into("<I", code, 0x30, {"vs": 1, "hs": 2, "ds": 3, "gs": 4, "ps": 5}[stage] << 10)
    ctl[0x100] = 0x5a
    return bytes(ctl), bytes(code)


def write_pair(directory, name, ctl, code):
    Path(directory, name + ".ctl").write_bytes(ctl)
    Path(directory, name + ".code").write_bytes(code)


class DumpedShadersTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.mkdtemp(prefix="nx-shdump-")
        self.addCleanup(shutil.rmtree, self.directory, True)
        self.shdump = os.path.join(self.directory, "shdump")
        os.mkdir(self.shdump)

    def test_graphics_dump_is_keyed_from_its_bytes(self):
        ctl, code = shader_pair("ps")
        key = hashlib.sha256(ctl + code).hexdigest()[:16]
        write_pair(self.shdump, key, ctl, code)
        found = split.dumped_shaders(self.shdump)
        self.assertEqual(len(found), 1)
        where, stage, got_ctl, got_code = found[0]
        self.assertEqual((stage, got_ctl, got_code), ("ps", ctl, code))
        self.assertEqual(where, f"/shdump/{key}#RAW@0x0")

    def test_compute_dump_does_not_require_sph_stage_header(self):
        ctl, code = shader_pair("cs")
        key = hashlib.sha256(ctl + code).hexdigest()[:16]
        write_pair(self.shdump, key, ctl, code)
        self.assertEqual([row[1] for row in split.dumped_shaders(self.shdump)], ["cs"])

    def test_legacy_setshaders_prefix_is_accepted(self):
        ctl, code = shader_pair("vs")
        key = hashlib.sha256(ctl + code).hexdigest()[:16]
        write_pair(self.shdump, "SetShaders-" + key, ctl, code)
        self.assertEqual([row[1] for row in split.dumped_shaders(self.shdump)], ["vs"])

    def test_wrong_filename_hash_is_rejected(self):
        ctl, code = shader_pair("ps")
        write_pair(self.shdump, "deadbeefdeadbeef", ctl, code)
        with self.assertRaises(SystemExit) as error:
            split.dumped_shaders(self.shdump)
        self.assertIn("hashes to", str(error.exception))

    def test_interrupted_pair_is_rejected(self):
        ctl, _ = shader_pair("ps")
        Path(self.shdump, "deadbeefdeadbeef.ctl").write_bytes(ctl)
        with self.assertRaises(SystemExit) as error:
            split.dumped_shaders(self.shdump)
        self.assertIn("no .code beside it", str(error.exception))

    def test_empty_dump_directory_is_valid(self):
        self.assertEqual(split.dumped_shaders(self.shdump), [])


if __name__ == "__main__":
    unittest.main()

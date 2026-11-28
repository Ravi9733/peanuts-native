import importlib.util
import mmap
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).with_name("forge_probe.py")
SPEC = importlib.util.spec_from_file_location("forge_probe", SCRIPT)
forge_probe = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(forge_probe)

class ForgeProbeTests(unittest.TestCase):
    def test_finds_embedded_shader_and_compression_signatures(self):
        payload = b"prefix" + b"BNSH\0\0\0\0" + b"middle" + bytes.fromhex("28b52ffd") + b"tail"
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "sample.forge"
            p.write_bytes(payload)
            rows = list(forge_probe.scan_file(p))
        found = {(r[2], r[3]) for r in rows}
        self.assertIn((6, "BNSH"), found)
        self.assertIn((20, "Zstd_frame"), found)

    def test_empty_file_is_safe(self):
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "empty.forge"
            p.write_bytes(b"")
            self.assertEqual(list(forge_probe.scan_file(p)), [])

if __name__ == "__main__":
    unittest.main()

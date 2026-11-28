"""Validation of profile-supplied supplemental vertex/pixel shader pairs."""
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import shader_split as split

VS, PS = "fa4f282f3b5ed0bd", "421ae232a7b7df44"


class ManualPairsTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="nx-pso-pairs-")
        self.addCleanup(self.temp.cleanup)
        self.path = Path(self.temp.name, "pso_pairs_manual.tsv")
        patcher = mock.patch.object(split.GAME, "table", lambda name: self.path)
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_two_column_row_is_loaded(self):
        self.path.write_text(f"# comment\n\n{VS}\t{PS}\n", encoding="utf-8")
        self.assertEqual(split.manual_pairs(), {(VS, PS)})

    def test_missing_table_means_no_manual_pairs(self):
        self.assertEqual(split.manual_pairs(), set())

    def test_short_key_is_rejected(self):
        self.path.write_text(f"{VS}\tdeadbeef\n", encoding="utf-8")
        with self.assertRaises(SystemExit):
            split.manual_pairs()

    def test_extra_column_is_rejected(self):
        self.path.write_text(f"{VS}\t{PS}\t{PS}\n", encoding="utf-8")
        with self.assertRaises(SystemExit):
            split.manual_pairs()

    def test_uppercase_key_is_rejected(self):
        self.path.write_text(f"{VS.upper()}\t{PS}\n", encoding="utf-8")
        with self.assertRaises(SystemExit):
            split.manual_pairs()


if __name__ == "__main__":
    unittest.main()

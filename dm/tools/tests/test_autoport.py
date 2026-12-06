"""Tests for the AutoPort input inspector (no game dump or external tools needed)."""
import importlib.util
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[3] / "scripts" / "autoport.py"
SPEC = importlib.util.spec_from_file_location("autoport", SCRIPT)
autoport = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(autoport)


class AutoPortInputTests(unittest.TestCase):
    def test_title_id_is_inferred_from_dump_folder(self):
        self.assertEqual(
            autoport.title_id_from_path(Path("/games/Test [0100DBF01000A000]")),
            "0100DBF01000A000",
        )

    def test_direct_layout_is_detected(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "exefs").mkdir()
            (root / "romfs").mkdir()
            layout, exefs, romfs = autoport.dump_layout(root)
            self.assertEqual(layout, "direct-layout")
            self.assertEqual(exefs, root / "exefs")
            self.assertEqual(romfs, root / "romfs")

    def test_base_layout_is_detected(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "base" / "exefs").mkdir(parents=True)
            (root / "base" / "romfs").mkdir()
            self.assertEqual(autoport.dump_layout(root)[0], "base-layout")

    def test_unknown_layout_is_not_guessed(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.assertEqual(autoport.dump_layout(Path(tmp)), ("unknown", None, None))

    def test_direct_layout_staging_uses_symlinks(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            game = root / "game"
            (game / "exefs").mkdir(parents=True)
            (game / "romfs").mkdir()
            work = root / "work"
            staged = autoport.prepare_survey_input(
                game, "direct-layout", game / "exefs", game / "romfs", work
            )
            self.assertTrue((staged / "base" / "exefs").is_symlink())
            self.assertTrue((staged / "base" / "romfs").is_symlink())
            self.assertEqual((staged / "base" / "exefs").resolve(), (game / "exefs").resolve())


if __name__ == "__main__":
    unittest.main()

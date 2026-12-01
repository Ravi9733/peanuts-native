"""WWZ PAK scanning must not mistake stored texture members for Star Fox Viper chunks."""
import io
import unittest
from types import SimpleNamespace
from unittest import mock
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
import shader_split as split


class ZipMemberDispatchTests(unittest.TestCase):
    class Archive:
        def __init__(self, magic):
            self.fp = io.BytesIO(magic + bytes(64))
            self.info = SimpleNamespace(compress_type=0, compress_size=8, file_size=16)
        def getinfo(self, name):
            return self.info
        def read(self, name):
            return b'ordinary-zip-read'

    def test_size_mismatch_in_normal_zip_does_not_use_viper_decoder(self):
        z = self.Archive(b'PK\\x03\\x04')
        with mock.patch.object(split, 'viper_zip_member', return_value=b'viper') as viper:
            self.assertEqual(split.zip_member(z, 'texture.pct'), b'ordinary-zip-read')
            viper.assert_not_called()

    def test_size_mismatch_in_vzip_uses_viper_decoder(self):
        z = self.Archive(split.VZIP)
        with mock.patch.object(split, 'viper_zip_member', return_value=b'viper') as viper:
            self.assertEqual(split.zip_member(z, 'shader.bin'), b'viper')
            viper.assert_called_once_with(z, z.info)


if __name__ == '__main__':
    unittest.main()

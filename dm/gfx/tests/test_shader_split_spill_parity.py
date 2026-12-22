"""Regression tests for legacy vs disk-spilled Unreal shader splitter output."""
from pathlib import Path
import sys
import tempfile
import unittest
from unittest import mock
import os

# shader_split loads a game profile at import time; use the CI fixture profile.
os.environ.setdefault('DM_GAME', '0100000000010000')
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
import shader_split as split


class ShaderSplitSpillParityTests(unittest.TestCase):
    def test_ue_archive_records_are_byte_identical_with_spill(self):
        # ctl_len() reads the section size at +0x20 and expects the normal
        # Unreal control-section minimum (0x880 bytes) for this fixture.
        control = bytearray(0x880)
        control[0x20:0x24] = (0x880).to_bytes(4, 'little')
        control = bytes(control)
        code = b'GLSL shader payload with embedded bytes'
        archive = {'code': 0, 'shaders': [(0, len(code), len(code), 0)]}

        with mock.patch.object(split.uepak, 'archive', return_value=archive), \
             mock.patch.object(split.uepak, 'lslg', return_value=('SV', control, code)), \
             mock.patch.object(split, 'check', return_value=None):
            legacy = split.ue_shaders(code, 'parity-fixture')
            with tempfile.TemporaryDirectory() as directory:
                with split.shader_code_spill.CodeSpill(directory=directory, chunk_size=7) as spill:
                    streamed = split.ue_shaders(code, 'parity-fixture', spill=spill)
                    self.assertEqual(len(legacy), len(streamed))
                    for old, new in zip(legacy, streamed):
                        self.assertEqual(old[:3], new[:3])
                        self.assertEqual(old[3], spill.read(new[3]))
                        self.assertEqual(split.skey(old[2], old[3]), new[3].key)
                        self.assertEqual(old[3], b''.join(spill.iter_chunks(new[3])))


if __name__ == '__main__':
    unittest.main()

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


class TargetedPakIndexTests(unittest.TestCase):
    class FakeKeys:
        def __init__(self, mains):
            self.found = []
        def __call__(self, path):
            return b"fixture-key"

    class FakePak:
        instances = []
        def __init__(self, path, key):
            self.path = path
            self.mount = ""
            self.version = 11
            self.files = {"target.uexp": 0, "other.uasset": 1}
            self.deleted = set()
            self.entry_calls = []
            type(self).instances.append(self)
        def entry(self, name):
            self.entry_calls.append(name)
            return {"raw": 100 if name == "target.uexp" else 900}

    def run_scan(self, names):
        self.FakePak.instances = []
        with (
            mock.patch.object(split.uepak, "Keys", self.FakeKeys),
            mock.patch.object(split.uepak, "inline_shaders", return_value=True),
            mock.patch.object(split.uepak, "Pak", self.FakePak),
        ):
            return split.ue_legacy_jobs(
                [("game.pak", "game.pak")], parts=1, names=names
            )

    def test_targeted_scan_does_not_materialize_unselected_entry_metadata(self):
        jobs, taken = self.run_scan({"game.pak": {"target.uexp"}})
        self.assertTrue(jobs)
        self.assertEqual(taken, {"game.pak"})
        self.assertEqual(self.FakePak.instances[0].entry_calls, ["target.uexp"])

    def test_targeted_scan_falls_back_to_full_view_when_profile_member_is_missing(self):
        jobs, taken = self.run_scan({"game.pak": {"missing.uexp"}})
        self.assertTrue(jobs)
        self.assertEqual(taken, {"game.pak"})
        self.assertEqual(len(self.FakePak.instances), 2)
        self.assertEqual(
            self.FakePak.instances[0].entry_calls, []
        )
        self.assertEqual(
            self.FakePak.instances[1].entry_calls, ["target.uexp", "other.uasset"]
        )


if __name__ == '__main__':
    unittest.main()

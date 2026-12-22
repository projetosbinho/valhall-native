"""Tests for bounded-memory Unreal pak member decoding."""
from pathlib import Path
import io
import sys
import unittest
import zlib

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
import uepak


class PakReadToTests(unittest.TestCase):
    def fake_pak(self, entry, stored):
        pak = uepak.Pak.__new__(uepak.Pak)
        pak.path = 'fixture.pak'
        pak.entry = lambda path: entry
        pak.read_at = lambda off, size, encrypted: stored[:size]
        return pak

    def test_zlib_blocks_stream_to_output_and_match_read(self):
        raw = b'archive-data-' * 100
        blocks = [zlib.compress(raw[i:i + 500]) for i in range(0, len(raw), 500)]
        entry = dict(off=0, raw=len(raw), size=sum(map(len, blocks)), method='Zlib',
                     encrypted=0, block_size=500,
                     blocks=[(sum(len(b) for b in blocks[:i]), len(b)) for i, b in enumerate(blocks)])
        pak = self.fake_pak(entry, b''.join(blocks))
        # read_at must return the requested block from the concatenated fixture
        stored = b''.join(blocks)
        pak.read_at = lambda off, size, encrypted: stored[off:off + size]
        out = io.BytesIO()
        self.assertEqual(pak.read_to('archive', out), len(raw))
        self.assertEqual(out.getvalue(), raw)
        self.assertEqual(pak.read('archive'), raw)

    def test_stored_member_is_copied_in_chunks(self):
        raw = bytes(range(256)) * 12
        entry = dict(off=0, raw=len(raw), size=len(raw), method='',
                     encrypted=0, block_size=len(raw), blocks=[(0, len(raw))])
        pak = self.fake_pak(entry, raw)
        out = io.BytesIO()
        self.assertEqual(pak.read_to('stored', out), len(raw))
        self.assertEqual(out.getvalue(), raw)
        self.assertEqual(pak.read('stored'), raw)


if __name__ == '__main__':
    unittest.main()

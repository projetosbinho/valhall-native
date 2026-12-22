"""Tests for bounded-memory Unreal pak member decoding."""
from pathlib import Path
import io
import sys
import tempfile
import unittest
import zlib

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
import uepak
from uepak import JOB_MAGIC, OUT_MAGIC, spool_oodle_job_out, read_spooled_shader, write_oodle_job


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

    def test_oodle_job_streams_spooled_shader_payloads(self):
        with tempfile.TemporaryFile() as spool:
            first = b"shader-one"
            second = b"second shader payload"
            at1 = spool.tell(); spool.write(first)
            at2 = spool.tell(); spool.write(second)
            records = [("archive", 2, at1, len(first), 30),
                       ("archive", 7, at2, len(second), 45)]
            out = io.BytesIO()
            write_oodle_job(out, spool, records)
        expected = (JOB_MAGIC.to_bytes(4, "little") + (2).to_bytes(4, "little")
                    + len(first).to_bytes(4, "little") + (30).to_bytes(4, "little") + first
                    + len(second).to_bytes(4, "little") + (45).to_bytes(4, "little") + second)
        self.assertEqual(out.getvalue(), expected)

    def test_oodle_job_output_is_spooled_and_validated(self):
        first = b"decoded shader A"
        second = b"decoded shader B is larger"
        output = (OUT_MAGIC.to_bytes(4, "little") + (2).to_bytes(4, "little")
                  + len(first).to_bytes(4, "little") + first
                  + len(second).to_bytes(4, "little") + second)
        records = [("archive", 0), ("archive", 1)]
        with tempfile.TemporaryDirectory() as parent:
            path = Path(parent) / "oodle.job.out"
            path.write_bytes(output)
            with tempfile.TemporaryFile() as spool:
                refs = spool_oodle_job_out(str(path), records, spool)
                self.assertEqual(read_spooled_shader(spool, refs[("archive", 0)]), first)
                self.assertEqual(read_spooled_shader(spool, refs[("archive", 1)]), second)
            path.write_bytes(output + b"unexpected")
            with tempfile.TemporaryFile() as spool:
                with self.assertRaises(ValueError):
                    spool_oodle_job_out(str(path), records, spool)

    def test_stored_member_is_copied_in_chunks(self):
        raw = bytes(range(256)) * 12
        entry = dict(off=0, raw=len(raw), size=len(raw), method='',
                     encrypted=0, block_size=len(raw), blocks=[(0, len(raw))])
        pak = self.fake_pak(entry, raw)
        out = io.BytesIO()
        self.assertEqual(pak.read_to('stored', out), len(raw))
        self.assertEqual(out.getvalue(), raw)
        self.assertEqual(pak.read('stored'), raw)


class TocReadToTests(unittest.TestCase):
    def fake_toc(self, raw, method=''):
        toc = uepak.Toc.__new__(uepak.Toc)
        toc.path = 'fixture.utoc'; toc.encrypted = False; toc.key = None
        toc.ranges = [(0, len(raw))]; toc.block_size = max(len(raw), 1); toc.part_size = 1 << 64
        if method == 'Zlib':
            packed = zlib.compress(raw)
            toc.blocks = [(0, len(packed), len(raw), 1)]
            toc.methods = ['Zlib']
            toc.ucas = lambda part: io.BytesIO(packed)
        else:
            toc.blocks = [(0, len(raw), len(raw), 0)]
            toc.methods = []
            toc.ucas = lambda part: io.BytesIO(raw)
        return toc

    def test_toc_read_to_streams_stored_chunk_and_read_wraps(self):
        raw = bytes(range(256)) * 3
        toc = self.fake_toc(raw)
        out = io.BytesIO()
        self.assertEqual(toc.read_to(0, out), len(raw))
        self.assertEqual(out.getvalue(), raw)
        self.assertEqual(toc.read(0), raw)

    def test_toc_read_to_decodes_compressed_chunk(self):
        raw = b'IoStore-block-' * 30
        toc = self.fake_toc(raw, 'Zlib')
        out = io.BytesIO()
        self.assertEqual(toc.read_to(0, out), len(raw))
        self.assertEqual(out.getvalue(), raw)


if __name__ == '__main__':
    unittest.main()

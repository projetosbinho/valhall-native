"""Tests for bounded-memory Unreal pak member decoding."""
from pathlib import Path
import io
import sys
import struct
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

    def test_compressed_pak_rejects_missing_blocks_for_raw_size(self):
        raw_block = b\"abcd\"
        packed = zlib.compress(raw_block)
        entry = dict(off=0, raw=8, size=len(packed), method='Zlib', encrypted=0,
                     block_size=4, blocks=[(0, len(packed))])
        pak = self.fake_pak(entry, packed)
        with self.assertRaisesRegex(ValueError, 'undecoded bytes after its pak blocks'):
            pak.read_to('truncated-block-list', io.BytesIO())

    def test_compressed_pak_rejects_extra_blocks_after_raw_size(self):
        first = zlib.compress(b\"abcd\")
        extra = zlib.compress(b\"x\")
        packed = first + extra
        entry = dict(off=0, raw=4, size=len(packed), method='Zlib', encrypted=0,
                     block_size=4, blocks=[(0, len(first)), (len(first), len(extra))])
        pak = self.fake_pak(entry, packed)
        with self.assertRaisesRegex(ValueError, 'extra pak compression blocks'):
            pak.read_to('extra-block', io.BytesIO())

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


class BufferTrackingWriter(io.BytesIO):
    def __init__(self):
        super().__init__()
        self.memoryview_writes = 0

    def write(self, data):
        if isinstance(data, memoryview):
            self.memoryview_writes += 1
        return super().write(data)


class IoLibraryTablesTests(unittest.TestCase):
    def fixture(self, hw=20, maps=((0, 2),), groups=((0, 2, 6, 6),),
                entries=(0, 1), indices=(0, 1), shader_count=2, group_ids=(b'g' * 12,)):
        out = bytearray(struct.pack('<I', 1))
        out += struct.pack('<I', len(maps)) + b'm' * (hw * len(maps))
        out += struct.pack('<I', shader_count) + b'h' * (hw * shader_count)
        out += struct.pack('<I', len(group_ids)) + b''.join(group_ids)
        out += struct.pack('<I', len(maps))
        for first, count in maps: out += struct.pack('<II', first, count)
        out += struct.pack('<I', len(entries))
        for e in entries: out += struct.pack('<Q', e)
        out += struct.pack('<I', len(groups))
        for group in groups: out += struct.pack('<IIII', *group)
        out += struct.pack('<I', len(indices))
        for index in indices: out += struct.pack('<I', index)
        return bytes(out)

    def test_valid_tables_accept_both_hash_widths(self):
        for hw in uepak.IO_LIBRARY_HASH_WIDTHS:
            with self.subTest(hash_width=hw):
                parsed = uepak.io_library_tables(self.fixture(hw), hw, 'fixture')
                self.assertEqual(parsed[1], 2)
                self.assertEqual(len(parsed[0]), hw)
                self.assertEqual(len(parsed[2]), hw * 2)
                self.assertEqual(parsed[-1], (0, 1))

    def test_rejects_truncated_tables_and_trailing_bytes(self):
        raw = self.fixture()
        with self.assertRaises(ValueError):
            uepak.io_library_tables(raw[:-1], 20, 'truncated fixture')
        with self.assertRaisesRegex(ValueError, 'does not parse'):
            uepak.io_library_tables(raw + b'x', 20, 'trailing fixture')

    def test_rejects_map_index_range_outside_index_table(self):
        raw = self.fixture(maps=((1, 2),))
        with self.assertRaisesRegex(ValueError, 'shader map 0 index range'):
            uepak.io_library_tables(raw, 20, 'bad map')

    def test_rejects_group_index_range_outside_index_table(self):
        raw = self.fixture(groups=((1, 2, 6, 6),))
        with self.assertRaisesRegex(ValueError, 'shader group 0 index range'):
            uepak.io_library_tables(raw, 20, 'bad group')

    def test_rejects_shader_index_outside_entry_table(self):
        raw = self.fixture(indices=(0, 2))
        with self.assertRaisesRegex(ValueError, 'names shader 2 of 2'):
            uepak.io_library_tables(raw, 20, 'bad shader index')

    def test_rejects_shader_listed_in_multiple_groups(self):
        raw = self.fixture(groups=((0, 1, 6, 6), (0, 1, 6, 6)),
                           entries=(0, 16), group_ids=(b'a' * 12, b'b' * 12))
        with self.assertRaisesRegex(ValueError, 'listed in more than one group'):
            uepak.io_library_tables(raw, 20, 'duplicate shader')

    def test_rejects_shader_missing_from_group_tables(self):
        raw = self.fixture(groups=((0, 1, 6, 6),))
        with self.assertRaisesRegex(ValueError, '1 shaders are not assigned'):
            uepak.io_library_tables(raw, 20, 'unassigned shader')

    def test_rejects_entry_group_id_mismatch(self):
        raw = self.fixture(entries=(16, 1))
        with self.assertRaisesRegex(ValueError, 'listed in group 0 but its entry names another'):
            uepak.io_library_tables(raw, 20, 'wrong group')

    def test_rejects_unsupported_hash_width(self):
        with self.assertRaisesRegex(ValueError, 'unsupported hash width'):
            uepak.io_library_tables(self.fixture(), 12, 'unknown hashes')


class TocConstructorValidationTests(unittest.TestCase):
    def fixture(self, *, header_size=144, chunk_range=(0, 4), method=0,
                block_raw=4, block_stored=4, include_block=True):
        b = bytearray(144)
        b[:16] = uepak.TOC_MAGIC
        b[16] = 3
        struct.pack_into('<9I', b, 20, header_size, 1, int(include_block), 12,
                        1 if method else 0, 8, 65536, 0, 1)
        b[80] = 0
        if header_size > 144: b.extend(bytes(header_size - 144))
        b.extend(b'c' * 12)
        b.extend(chunk_range[0].to_bytes(5, 'big') + chunk_range[1].to_bytes(5, 'big'))
        if include_block:
            b.extend((0).to_bytes(5, 'little'))
            b.extend(block_stored.to_bytes(3, 'little'))
            b.extend(block_raw.to_bytes(3, 'little'))
            b.extend(bytes([method]))
        if method: b.extend(b'Oodle\\0\\0\\0')
        return bytes(b)

    def parse(self, raw):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / 'fixture.utoc'
            path.write_bytes(raw)
            return uepak.Toc(str(path))

    def test_rejects_short_header_before_unpack(self):
        with self.assertRaisesRegex(ValueError, 'truncated IoStore TOC header'):
            self.parse(uepak.TOC_MAGIC + b'\\x03' * 20)

    def test_rejects_header_size_beyond_file(self):
        raw = bytearray(self.fixture())
        struct.pack_into('<I', raw, 20, len(raw) + 1)
        with self.assertRaisesRegex(ValueError, 'invalid IoStore header size'):
            self.parse(bytes(raw))

    def test_rejects_header_size_below_fixed_header(self):
        with self.assertRaisesRegex(ValueError, 'invalid IoStore header size'):
            self.parse(self.fixture(header_size=100))

    def test_rejects_truncated_tables(self):
        raw = self.fixture()
        with self.assertRaisesRegex(ValueError, 'tables exceed file size'):
            self.parse(raw[:-1])

    def test_rejects_compression_method_out_of_range(self):
        with self.assertRaisesRegex(ValueError, 'references method 2'):
            self.parse(self.fixture(method=2))

    def test_rejects_chunk_range_beyond_decoded_block_stream(self):
        with self.assertRaisesRegex(ValueError, 'exceeds decoded block stream'):
            self.parse(self.fixture(chunk_range=(3, 3)))

    def test_accepts_valid_minimal_toc(self):
        toc = self.parse(self.fixture())
        self.assertEqual(toc.ranges, [(0, 4)])
        self.assertEqual(toc.blocks, [(0, 4, 4, 0)])
        self.assertEqual(toc.block_offsets, [0, 4])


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
        toc.block_offsets = [0]
        for _, _, size, _ in toc.blocks: toc.block_offsets.append(toc.block_offsets[-1] + size)
        return toc

    def test_toc_read_to_streams_stored_chunk_and_read_wraps(self):
        raw = bytes(range(256)) * 3
        toc = self.fake_toc(raw)
        out = io.BytesIO()
        self.assertEqual(toc.read_to(0, out), len(raw))
        self.assertEqual(out.getvalue(), raw)
        self.assertEqual(toc.read(0), raw)

    def test_write_io_archive_copies_disk_spooled_group(self):
        raw = b"shader-group-data"
        toc = self.fake_toc(b"library metadata")
        class Group:
            path = "fixture.ucas"
            encrypted = False
            key = None
            def read_to(self, index, out, decode=None):
                out.write(raw)
                return len(raw)
        owner = Group()
        tables = (b"", 1, b"h" * 20, [b"g" * 12], [], 1, [3],
                  [(0, 1, len(raw), len(raw))], [0])
        original = uepak.io_library_tables
        try:
            uepak.io_library_tables = lambda data, hw, what: tables
            out = BufferTrackingWriter()
            self.assertEqual(uepak.write_io_archive(out, toc, 0, None,
                                                   lambda gid: (owner, 0)), 1)
            archive = out.getvalue()
            self.assertTrue(archive.endswith(raw))
            self.assertEqual(out.memoryview_writes, 1)
        finally:
            uepak.io_library_tables = original

    def test_write_io_archive_decodes_oodle_group(self):
        stored = b"packed"
        raw = b"decoded shader bytes"
        toc = self.fake_toc(b"library metadata")
        class Group:
            path = "fixture.ucas"
            encrypted = False
            key = None
            def read_to(self, index, out, decode=None):
                out.write(stored)
                return len(stored)
        tables = (b"", 1, b"h" * 20, [b"g" * 12], [], 1, [3],
                  [(0, 1, len(raw), len(stored))], [0])
        original = uepak.io_library_tables
        try:
            uepak.io_library_tables = lambda data, hw, what: tables
            out = BufferTrackingWriter()
            decode = lambda data, size: raw if bytes(data) == stored and size == len(raw) else b""
            self.assertEqual(uepak.write_io_archive(out, toc, 0, decode,
                                                   lambda gid: (Group(), 0)), 1)
            self.assertTrue(out.getvalue().endswith(raw))
            self.assertEqual(out.memoryview_writes, 1)
        finally:
            uepak.io_library_tables = original


    def test_write_io_archive_decode_to_uses_memoryview_for_shader_payload(self):
        stored = b"packed"
        raw = b"decoded shader bytes"
        toc = self.fake_toc(b"library metadata")

        class Group:
            path = "fixture.ucas"
            encrypted = False
            key = None
            def read_to(self, index, out, decode=None):
                out.write(stored)
                return len(stored)

        class Decoder:
            def decode_to(self, packed, size, out):
                self.assert_input = bytes(packed) == stored and size == len(raw)
                out.write(raw)

        tables = (b"", 1, b"h" * 20, [b"g" * 12], [], 1, [3],
                  [(0, 1, len(raw), len(stored))], [0])
        original = uepak.io_library_tables
        try:
            uepak.io_library_tables = lambda data, hw, what: tables
            out = BufferTrackingWriter()
            decoder = Decoder()
            self.assertEqual(uepak.write_io_archive(out, toc, 0, decoder,
                                                   lambda gid: (Group(), 0)), 1)
            self.assertTrue(decoder.assert_input)
            self.assertTrue(out.getvalue().endswith(raw))
            self.assertEqual(out.memoryview_writes, 1)
        finally:
            uepak.io_library_tables = original

    def test_toc_read_to_uses_actual_raw_block_offsets(self):
        raw = b'abcdefg'
        toc = self.fake_toc(raw)
        toc.block_size = 4
        toc.blocks = [(0, 4, 4, 0), (4, 3, 3, 0)]
        toc.block_offsets = [0, 4, 7]
        toc.ranges[0] = (2, 4)
        out = io.BytesIO()
        self.assertEqual(toc.read_to(0, out), 4)
        self.assertEqual(out.getvalue(), b'cdef')

    def test_toc_read_to_decodes_compressed_chunk(self):
        raw = b'IoStore-block-' * 30
        toc = self.fake_toc(raw, 'Zlib')
        out = io.BytesIO()
        self.assertEqual(toc.read_to(0, out), len(raw))
        self.assertEqual(out.getvalue(), raw)

    def test_toc_read_to_rejects_invalid_chunk_ranges(self):
        toc = self.fake_toc(b'valid')
        out = io.BytesIO()
        with self.assertRaises(IndexError):
            toc.read_to(1, out)
        toc.ranges[0] = (0, 100)
        with self.assertRaisesRegex(ValueError, 'exceeds stream size'):
            toc.read_to(0, out)
        toc.ranges[0] = (-1, 1)
        with self.assertRaisesRegex(ValueError, 'negative range'):
            toc.read_to(0, out)
        toc.ranges[0] = (0, 0)
        self.assertEqual(toc.read_to(0, out), 0)
        toc.block_size = 0
        with self.assertRaisesRegex(ValueError, 'invalid IoStore block size'):
            toc.read_to(0, out)


class OodleHostDecodeToTests(unittest.TestCase):
    class TrackingReader(io.BytesIO):
        def __init__(self, data):
            super().__init__(data)
            self.read_sizes = []

        def read(self, size=-1):
            self.read_sizes.append(size)
            return super().read(size)

    class FakeProcess:
        def __init__(self, response):
            self.stdin = io.BytesIO()
            self.stdout = OodleHostDecodeToTests.TrackingReader(response)

    def fake_host(self, response):
        host = uepak.OodleHost.__new__(uepak.OodleHost)
        host.p = self.FakeProcess(response)
        host.err = tempfile.TemporaryFile()
        host.n = 0
        return host

    def test_decode_to_writes_output_in_bounded_chunks(self):
        raw = b"decoded shader payload"
        host = self.fake_host(struct.pack("<Q", len(raw)) + raw)
        out = io.BytesIO()
        try:
            host.decode_to(b"packed", len(raw), out, block=3)
            self.assertEqual(out.getvalue(), raw)
            self.assertEqual(host.n, 1)
            body_reads = host.p.stdout.read_sizes[1:]
            self.assertTrue(body_reads)
            self.assertLessEqual(max(body_reads), 3)
            self.assertEqual(host.p.stdin.getvalue(),
                             struct.pack("<QQ", 6, len(raw)) + b"packed")
        finally:
            host.err.close()

    def test_decode_to_rejects_mismatched_output_header(self):
        host = self.fake_host(struct.pack("<Q", 4) + b"data")
        try:
            with self.assertRaisesRegex(ValueError, "Oodle"):
                host.decode_to(b"x", 5, io.BytesIO(), block=2)
            self.assertEqual(host.n, 0)
            self.assertEqual(host.p.stdout.tell(), 8)
        finally:
            host.err.close()

    def test_decode_to_rejects_truncated_output(self):
        host = self.fake_host(struct.pack("<Q", 5) + b"ab")
        out = io.BytesIO()
        try:
            with self.assertRaisesRegex(ValueError, "short decoded stream"):
                host.decode_to(b"x", 5, out, block=2)
            self.assertEqual(out.getvalue(), b"ab")
            self.assertEqual(host.n, 0)
        finally:
            host.err.close()

    def test_decode_to_accepts_zero_length_output(self):
        host = self.fake_host(struct.pack("<Q", 0))
        out = io.BytesIO()
        try:
            host.decode_to(b"", 0, out, block=2)
            self.assertEqual(out.getvalue(), b"")
            self.assertEqual(host.n, 1)
            self.assertEqual(host.p.stdout.read_sizes, [8])
        finally:
            host.err.close()

    def test_decode_to_rejects_invalid_block_before_protocol_io(self):
        for block, error in ((0, ValueError), (-1, ValueError),
                             (True, TypeError), (False, TypeError),
                             (1.5, TypeError), ("4", TypeError)):
            with self.subTest(block=block):
                host = self.fake_host(struct.pack("<Q", 0))
                try:
                    with self.assertRaises(error):
                        host.decode_to(b"x", 0, io.BytesIO(), block=block)
                    self.assertEqual(host.p.stdin.getvalue(), b"")
                    self.assertEqual(host.p.stdout.read_sizes, [])
                    self.assertEqual(host.n, 0)
                finally:
                    host.err.close()

    def test_decode_to_handles_partial_output_writes(self):
        raw = b"decoded data written in short pieces"
        host = self.fake_host(struct.pack("<Q", len(raw)) + raw)

        class PartialWriter:
            def __init__(self):
                self.data = bytearray()

            def write(self, value):
                part = bytes(value[:2])
                self.data.extend(part)
                return len(part)

        out = PartialWriter()
        try:
            host.decode_to(b"packed", len(raw), out, block=5)
            self.assertEqual(bytes(out.data), raw)
            self.assertEqual(host.n, 1)
        finally:
            host.err.close()

    def test_decode_to_rejects_output_writer_without_progress(self):
        raw = b"decoded"
        host = self.fake_host(struct.pack("<Q", len(raw)) + raw)

        class StalledWriter:
            def write(self, value):
                return 0

        try:
            with self.assertRaisesRegex(OSError, "no valid progress"):
                host.decode_to(b"packed", len(raw), StalledWriter(), block=3)
            self.assertEqual(host.n, 0)
        finally:
            host.err.close()



if __name__ == '__main__':
    unittest.main()

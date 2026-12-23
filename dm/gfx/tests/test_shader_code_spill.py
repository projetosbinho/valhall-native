"""Unit tests for the disk-backed shader code store."""
from pathlib import Path
import io
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
from shader_code_spill import CodeRef, CodeSpill, write_package_record


class PartialWriter:
    def __init__(self, max_write=2, stall_after=None):
        self.data = bytearray()
        self.max_write = max_write
        self.stall_after = stall_after

    def write(self, value):
        if self.stall_after is not None and len(self.data) >= self.stall_after:
            return 0
        count = min(len(value), self.max_write)
        if self.stall_after is not None:
            count = min(count, self.stall_after - len(self.data))
        self.data.extend(value[:count])
        return count


class PartialFile:
    def __init__(self, file, stall_after=None):
        self.file = file
        self.stall_after = stall_after
        self.written = 0

    def __getattr__(self, name):
        return getattr(self.file, name)

    def write(self, value):
        if self.stall_after is not None and self.written >= self.stall_after:
            return 0
        count = min(len(value), 2)
        if self.stall_after is not None:
            count = min(count, self.stall_after - self.written)
        result = self.file.write(value[:count])
        self.written += result
        return result


class CodeSpillTests(unittest.TestCase):
    def test_round_trip_and_independent_ranges(self):
        with CodeSpill(chunk_size=3) as spill:
            first = spill.put(b"abcdefgh")
            second = spill.put(b"XYZ")
            self.assertEqual(spill.read(first), b"abcdefgh")
            self.assertEqual(spill.read(second), b"XYZ")

    def test_iter_chunks_is_bounded(self):
        with CodeSpill(chunk_size=4) as spill:
            ref = spill.put(b"0123456789")
            self.assertEqual(list(spill.iter_chunks(ref)), [b"0123", b"4567", b"89"])

    def test_copy_to_streams_the_payload(self):
        with CodeSpill(chunk_size=2) as spill:
            ref = spill.put(b"shader bytes")
            output = io.BytesIO()
            spill.copy_to(ref, output)
            self.assertEqual(output.getvalue(), b"shader bytes")

    def test_prefix_and_key_metadata(self):
        with CodeSpill(chunk_size=2) as spill:
            ref = spill.put(b"shader payload", "0123456789abcdef")
            self.assertEqual(ref.key, "0123456789abcdef")
            self.assertEqual(spill.read_prefix(ref, 6), b"shader")

    def test_streaming_package_record_matches_legacy_format(self):
        control = b"control-section"
        code = b"shader-code-payload"
        with CodeSpill(chunk_size=3) as spill:
            ref = spill.put(code)
            output = io.BytesIO()
            write_package_record(spill, ref, control, output)
        expected = bytearray(b"BTCDBTCD" + bytes(0x30))
        import struct
        struct.pack_into("<2I", expected, 0x28, len(control), len(code))
        expected.extend(code)
        expected.extend(control)
        self.assertEqual(output.getvalue(), bytes(expected))


    def test_put_handles_partial_internal_writes(self):
        with CodeSpill() as spill:
            spill._file = PartialFile(spill._file)
            ref = spill.put(b"partial writes are completed")
            self.assertEqual(ref, CodeRef(0, len(b"partial writes are completed")))
            self.assertEqual(spill.read(ref), b"partial writes are completed")

    def test_put_rolls_back_a_failed_partial_append(self):
        with CodeSpill() as spill:
            spill._file = PartialFile(spill._file, stall_after=2)
            with self.assertRaisesRegex(OSError, "no valid progress"):
                spill.put(b"incomplete")
            self.assertEqual(spill._file.seek(0, 2), 0)
            spill._file.stall_after = None
            spill._file.written = 0
            ref = spill.put(b"next")
            self.assertEqual(ref, CodeRef(0, 4))
            self.assertEqual(spill.read(ref), b"next")

    def test_copy_to_handles_partial_destination_writes(self):
        with CodeSpill(chunk_size=5) as spill:
            ref = spill.put(b"shader bytes copied in pieces")
            output = PartialWriter(max_write=2)
            spill.copy_to(ref, output)
            self.assertEqual(bytes(output.data), b"shader bytes copied in pieces")

    def test_copy_to_rejects_destination_without_progress(self):
        with CodeSpill() as spill:
            ref = spill.put(b"shader bytes")
            with self.assertRaisesRegex(OSError, "no valid progress"):
                spill.copy_to(ref, PartialWriter(max_write=2, stall_after=3))

    def test_package_record_handles_partial_writes(self):
        control = b"control-section"
        code = b"shader-code-payload"
        with CodeSpill(chunk_size=4) as spill:
            ref = spill.put(code)
            output = PartialWriter(max_write=3)
            write_package_record(spill, ref, control, output)
        expected = bytearray(b"BTCDBTCD" + bytes(0x30))
        import struct
        struct.pack_into("<2I", expected, 0x28, len(control), len(code))
        expected.extend(code)
        expected.extend(control)
        self.assertEqual(bytes(output.data), bytes(expected))

    def test_reset_reclaims_old_payload_ranges_for_retry(self):
        with CodeSpill() as spill:
            old = spill.put(b"first decoder attempt")
            spill.reset()
            self.assertEqual(spill._file.seek(0, 2), 0)
            new = spill.put(b"first decoder attempt")  # same size/range as old data
            self.assertEqual(new.offset, 0)
            self.assertEqual(spill.read(new), b"first decoder attempt")
            with self.assertRaisesRegex(ValueError, "discarded generation"):
                spill.read(old)

    def test_empty_payload(self):
        with CodeSpill() as spill:
            ref = spill.put(b"")
            self.assertEqual(ref, CodeRef(0, 0))
            self.assertEqual(spill.read(ref), b"")

    def test_invalid_references_are_rejected(self):
        with CodeSpill() as spill:
            with self.assertRaises(ValueError):
                spill.read(CodeRef(0, 1))
            with self.assertRaises(ValueError):
                spill.read(CodeRef(-1, 0))

    def test_closed_store_rejects_reads(self):
        spill = CodeSpill()
        ref = spill.put(b"x")
        spill.close()
        with self.assertRaises(ValueError):
            spill.read(ref)

    def test_directory_is_created_when_configured(self):
        with tempfile.TemporaryDirectory() as parent:
            directory = Path(parent) / "spill"
            with CodeSpill(directory=str(directory)) as spill:
                self.assertTrue(directory.is_dir())
                self.assertEqual(spill.read(spill.put(b"ok")), b"ok")


if __name__ == "__main__":
    unittest.main()

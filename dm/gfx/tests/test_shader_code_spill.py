"""Unit tests for the disk-backed shader code store."""
from pathlib import Path
import io
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
from shader_code_spill import CodeRef, CodeSpill, write_package_record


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

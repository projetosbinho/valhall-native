"""Unit tests for ScanCache's disk-backed scan resume behavior."""
from pathlib import Path
import contextlib
import io
import os
import sys
import tempfile
import unittest

# shader_split loads the selected game profile at import time; make this test's
# fixture profile explicit so it also runs when invoked without a shell prefix.
os.environ.setdefault('DM_GAME', '0100000000010000')
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
import shader_split as split


class ScanCacheTests(unittest.TestCase):
    def test_flush_and_resume_restores_completed_jobs(self):
        with tempfile.TemporaryDirectory() as directory:
            cache = split.ScanCache(directory, 'input-digest')
            cache.add(4, [{'path': 'a', 'shaders': (b'one', 1)},
                          {'path': 'b', 'shaders': (b'two', 2)}])
            cache.flush()
            self.assertTrue(cache.has_batch(4, 2))
            cache = split.ScanCache(directory, 'input-digest')
            self.assertTrue(cache.has_batch(4, 2))
            self.assertEqual(cache.cached(4, 2), [
                {'path': 'a', 'shaders': (b'one', 1)},
                {'path': 'b', 'shaders': (b'two', 2)},
            ])

    def test_changed_digest_discards_old_results(self):
        with tempfile.TemporaryDirectory() as directory:
            cache = split.ScanCache(directory, 'old-inputs')
            cache.add(0, [{'path': 'old'}])
            cache.flush()
            cache = split.ScanCache(directory, 'new-inputs')
            self.assertFalse(cache.have)
            self.assertIsNone(cache.cached(0, 1))
            self.assertEqual(sorted(Path(directory).iterdir(), key=lambda p: p.name)[0].name,
                             'digest')
            self.assertEqual([p.name for p in Path(directory).iterdir()], ['digest'])

    def test_incomplete_cache_file_is_dropped_and_jobs_are_rescanned(self):
        with tempfile.TemporaryDirectory() as directory:
            cache = split.ScanCache(directory, 'same-inputs')
            cache.add(8, [{'path': 'valid'}])
            cache.flush()
            (Path(directory) / '1.pkl').write_bytes(b'partial pickle')
            with contextlib.redirect_stdout(io.StringIO()):
                resumed = split.ScanCache(directory, 'same-inputs')
            self.assertTrue(resumed.has_batch(8, 1))
            self.assertEqual(resumed.cached(8, 1), [{'path': 'valid'}])
            self.assertFalse((Path(directory) / '1.pkl').exists())

    def test_orphaned_temporary_file_is_removed(self):
        with tempfile.TemporaryDirectory() as directory:
            split.ScanCache(directory, 'digest')
            (Path(directory) / '2.pkl.tmp').write_bytes(b'incomplete')
            resumed = split.ScanCache(directory, 'digest')
            self.assertFalse((Path(directory) / '2.pkl.tmp').exists())
            self.assertFalse(resumed.have)

    def test_cached_requires_every_job_in_the_batch(self):
        with tempfile.TemporaryDirectory() as directory:
            cache = split.ScanCache(directory, 'digest')
            cache.add(10, [{'path': 'first'}])
            cache.flush()
            self.assertTrue(cache.has_batch(10, 1))
            self.assertFalse(cache.has_batch(10, 2))
            self.assertIsNone(cache.cached(10, 2))

    def test_cache_without_directory_is_disabled(self):
        cache = split.ScanCache(None)
        cache.add(0, [{'path': 'not persisted'}])
        cache.flush()
        self.assertFalse(cache.have)
        self.assertIsNone(cache.cached(0, 1))


if __name__ == '__main__':
    unittest.main()

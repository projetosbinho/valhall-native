"""Disk-backed storage for large shader code payloads.

The split pipeline may need to retain many shader code areas at once. CodeSpill
stores those areas in one temporary file and returns compact immutable ranges.
The owner must keep the store open until all references have been consumed.
"""
from __future__ import annotations

from dataclasses import dataclass
import os
import struct
import tempfile
from typing import BinaryIO, Iterator


def _write_all(destination: BinaryIO, data: bytes | bytearray | memoryview) -> None:
    """Write every byte, handling short writes and rejecting invalid progress."""
    view = memoryview(data).cast("B")
    written = 0
    while written < len(view):
        count = destination.write(view[written:])
        if (isinstance(count, bool) or not isinstance(count, int)
                or count <= 0 or count > len(view) - written):
            raise OSError("output stream made no valid progress while writing shader data")
        written += count


@dataclass(frozen=True, slots=True)
class CodeRef:
    """A byte range in its owning CodeSpill."""

    offset: int
    length: int
    key: str | None = None
    generation: int = 0


class CodeSpill:
    """Append-only temporary storage with bounded-size reads.

    Instances are intentionally single-threaded: seek/read and append share one
    file cursor. Use one instance per worker if concurrent access is needed.
    """

    def __init__(self, directory: str | None = None, chunk_size: int = 1 << 20):
        if chunk_size <= 0:
            raise ValueError("chunk_size must be positive")
        if directory is not None:
            os.makedirs(directory, exist_ok=True)
        self._file: BinaryIO = tempfile.TemporaryFile(mode="w+b", dir=directory)
        self._chunk_size = chunk_size
        self._closed = False
        self._generation = 0

    def _check_open(self) -> None:
        if self._closed:
            raise ValueError("CodeSpill is closed")

    def put(self, data: bytes | bytearray | memoryview, key: str | None = None) -> CodeRef:
        """Append bytes and return their range, optionally retaining the precomputed shader key."""
        self._check_open()
        view = memoryview(data).cast("B")
        self._file.seek(0, os.SEEK_END)
        offset = self._file.tell()
        try:
            _write_all(self._file, view)
        except Exception:
            # A failed append must not leave an unreachable partial tail before
            # the next reference is allocated.
            self._file.seek(offset)
            self._file.truncate()
            self._file.seek(0, os.SEEK_END)
            raise
        return CodeRef(offset, len(view), key, self._generation)

    def reset(self) -> None:
        """Discard all stored payloads before retrying a complete split pass."""
        self._check_open()
        self._file.seek(0)
        self._file.truncate()
        self._generation += 1

    def _validate(self, ref: CodeRef) -> None:
        if not isinstance(ref, CodeRef):
            raise TypeError("expected a CodeRef")
        if ref.offset < 0 or ref.length < 0:
            raise ValueError("invalid shader spill reference")
        if ref.generation != self._generation:
            raise ValueError("shader spill reference belongs to a discarded generation")
        end = self._file.seek(0, os.SEEK_END)
        if ref.offset + ref.length > end:
            raise ValueError("shader spill reference is outside the file")

    def iter_chunks(self, ref: CodeRef) -> Iterator[bytes]:
        """Yield the referenced bytes in chunks no larger than chunk_size."""
        self._check_open()
        self._validate(ref)
        remaining = ref.length
        self._file.seek(ref.offset)
        while remaining:
            chunk = self._file.read(min(remaining, self._chunk_size))
            if not chunk:
                raise OSError("unexpected end of shader spill file")
            remaining -= len(chunk)
            yield chunk

    def read(self, ref: CodeRef) -> bytes:
        """Materialize one payload; use iter_chunks for bounded-memory copying."""
        return b"".join(self.iter_chunks(ref))

    def read_prefix(self, ref: CodeRef, length: int) -> bytes:
        """Read at most the first length bytes without materializing the payload."""
        self._check_open()
        if length < 0:
            raise ValueError("length must not be negative")
        self._validate(ref)
        self._file.seek(ref.offset)
        data = self._file.read(min(ref.length, length))
        if len(data) != min(ref.length, length):
            raise OSError("unexpected end of shader spill file")
        return data

    def copy_to(self, ref: CodeRef, destination: BinaryIO) -> None:
        """Copy a payload to a binary stream without materializing it whole."""
        for chunk in self.iter_chunks(ref):
            _write_all(destination, chunk)

    def close(self) -> None:
        if not self._closed:
            self._file.close()
            self._closed = True

    def __enter__(self) -> CodeSpill:
        self._check_open()
        return self

    def __exit__(self, exc_type, exc, tb) -> None:
        self.close()


def write_package_record(spill: CodeSpill, ref: CodeRef, control: bytes, destination: BinaryIO) -> None:
    """Write the existing BTCDBTCD record format without materializing shader code."""
    header = bytearray(b"BTCDBTCD" + bytes(0x30))
    struct.pack_into("<2I", header, 0x28, len(control), ref.length)
    _write_all(destination, header)
    spill.copy_to(ref, destination)
    _write_all(destination, control)
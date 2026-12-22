#!/usr/bin/env python3
"""Measure the Python memory cost of opening one Unreal PAK index.

Run on the same host/runtime used by shader_split.py:
    python dm/gfx/tools/uepak_memory.py <pak> <main_nso>

The report separates key-discovery allocations from Pak index allocations.
It does not print or persist the AES key or file contents.
"""
import argparse
import json
import os
import resource
import sys
import time
import tracemalloc
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import uepak


def peak_rss_bytes():
    # getrusage reports bytes on macOS and KiB on Linux/BSD.
    value = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    return int(value if sys.platform == "darwin" else value * 1024)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("pak", help="Unreal .pak file to inspect")
    parser.add_argument("main_nso", help="game ExeFS main NSO used to discover the PAK key")
    args = parser.parse_args()
    if not os.path.isfile(args.pak) or not os.path.isfile(args.main_nso):
        parser.error("both PAK and main NSO paths must exist")

    tracemalloc.start()
    key_started = time.perf_counter()
    keys = uepak.Keys([args.main_nso])
    key = keys(args.pak)
    key_seconds = time.perf_counter() - key_started
    key_current, _ = tracemalloc.get_traced_memory()
    before_rss = peak_rss_bytes()

    tracemalloc.reset_peak()  # isolate the index phase from key discovery
    index_started = time.perf_counter()
    pak = uepak.Pak(args.pak, key)
    index_seconds = time.perf_counter() - index_started
    index_current, index_peak = tracemalloc.get_traced_memory()
    archive_names = sum(name.endswith(".ushaderbytecode") for name in pak.files)

    report = {
        "pak_version": pak.version,
        "pak_entries": len(pak.files),
        "shader_archive_entries": archive_names,
        "key_discovery_seconds": round(key_seconds, 3),
        "index_parse_seconds": round(index_seconds, 3),
        "python_bytes_after_key_discovery": key_current,
        "python_bytes_after_index": index_current,
        "python_bytes_added_by_index": max(0, index_current - key_current),
        "python_peak_bytes_during_index": index_peak,
        "python_peak_bytes_added_during_index": max(0, index_peak - key_current),
        "process_peak_rss_before_index_bytes": before_rss,
        "process_peak_rss_after_index_bytes": peak_rss_bytes(),
        "note": "Python allocations are tracemalloc measurements; RSS is process high-water mark, not index-only memory.",
    }
    print(json.dumps(report, indent=2))
    pak.f.close()


if __name__ == "__main__":
    main()

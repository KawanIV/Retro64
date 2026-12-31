#!/usr/bin/env python3
"""Synthetic matrix microbenchmark only: not a Nintendo 64 performance test."""
import json
from pathlib import Path
import statistics
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]
spec = json.loads((ROOT / "optimization" / "geometry.json").read_text())
edit = spec["files"]["GLideN64/src/3DMath.cpp"]["changes"][0]
with tempfile.TemporaryDirectory() as d:
    tmp = Path(d)
    executables = {}
    for label, side in [("reference", "old"), ("simd_candidate", "new")]:
        source = tmp / (label + ".cpp")
        exe = tmp / label
        source.write_text("#include <cstring>\n" + edit[side])
        subprocess.run(["g++", "-std=c++11", "-O3", "-ffast-math",
                        "-fno-strict-aliasing", "-msse2", "-mno-avx", "-ffp-contract=off",
                        str(source), str(ROOT / "tests" / "micro_matrix.cpp"), "-o", str(exe)], check=True)
        executables[label] = exe
    samples = {label: [] for label in executables}
    for repeat in range(4):
        order = list(executables)
        if repeat % 2:
            order.reverse()
        for label in order:
            values = subprocess.check_output([str(executables[label])], text=True).split()
            samples[label].extend(float(v) for v in values)
    print(json.dumps({"unit": "ns/iteration including checksum", "samples": samples,
                      "median": {k: statistics.median(v) for k, v in samples.items()},
                      "warning": "Synthetic function microbenchmark; not emulator speed, not a rendering correctness test."}, indent=2))

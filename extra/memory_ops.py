"""Compares the peak memory of the Rust and Python versions of the 25 operations.

    uv run python run.py data                  (once, if you have not downloaded the data)
    uv run python extra/memory_ops.py          (all 25 operations)
    uv run python extra/memory_ops.py 21 22 25 (only some of them)

Each operation runs in its own process, on one thread, and the operating system reports the most
memory that process ever held. "idle" is the same program loading its inputs and then doing nothing.

Limits:
- This is the whole program: libraries, inputs, the operation and its result. An operation that needs
  less than the program used while loading shows up as no change from idle.
- In Python, operations 13, 23 and 24 also run a second method, so they show the larger of the two.
- Works on Linux and macOS.
"""
import os
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import peak

ROOT = Path(__file__).resolve().parent.parent
TARGET = Path(os.environ.get("CARGO_TARGET_DIR", ROOT / "rust" / "target"))
PROGRAMS = {
    "rust": [TARGET / "release" / "ops25"],
    "python": [sys.executable, ROOT / "python" / "bench_ops25.py"],
}


def measure(side, number):
    """(operation name, peak MB, footprint MB or None) for one run of one operation. Number 0 is idle."""
    env = {**os.environ, "GIS_BENCH_THREADS": "1"}
    output, code, mb, footprint = peak.run([*PROGRAMS[side], number], env)
    if code:
        sys.exit(f"{side} operation {number} stopped with an error.")
    return output.split("\t")[0] or "idle", mb, footprint


def main():
    numbers = [0] + ([int(n) for n in sys.argv[1:]] or list(range(1, 26)))
    subprocess.run(["cargo", "build", "--release", "--locked", "--bin", "ops25"], cwd=ROOT / "rust", check=True)
    folder = ROOT / "results" / "local"
    folder.mkdir(parents=True, exist_ok=True)
    rows = ["test\trust_mb\tpython_mb\trust_footprint_mb\tpython_footprint_mb"]
    print(f"{'peak memory, MB':<24}{'Rust':>8}{'Python':>8}")
    # Two at a time is fine here, because other programs do not change a process's own peak.
    with ThreadPoolExecutor(2) as workers:
        jobs = [[workers.submit(measure, side, n) for side in PROGRAMS] for n in numbers]
        for rust, python in jobs:
            (name, r, rf), (_, p, pf) = rust.result(), python.result()
            print(f"{name:<24}{r:>8.0f}{p:>8.0f}", flush=True)
            rows.append(f"{name}\t{r:.1f}\t{p:.1f}\t{'' if rf is None else round(rf, 1)}\t{'' if pf is None else round(pf, 1)}")
    (folder / "memory_ops.tsv").write_text("\n".join(rows) + "\n", encoding="utf-8")
    print("\nSaved in results/local/memory_ops.tsv")


if __name__ == "__main__":
    main()

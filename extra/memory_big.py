"""Peak memory of two bigger jobs, each written in more than one way: NDVI and a point-in-polygon join.

    uv run python extra/memory_big.py            151 million cells and 10 million points, needs about 4 GB free
    uv run python extra/memory_big.py --large    268 million cells and 20 million points, needs about 8 GB free

The jobs are in memory_jobs.py and rust/src/bin/memory.rs. Each one runs on its own, one after the other.
"""
import os
import subprocess
import sys
from pathlib import Path

import peak

ROOT = Path(__file__).resolve().parent.parent
DATA = Path(os.environ.get("GIS_BENCH_DATA", ROOT / "data"))
TARGET = Path(os.environ.get("CARGO_TARGET_DIR", ROOT / "rust" / "target"))
SIDES = {"rust": [TARGET / "release" / "memory"], "python": [sys.executable, ROOT / "extra" / "memory_jobs.py"]}
LARGE = "--large" in sys.argv
TILES, MILLIONS = ("4", 20) if LARGE else ("3", 10)

subprocess.run(["cargo", "build", "--release", "--locked", "--bin", "memory"], cwd=ROOT / "rust", check=True)
points = DATA / f"points_{MILLIONS}m.bin"
if not points.exists():
    # In its own process: on Linux a program's peak starts from the size of the program that launched it.
    make = (f"import numpy as np, sys; r, n = np.random.default_rng(1), {MILLIONS}_000_000; "
            "np.column_stack([r.uniform(-180, 180, n), r.uniform(-60, 80, n)]).tofile(sys.argv[1])")
    subprocess.run([sys.executable, "-c", make, str(points)], check=True)

jobs = [("rust", "idle"), ("python", "idle"), ("rust", "read"), ("rust", "read-no-cache")]
jobs += [(side, job, TILES) for side, job in
         (("python", "ndvi"), ("rust", "ndvi-grids"), ("python", "ndvi-blocks"), ("rust", "ndvi"))]
jobs += [(side, job, str(points)) for job in ("join", "join-blocks") for side in ("python", "rust")]
rows = ["side\tjob\tpeak_mb\tfootprint_mb\tresult"]
print(rows[0])
for side, *job in jobs:
    out, code, mb, footprint = peak.run([*SIDES[side], *job])
    rows.append(f"{side}\t{job[0]}\t{mb:.0f}\t{'' if footprint is None else round(footprint)}\t{out.strip() if code == 0 else 'FAILED'}")
    print(rows[-1], flush=True)
folder = ROOT / "results" / "local"
folder.mkdir(parents=True, exist_ok=True)
(folder / f"memory_big{'_large' if LARGE else ''}.tsv").write_text("\n".join(rows) + "\n", encoding="utf-8")

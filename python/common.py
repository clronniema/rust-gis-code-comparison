"""Shared by the Python benchmarks: finding the data, loading it, and timing."""
import os
import struct
import time
from pathlib import Path

import numpy as np
import shapely

ROOT = Path(__file__).resolve().parent.parent
DATA = Path(os.environ.get("GIS_BENCH_DATA", ROOT / "data"))
MANY_THREADS = int(os.environ.get("GIS_BENCH_THREADS", "4"))


def save_shapes(name, shapes):
    """Write geometries so that both languages can read them: a count, then a length and WKB each."""
    with open(DATA / name, "wb") as f:
        f.write(struct.pack("<I", len(shapes)))
        for wkb in shapely.to_wkb(np.asarray(shapes), output_dimension=2):
            f.write(struct.pack("<I", len(wkb)))
            f.write(wkb)


def load_shapes(name):
    raw = (DATA / name).read_bytes()
    at, shapes = 4, []
    while at < len(raw):
        (length,) = struct.unpack_from("<I", raw, at)
        at += 4
        shapes.append(raw[at : at + length])
        at += length
    return shapely.from_wkb(shapes)


def load_xy(name):
    return np.fromfile(DATA / name).reshape(-1, 2)


def report(test, seconds, check, side="python", threads=1):
    """Print one result row, tab separated. The columns match rust/src/lib.rs."""
    s = sorted(seconds)
    print(test, side, threads, *(f"{x:.6f}" for x in (s[len(s) // 2], s[0], s[-1])),
          len(s), f"{check:.6f}", sep="\t", flush=True)


def timed(test, run, check=float, fresh=None, side="python", threads=1):
    """Time `run` five times, or three times if three runs already took over six seconds.

    `check` turns the last result into one number, which is compared with the Rust result.
    `fresh`, if given, makes new inputs before each run and is not timed. Use it when a library
    remembers work from the previous run: GeoPandas keeps its spatial index, for example, and
    reusing it would leave part of the job out of every run after the first.
    """
    seconds, result = [], None
    while len(seconds) < 5 and not (len(seconds) == 3 and sum(seconds) > 6):
        result = None  # free the previous result before the clock starts
        inputs = fresh() if fresh else ()
        start = time.perf_counter()
        result = run(*inputs)
        seconds.append(time.perf_counter() - start)
    report(test, seconds, check(result), side, threads)

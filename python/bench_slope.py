"""Slope four ways: a plain Python loop, that loop rewritten in Rust and called from Python
(fast_slope/), and xarray-spatial, which compiles its loop with Numba.

The plain loop runs on 500 by 500 cells. Scale it by cell count to compare it with a full grid.
"""
import math
import os

os.environ["RAYON_NUM_THREADS"] = os.environ.get("RAYON_NUM_THREADS", "1")  # read by fast_slope
import fast_slope
import numpy as np
import rasterio

import ops
from common import DATA, timed

threads = int(os.environ["RAYON_NUM_THREADS"])
with rasterio.open(DATA / "dem.tif") as f:
    dem = f.read(1)
small = dem[:500, :500].copy()
dy = 111_320 / 3600
dx = dy * math.cos(math.radians(49.5))


def slope_loop(z, dx, dy):
    out = np.full(z.shape, np.nan, "f4")
    z = z.tolist()  # plain lists are quicker to loop over than arrays
    for r in range(1, len(z) - 1):
        a, b, c = z[r - 1], z[r], z[r + 1]
        for k in range(1, len(b) - 1):
            gx = ((a[k+1] + 2*b[k+1] + c[k+1]) - (a[k-1] + 2*b[k-1] + c[k-1])) / (8*dx)
            gy = ((c[k-1] + 2*c[k] + c[k+1]) - (a[k-1] + 2*a[k] + a[k+1])) / (8*dy)
            out[r, k] = math.degrees(math.atan(math.hypot(gx, gy)))
    return out


def mean(grid):
    return grid[np.isfinite(grid)].mean(dtype="f8")


if threads == 1:
    timed("slope_small", lambda: slope_loop(small, dx, dy), mean, side="python-loop")
    ops.slope(small, dx, dy)  # the first call compiles the function, so leave it out
    timed("slope_full", lambda: ops.slope(dem, dx, dy), mean, side="numba")
timed("slope_small", lambda: fast_slope.slope(small, dx, dy), mean, side="rust-from-python", threads=threads)
timed("slope_full", lambda: fast_slope.slope(dem, dx, dy), mean, side="rust-from-python", threads=threads)

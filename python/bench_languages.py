"""The four calculations from the C, C++ and Rust comparison, in NumPy. One thread, seven runs.

These NumPy versions were added for this repository. The published table covers C, C++ and Rust only.
Generating the random inputs takes a while, because it repeats the exact generator the others use.
"""
import math
import time

import numpy as np

from common import report

W, H, NP, NV, ND = 4800, 2700, 200_000, 2000, 5_000_000


def random_numbers(count):
    """The xorshift generator used in the C, C++ and Rust versions."""
    s, mask = 88172645463325252, 2**64 - 1
    for _ in range(count):
        s ^= (s << 13) & mask
        s ^= s >> 7
        s ^= (s << 17) & mask
        yield (s >> 11) / 9007199254740992.0


def slope(z):
    a, b, c = z[:-2], z[1:-1], z[2:]
    gx = ((a[:, 2:] + 2 * b[:, 2:] + c[:, 2:]) - (a[:, :-2] + 2 * b[:, :-2] + c[:, :-2])) / 240
    gy = ((c[:, :-2] + 2 * c[:, 1:-1] + c[:, 2:]) - (a[:, :-2] + 2 * a[:, 1:-1] + a[:, 2:])) / 240
    return np.sqrt(gx * gx + gy * gy)


def points_inside(px, py, x, y):
    inside = np.zeros(len(x), bool)
    for i in range(len(px)):  # one edge at a time, against every point at once
        crosses = (py[i] > y) != (py[i - 1] > y)
        at = np.flatnonzero(crosses)
        edge = (px[i - 1] - px[i]) * (y[at] - py[i]) / (py[i - 1] - py[i]) + px[i]
        inside[at] ^= x[at] < edge
    return int(inside.sum())


def haversine(a, b, c, d):
    r = math.pi / 180
    p, q = np.sin((c - a) * r / 2), np.sin((d - b) * r / 2)
    return (2 * 6371008.8 * np.arcsin(np.sqrt(p * p + np.cos(a * r) * np.cos(c * r) * q * q))).sum()


def seven_times(name, run, check=float):
    seconds = []
    for _ in range(7):
        start = time.perf_counter()
        result = run()
        seconds.append(time.perf_counter() - start)
    report(name, seconds, check(result), side="numpy")


numbers = np.fromiter(random_numbers(W * H + NV + 4 * ND), "f8", W * H + NV + 4 * ND)
grid = (numbers[: W * H] * 100).astype("f4").reshape(H, W)
angle, radius = 2 * math.pi * np.arange(NV) / NV, 50 + 40 * numbers[W * H : W * H + NV]
px, py = radius * np.cos(angle), radius * np.sin(angle)
x, y, u, v = numbers[W * H + NV :].reshape(-1, 4).T * np.array([[180], [360], [180], [360]]) - np.array(
    [[90], [180], [90], [180]])

seven_times("slope", lambda: slope(grid), lambda r: r.sum(dtype="f8"))
seven_times("point_in_polygon", lambda: points_inside(px, py, x[:NP], y[:NP] / 2))
seven_times("haversine", lambda: haversine(x, y, u, v))
seven_times("sort", lambda: np.sort(x), lambda r: r[ND // 2])

"""Splits the dissolve, join, buffer and reprojection into parts, to show where the time goes."""
import time
from concurrent.futures import ThreadPoolExecutor

import numpy as np
import pyproj
import shapely

import ops
from common import MANY_THREADS, load_shapes, load_xy, report, timed

areas, xy, lonlat = load_shapes("areas.bin"), load_xy("points.bin"), load_xy("points_utm10.bin")
points = shapely.points(xy)


def total_area(shapes):
    return shapely.area(shapes).sum()


def built(tree):
    tree.query(shapely.Point(0, 0))  # Shapely builds the index at the first query
    return tree


# Dissolve
timed("dissolve_in_pairs", lambda: shapely.union_all(areas), total_area)
timed("dissolve_no_overlaps", lambda: shapely.coverage_union_all(areas), total_area)

# Join: finding candidate pairs by bounding box, then testing them exactly
area_tree, point_tree = built(shapely.STRtree(areas)), built(shapely.STRtree(points))
timed("join_box_search", lambda: area_tree.query(points).shape[1])
timed("join_box_search+points_indexed", lambda: point_tree.query(areas).shape[1])
p, a = area_tree.query(points)
timed("join_exact_test+unprepared", lambda: shapely.intersects(areas[a], points[p]).sum())
prepared = load_shapes("areas.bin")
shapely.prepare(prepared)
timed("join_exact_test", lambda: shapely.intersects(prepared[a], points[p]).sum())

# Join with areas on the left: its stages, with the search on one thread and on several
workers = ThreadPoolExecutor(MANY_THREADS)
parts = np.array_split(areas[np.random.default_rng(0).permutation(len(areas))], 32)
stages = {"join_make_points": [], "join_build_index": [], "join_search": [], "join_search_threads": []}
for _ in range(5):
    t0 = time.perf_counter()
    made = shapely.points(xy)
    t1 = time.perf_counter()
    tree = built(shapely.STRtree(made))
    t2 = time.perf_counter()
    hits = tree.query(areas, predicate="intersects").shape[1]
    t3 = time.perf_counter()
    list(workers.map(lambda part: tree.query(part, predicate="intersects"), parts))
    t4 = time.perf_counter()
    for name, seconds in zip(stages, (t1 - t0, t2 - t1, t3 - t2, t4 - t3)):
        stages[name].append(seconds)
for name, seconds in stages.items():
    threaded = name.endswith("_threads")
    report(name.removesuffix("_threads"), seconds, hits, threads=MANY_THREADS if threaded else 1)

# Buffer: full outlines, against outlines simplified first
timed("buffer", lambda: ops.buffer(areas, 0.1), total_area)
simplified = load_shapes("areas_simplified.bin")
timed("buffer_simplified", lambda: ops.buffer(simplified, 0.1), total_area)

# Reproject: one call for a million points, against one call per point (20,000 points)
to_utm = pyproj.Transformer.from_crs(4326, 32610, always_xy=True)
timed("reproject_one_call", lambda: to_utm.transform(lonlat[:, 0], lonlat[:, 1]), lambda r: r[0].mean())
timed("reproject_20000_calls", lambda: sum(to_utm.transform(x, y)[0] for x, y in lonlat[:20_000]) / 20_000)

vertices = shapely.get_num_coordinates(areas)
print(f"# candidate pairs {len(a)}; mean vertices of a candidate area {vertices[a].mean():.0f}, "
      f"of any area {vertices.mean():.0f}")

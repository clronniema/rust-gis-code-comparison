"""The first speed test: dissolve, join, buffer and reproject."""
from concurrent.futures import ThreadPoolExecutor

import geopandas as gpd
import numpy as np
import pyproj
import shapely

import ops
from common import MANY_THREADS, load_shapes, load_xy, timed

areas, xy, lonlat = load_shapes("areas.bin"), load_xy("points.bin"), load_xy("points_utm10.bin")
points = shapely.points(xy)
workers = ThreadPoolExecutor(MANY_THREADS)


def total_area(shapes):
    return shapely.area(shapes).sum()


def frames():
    """New frames for every run, because GeoPandas keeps the spatial index of the previous join."""
    return (gpd.GeoDataFrame(geometry=points.copy(), crs=4326),
            gpd.GeoDataFrame(geometry=areas.copy(), crs=4326))


def shuffled_parts(n):
    """Shuffle first, so that the largest areas do not all land on one thread."""
    order = np.random.default_rng(0).permutation(len(areas))
    return np.array_split(areas[order], n)


def join_threads():
    tree = shapely.STRtree(shapely.points(xy))
    count = lambda part: tree.query(part, predicate="intersects").shape[1]
    return sum(workers.map(count, shuffled_parts(32)))


def buffer_threads():
    return sum(workers.map(lambda part: total_area(ops.buffer(part, 0.1)), shuffled_parts(64)))


timed("dissolve", lambda: ops.dissolve_default(areas), total_area)
timed("dissolve+coverage_method", lambda: ops.dissolve(areas), total_area)
timed("join", ops.points_in_polygons, len, fresh=frames)
timed("join+points_on_left", lambda p, a: gpd.sjoin(p, a, predicate="intersects"), len, fresh=frames)
timed("join", join_threads, threads=MANY_THREADS)
timed("buffer", lambda: ops.buffer(areas, 0.1), total_area)
timed("buffer", buffer_threads, threads=MANY_THREADS)
to_utm = pyproj.Transformer.from_crs(4326, 32610, always_xy=True)
timed("reproject", lambda: ops.reproject_points(to_utm, lonlat[:, 0], lonlat[:, 1]), lambda r: r[0].mean())

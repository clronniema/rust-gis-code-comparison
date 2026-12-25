"""Times the 25 operations in ops.py on one thread.

Usage: bench_ops25.py [numbers or ranges], for example `bench_ops25.py 1-9 12`. Default: all 25.
"""
import math
import sys
import tempfile
from pathlib import Path

import geopandas as gpd
import numpy as np
import pyproj
import rasterio
import shapely
from rasterio.transform import from_origin

import ops
from common import DATA, load_shapes, load_xy, timed

wanted = set()
for arg in sys.argv[1:] or ["1-25"]:
    first, _, last = arg.partition("-")
    wanted |= set(range(int(first), int(last or first) + 1))


def op(number, name, run, check=float, fresh=None, suffix=""):
    if number in wanted:
        timed(f"{number:02}_{name}{suffix}", run, check, fresh)


def mean(grid):
    """Mean of the cells that hold a number."""
    return grid[np.isfinite(grid)].mean(dtype="f8")


def total_area(shapes):
    return shapely.area(shapes).sum()


# Inputs. None of this is timed.
areas = load_shapes("areas.bin")
xy, lonlat, towns = load_xy("points.bin"), load_xy("points_utm10.bin"), load_xy("towns.bin")
points = shapely.points(xy)
frame = gpd.GeoDataFrame(geometry=areas, crs=4326)
geod = pyproj.Geod(ellps="WGS84")
with rasterio.open(DATA / "dem.tif") as f:
    dem, dem_grid = f.read(1), f.transform
tmp = Path(tempfile.gettempdir())

# Files
op(1, "read_vector", lambda: ops.read_vector(DATA / "ne_10m_admin_1_states_provinces.shp"), len)
fgb, tif = tmp / "gis_bench_python.fgb", tmp / "gis_bench_python.tif"
op(2, "write_vector", lambda: ops.write_vector(fgb, frame), lambda _: fgb.stat().st_size)
op(3, "read_raster", lambda: ops.read_raster(DATA / "dem.tif"), mean)
op(4, "write_raster", lambda: ops.write_raster(tif, dem), lambda _: tif.stat().st_size)

# Measuring and reshaping
to_utm = pyproj.Transformer.from_crs(4326, 32610, always_xy=True)
op(5, "reproject_points", lambda: ops.reproject_points(to_utm, lonlat[:, 0], lonlat[:, 1]),
   lambda r: r[0].mean())
op(6, "geodesic_area", lambda: ops.geodesic_areas(geod, areas), lambda r: sum(r) / 1e6)
op(7, "geodesic_distance", lambda: ops.geodesic_distances(geod, xy, xy[::-1]), lambda r: r.sum() / 1e6)
op(8, "centroid", lambda: ops.centroids(areas), lambda r: shapely.get_x(r).sum())
op(9, "convex_hull", lambda: ops.convex_hulls(areas), total_area)
op(10, "simplify", lambda: ops.simplify(areas, 0.01), lambda r: shapely.get_num_coordinates(r).sum())
op(11, "check_validity", lambda: ops.count_valid(areas))
op(12, "buffer", lambda: ops.buffer(areas, 0.1), total_area)

# Overlay
op(13, "dissolve", lambda: ops.dissolve(areas), total_area)
op(13, "dissolve", lambda: ops.dissolve_default(areas), total_area, suffix="+default_method")
i, j = np.meshgrid(np.arange(72), np.arange(36), indexing="ij")
cells = shapely.box(-180 + 5 * i, -90 + 5 * j, -175 + 5 * i, -85 + 5 * j).ravel()
op(14, "intersect", lambda: ops.intersect(areas, cells), total_area)
if 15 in wanted:
    roads = gpd.read_file(DATA / "ne_10m_roads.shp", columns=[]).geometry.values
    lines = shapely.get_parts(np.asarray(roads))
    # A new boundary each time, because Shapely remembers that it was prepared.
    op(15, "clip_lines", lambda usa: ops.clip_lines(lines, usa), lambda r: shapely.length(r).sum(),
       fresh=lambda: (load_shapes("usa.bin")[0],))
angle = np.arange(65) % 64 * math.pi / 32
ring = [towns[:, 0:1] + 0.25 * np.cos(angle), towns[:, 1:2] + 0.25 * np.sin(angle)]
circles = shapely.polygons(np.stack(ring, -1))
op(16, "erase", lambda: ops.erase(areas, circles), total_area)

# Finding and joining
corner = load_xy("windows.bin")
windows = shapely.box(corner[:, 0], corner[:, 1], corner[:, 0] + 1, corner[:, 1] + 1)
op(17, "select_by_window", lambda: ops.select_by_window(points, windows))
# New frames each time, because GeoPandas keeps the spatial index of the previous join.
op(18, "points_in_polygons", ops.points_in_polygons, len, fresh=lambda: (
    gpd.GeoDataFrame(geometry=points.copy(), crs=4326), gpd.GeoDataFrame(geometry=areas.copy(), crs=4326)))
op(19, "nearest_neighbour", lambda: ops.nearest_place(xy, towns), lambda r: r[0].sum() / 1e6)
town_points = shapely.MultiPoint(towns)
op(20, "voronoi", lambda: ops.voronoi(town_points), len)

# Rasters
if 21 in wanted:
    red, nir = (np.fromfile(DATA / f"{n}.bin", "<u2").reshape(4096, 4096) for n in ("red", "nir"))
    np.seterr(divide="ignore", invalid="ignore")
    op(21, "ndvi", lambda: ops.ndvi(red, nir), mean)
dy = 111_320 / 3600  # metres per cell, using the latitude of the middle of the tile
dx = dy * math.cos(math.radians(49.5))
if 22 in wanted:
    ops.slope(dem, dx, dy)  # the first call compiles the function, so leave it out
    op(22, "slope", lambda: ops.slope(dem, dx, dy), mean)
zones = load_shapes("zones.bin")
op(23, "zonal_mean", lambda: ops.zonal_mean(dem, zones, dem_grid), np.mean)
if 23 in wanted:
    from exactextract import exact_extract
    zone_frame = gpd.GeoDataFrame(geometry=zones, crs=4326)
    op(23, "zonal_mean", lambda: exact_extract(DATA / "dem.tif", zone_frame, "mean", output="pandas"),
       lambda r: r["mean"].mean(), suffix="+exactextract")
utm = ((500_000, 5_540_000), 30, (3740, 2440))
op(24, "warp", lambda: ops.warp_to_utm(dem, dem_grid, *utm), mean)
op(24, "warp", lambda: ops.warp_to_utm(dem, dem_grid, *utm, tolerance=0), mean, suffix="+exact_projection")
world = from_origin(-180, 90, 0.05, 0.05)
op(25, "rasterise", lambda: ops.rasterize(areas, (3600, 7200), world), lambda r: (r > 0).sum())

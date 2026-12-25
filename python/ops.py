"""25 common GIS operations in Python. The names match the functions in rust/src/ops.rs.

Each one uses the fastest common package we found, on one thread. The heavy work happens in
compiled code: GDAL, GEOS, PROJ, SciPy, NumPy or Numba.
"""
import geopandas as gpd
import numpy as np
import pyproj
import rasterio
import shapely
import xarray as xr
import xrspatial
from rasterio import features, warp
from rasterio.transform import from_origin
from scipy.spatial import cKDTree


# Operation 1
def read_vector(path):
    return gpd.read_file(path)


# Operation 2
def write_vector(path, areas):
    areas.to_file(path, driver="FlatGeobuf")  # also builds the spatial index


# Operation 3
def read_raster(path):
    with rasterio.open(path) as f:
        return f.read(1)


# Operation 4
def write_raster(path, dem):
    rows, cols = dem.shape
    with rasterio.open(
        path, "w", driver="GTiff", width=cols, height=rows, count=1, dtype="float32", crs=4326,
        transform=from_origin(-123, 50, 1 / 3600, 1 / 3600),
        tiled=True, blockxsize=256, blockysize=256, compress="deflate",
    ) as f:
        f.write(dem, 1)


# Operation 5
def reproject_points(to_utm, lon, lat):
    return to_utm.transform(lon, lat)


# Operation 6
def geodesic_areas(geod, areas):
    return [abs(geod.geometry_area_perimeter(a)[0]) for a in areas]  # square metres


# Operation 7
def geodesic_distances(geod, start, end):
    return geod.inv(start[:, 0], start[:, 1], end[:, 0], end[:, 1])[2]  # metres


# Operation 8
def centroids(areas):
    return shapely.centroid(areas)


# Operation 9
def convex_hulls(areas):
    return shapely.convex_hull(areas)


# Operation 10
def simplify(areas, tolerance):
    return shapely.simplify(areas, tolerance, preserve_topology=False)


# Operation 11
def count_valid(areas):
    return shapely.is_valid(areas).sum()


# Operation 12
def buffer(areas, distance):
    return shapely.buffer(areas, distance, quad_segs=16)


# Operation 13
def dissolve(areas):
    return shapely.coverage_union_all(areas)  # only valid when areas do not overlap


def dissolve_default(areas):
    return shapely.union_all(areas)  # works on any areas, but much slower


# Operation 14
def intersect(areas, cells):
    left, right = shapely.STRtree(cells).query(areas, predicate="intersects")
    pieces = shapely.intersection(areas[left], cells[right])
    return pieces[shapely.area(pieces) > 0]


# Operation 15
def clip_lines(lines, boundary):
    # Much faster than geopandas.clip: only lines that cross the boundary are cut.
    shapely.prepare(boundary)
    touching = lines[shapely.intersects(boundary, lines)]
    inside = shapely.contains_properly(boundary, touching)
    return np.concatenate([touching[inside], shapely.intersection(touching[~inside], boundary)])


# Operation 16
def erase(areas, circles):
    area, circle = shapely.STRtree(circles).query(areas, predicate="intersects")
    order = np.argsort(area, kind="stable")
    area, circle = area[order], circle[order]
    hit, first = np.unique(area, return_index=True)
    groups = np.split(circles[circle], first[1:])
    holes = np.array([shapely.union_all(group) for group in groups])
    out = areas.copy()
    out[hit] = shapely.difference(areas[hit], holes)
    return out


# Operation 17
def select_by_window(points, windows):
    return shapely.STRtree(points).query(windows).shape[1]


# Operation 18
def points_in_polygons(points, areas):
    # Areas on the left. With the points on the left, GeoPandas is about 9 times slower.
    return gpd.sjoin(areas, points, predicate="intersects")


# Operation 19
def nearest_place(points, places):
    return cKDTree(places).query(points)


# Operation 20
def voronoi(places):
    return shapely.get_parts(shapely.voronoi_polygons(places))


# Operation 21
def ndvi(red, nir):
    r, n = red.astype("f4"), nir.astype("f4")
    return (n - r) / (n + r)


# Operation 22
def slope(dem, dx, dy):
    grid = xr.DataArray(dem, dims=("y", "x"), attrs={"res": (dx, dy)})
    return xrspatial.slope(grid).values


# Operation 23
def zonal_mean(dem, zones, transform):
    labels = rasterize(zones, dem.shape, transform).ravel()
    n = len(zones) + 1
    sums = np.bincount(labels, weights=dem.ravel(), minlength=n)
    return (sums / np.bincount(labels, minlength=n))[1:]


# Operation 24
def warp_to_utm(dem, transform, origin, size, shape, tolerance=0.125):
    # GDAL approximates the projection to within `tolerance` pixels. 0 makes it exact, like the Rust code.
    out = np.full(shape, np.nan, "f4")
    warp.reproject(
        dem, out, src_transform=transform, src_crs=4326,
        dst_transform=from_origin(*origin, size, size), dst_crs=32610, dst_nodata=np.nan,
        resampling=warp.Resampling.bilinear, tolerance=tolerance, num_threads=1,
    )
    return out


# Operation 25
def rasterize(shapes, shape, transform):
    labelled = ((s, i + 1) for i, s in enumerate(shapes))
    return features.rasterize(
        labelled, out_shape=shape, transform=transform, all_touched=True, dtype="int32"
    )

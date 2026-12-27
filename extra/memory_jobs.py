"""Memory test: one job per process, so the operating system can report its peak memory.
Usage: memory_jobs.py idle | areas | ndvi K | ndvi-blocks K | join POINTS_FILE | join-blocks POINTS_FILE"""
import sys
from pathlib import Path
import numpy as np
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "python"))
from common import DATA, load_shapes
job, arg = sys.argv[1], (sys.argv[2:] + [None])[0]

def band(name, k):
    return np.tile(np.fromfile(DATA / f"{name}.bin", "<u2").reshape(4096, 4096), (k, k))

def ndvi(red, nir):
    r, n = red.astype("f4"), nir.astype("f4")
    return (n - r) / (n + r)

def score(out):
    # One row at a time, so that checking the answer does not add to the peak.
    return round(sum(np.nansum(row, dtype="f8") for row in out) * 1000 / out.size)

np.seterr(all="ignore")
if job == "idle":
    import geopandas
    result = 0
elif job == "numpy":
    result = 0
elif job == "areas":
    import geopandas
    a = load_shapes("areas.bin"); result = len(a)
elif job == "points":
    import geopandas, shapely
    p = shapely.points(np.fromfile(arg).reshape(-1, 2)); result = len(p)
elif job == "ndvi":
    red, nir = band("red", int(arg)), band("nir", int(arg))
    result = score(ndvi(red, nir))
elif job == "ndvi-blocks":
    red, nir = band("red", int(arg)), band("nir", int(arg))
    out = np.empty(red.shape, "f4")
    for i in range(0, len(red), 256):
        out[i:i + 256] = ndvi(red[i:i + 256], nir[i:i + 256])
    result = score(out)
else:
    import geopandas as gpd, shapely
    areas = gpd.GeoDataFrame(geometry=load_shapes("areas.bin"), crs=4326)
    def join(xy):
        points = gpd.GeoDataFrame(geometry=gpd.points_from_xy(xy[:, 0], xy[:, 1]), crs=4326)
        return len(gpd.sjoin(areas, points, predicate="intersects"))
    if job == "join":
        result = join(np.fromfile(arg).reshape(-1, 2))
    else:
        result, at = 0, 0
        while len(xy := np.fromfile(arg, count=2_000_000, offset=at).reshape(-1, 2)):
            result += join(xy); at += xy.nbytes
print(result)

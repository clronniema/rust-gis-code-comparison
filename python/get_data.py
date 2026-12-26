"""Download the public data (about 100 MB) and build the inputs that both languages read."""
import hashlib
import io
import os
import ssl
import sys
import urllib.request
import zipfile

os.environ.setdefault("GDAL_DISABLE_READDIR_ON_OPEN", "EMPTY_DIR")
if "SSL_CERT_FILE" in os.environ:  # lets rasterio work behind a company proxy
    os.environ.setdefault("GDAL_CURL_CA_BUNDLE", os.environ["SSL_CERT_FILE"])
import certifi
import geopandas as gpd
import numpy as np
import rasterio
import shapely
from rasterio.windows import Window

from common import DATA, load_shapes, save_shapes

NATURAL_EARTH = "https://naturalearth.s3.amazonaws.com/5.1.2/10m_cultural/"
COPERNICUS = "https://copernicus-dem-30m.s3.amazonaws.com/"
TILE = "Copernicus_DSM_COG_10_N49_00_W123_00_DEM"
SENTINEL = ("https://sentinel-cogs.s3.us-west-2.amazonaws.com/sentinel-s2-l2a-cogs/"
            "10/U/EV/2024/8/S2A_10UEV_20240807_0_L2A/")

# SHA-256 of the files this code was tested with.
DOWNLOADS = {
    "ne_10m_admin_1_states_provinces": "efc59726337323058f9446210adc96673179cd344e053666ee3d28cb58ba2b05",
    "ne_10m_admin_0_countries": "ce1ac7036499a0edd641fbc093cd209a98f96a49d2eca8480aaacad35138a7f6",
    "ne_10m_roads": "880b235383a1e1ccf33f4ea6f82b6755a2ffbce07e3974e412b43e88fe954ae9",
    "ne_10m_populated_places": "cd149186f03d2603e0410da399b980a4357d0ac32d3a2305a49ed3dffcc41d7b",
    "dem.tif": "bf958587e4ea18408e64e4b5eab00c55557666d6a6d3842d61c0dc4d9752b410",
}


# Python from python.org on a Mac has no certificates of its own, so use the ones from certifi.
CERTIFICATES = ssl.create_default_context(cafile=os.environ.get("SSL_CERT_FILE", certifi.where()))


def sha256(raw):
    return hashlib.sha256(raw).hexdigest()


def download(url, expected):
    print("downloading", url, flush=True)
    request = urllib.request.Request(url, headers={"User-Agent": "gis-bench"})
    with urllib.request.urlopen(request, timeout=300, context=CERTIFICATES) as response:
        raw = response.read()
    if sha256(raw) != expected:
        sys.exit(f"{url}\nhas changed since this code was tested, so the results would not be "
                 f"comparable.\nexpected SHA-256 {expected}\nfound            {sha256(raw)}")
    return raw


def fetch():
    for name, expected in DOWNLOADS.items():
        if name == "dem.tif":
            if not (DATA / name).exists():
                raw = download(f"{COPERNICUS}{TILE}/{TILE}.tif", expected)
                (DATA / name).write_bytes(raw)
        elif not (DATA / f"{name}.shp").exists():
            raw = download(f"{NATURAL_EARTH}{name}.zip", expected)
            with zipfile.ZipFile(io.BytesIO(raw)) as z:
                for member in z.namelist():
                    if member.startswith(name) and "/" not in member:
                        (DATA / member).write_bytes(z.read(member))
    for band, name in (("B04", "red.bin"), ("B08", "nir.bin")):
        if not (DATA / name).exists():
            print("downloading part of", SENTINEL + band + ".tif", flush=True)
            with rasterio.open(f"{SENTINEL}{band}.tif") as image:
                pixels = image.read(1, window=Window(6400, 800, 4096, 4096))
            pixels.astype("<u2").tofile(DATA / name)


def areas_only(shape):
    """Repairing an outline can leave stray lines behind. Keep only the parts that have an area."""
    if shape.geom_type in ("Polygon", "MultiPolygon"):
        return shape
    return shapely.union_all([part for part in shapely.get_parts(shape) if part.area > 0])


def build():
    print("building the inputs", flush=True)
    provinces = gpd.read_file(DATA / "ne_10m_admin_1_states_provinces.shp").geometry.values
    areas = [areas_only(shape) for shape in shapely.make_valid(np.asarray(provinces))]
    save_shapes("areas.bin", areas)
    save_shapes("areas_simplified.bin", shapely.simplify(load_shapes("areas.bin"), 0.001))
    countries = gpd.read_file(DATA / "ne_10m_admin_0_countries.shp")
    save_shapes("usa.bin", countries[countries.ADM0_A3 == "USA"].geometry.values)
    towns = gpd.read_file(DATA / "ne_10m_populated_places.shp").geometry.values
    np.unique(shapely.get_coordinates(towns), axis=0).tofile(DATA / "towns.bin")

    rng = np.random.default_rng(1)
    n = 1_000_000
    world = [rng.uniform(-180, 180, n), rng.uniform(-60, 80, n)]
    np.column_stack(world).tofile(DATA / "points.bin")
    near_utm10 = [rng.uniform(-126, -120, n), rng.uniform(35, 60, n)]
    np.column_stack(near_utm10).tofile(DATA / "points_utm10.bin")

    rng = np.random.default_rng(2)
    seeds = shapely.MultiPoint(np.column_stack([rng.uniform(-123, -122, 500), rng.uniform(49, 50, 500)]))
    # Just inside the elevation tile: geo-rasterize stops the program on zones that cross its edge.
    tile = shapely.box(-122.999, 49.001, -122.001, 49.999)
    cells = shapely.get_parts(shapely.voronoi_polygons(seeds, extend_to=tile))
    save_shapes("zones.bin", shapely.intersection(cells, tile))
    np.column_stack([rng.uniform(-180, 179, 10_000), rng.uniform(-60, 79, 10_000)]).tofile(DATA / "windows.bin")


def check():
    """Compare the inputs with the ones this code was tested with."""
    changed = [name for name, expected in INPUTS.items()
               if sha256((DATA / name).read_bytes()) != expected]
    if changed:
        print("These inputs differ from the ones this code was tested with:", ", ".join(changed))
        print("A different GEOS version can do that. The timings still compare Rust with Python fairly,"
              "\nbecause both read the same files, but totals may differ slightly from the published ones.")
    else:
        print("All inputs are identical to the ones this code was tested with.")


INPUTS = {
    "areas.bin": "2b2ce415f661d5f7c5614fafb70813c546d94402e29dc17ba1787e0f59abe8de",
    "areas_simplified.bin": "cd096f3b2d3b5b8e880f4c7062903774b207a60dc62958ab7148d86166309eed",
    "nir.bin": "e86af030b59c56ff1de8cc04296cae70d18c33de402a03c2771b7c01e9ab451d",
    "points.bin": "31ea1f1bb9ac99835672cf2110d6fdf0e6b3160f6a43b3ef79ae2130bb3da22c",
    "points_utm10.bin": "2b06d94ae6c7d1a24c524f1a47a4819ef223c4f4e8f47cd1940020d7c0acf3bf",
    "red.bin": "e0b14a12c3933703c3b5d7941c54a81f772f56ecc76bb9b793445e6081d616e5",
    "towns.bin": "ff9bba758aed3efd98c057569410822e5e342ab246add637a9303755a2d20260",
    "usa.bin": "e458fb795db98b53cea98f8860d1931fafc46af3a907765f5d2d5e0396fa1b4f",
    "windows.bin": "0f10edeb5d6cd656999209a6fca5d8f3fedba48d0d7fd8a23ac8531b607e527e",
    "zones.bin": "0aba9850684ea9dba6aecacf0abd3b394afa0a388688b75a784e136c6ad5c848",
}

if __name__ == "__main__":
    DATA.mkdir(parents=True, exist_ok=True)
    fetch()
    build()
    check()

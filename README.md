# Rust and Python for GIS: benchmark code

The same GIS operations written in Rust and in Python, so that you can run both on your own computer.
The Python side uses packages such as Shapely, GeoPandas and rasterio, which already do their heavy
work in compiled code. That makes this a comparison of libraries and methods more than of languages.

The code and the published timings were produced by Claude, an AI model, on a four-core cloud
machine and an Intel MacBook Pro. Treat the timings as a starting point to check, not as a reference.

## Run it

You need Linux, or macOS 14 or later (15 or later on Apple Silicon), with about 6 GB of free disk space and
at least 8 GB of memory. The code has been run on Ubuntu 24.04 and on an Intel Mac with macOS 14.6. Apple
Silicon and Windows are untested, and the C and C++ part will not build with Microsoft's compiler.

1. Install [uv](https://docs.astral.sh/uv/getting-started/installation/), which installs the right
   Python and packages for you.
2. Install [Rust](https://rustup.rs) with rustup. It fetches the right Rust version (1.100.1) by itself.
3. On a Mac, run `xcode-select --install` if you don't have the command line tools. On Linux, install a
   C compiler, for example with `sudo apt install build-essential`.
4. Get the code and run it:

```
git clone https://github.com/clronniema/rust-gis-code-comparison.git
cd rust-gis-code-comparison
uv sync --locked
uv run python run.py data
uv run python run.py all
```

`uv sync` also compiles a small Rust module. `data` downloads about 100 MB of public data.
`all` compiles the Rust programs, then runs every test. That took 14 minutes on
the cloud machine described below. Plug a laptop in and close other programs first, because heat, battery saving and background
work all change the times.

Your results appear in `results/local/`. Open `summary.md` there first. It shows both languages side by
side, whether they got the same answers, and which findings differ from the saved cloud run.

To run less, name one test: `ops25`, `speed_test`, `why`, `slope` or `languages`. You can also pick
operations, such as `uv run python run.py ops25 12 18-20`. Use `--name` to keep several sets of results.

## What is tested

| Test | What it does | Python code | Rust code |
|---|---|---|---|
| `ops25` | 25 common operations, from reading a Shapefile to warping a raster | `python/ops.py` | `rust/src/ops.rs` |
| `speed_test` | Dissolve, join, buffer and reproject, including Python's slower default methods | `python/bench_speed_test.py` | `rust/src/bin/speed_test.rs` |
| `why` | The same steps split into parts, to show where the time goes | `python/bench_why.py` | `rust/src/bin/why.rs` |
| `slope` | A plain Python loop, and the same loop in Rust called from Python | `python/bench_slope.py` | `fast_slope/src/lib.rs` |
| `languages` | Four short calculations in C, C++, Rust and NumPy | `python/bench_languages.py` | `rust/src/bin/languages.rs` |

`ops.py` and `ops.rs` use the same function names in the same order, so you can read them next to each
other. The C and C++ versions are in `c/`.

The [`extra`](extra) folder has later tests: memory use, SedonaDB and DuckDB against GeoPandas, and Rust
written without the GIS packages.

## How the timing works

- Each time is the median of five runs, or of three when the runs are slow. The `languages` test uses seven.
- Loading the data is not timed, except in operations 1 to 4, which test reading and writing files.
- Rust runs on one thread and on four. Python runs on one thread, apart from two four-thread rows in
  `speed_test`. Compare the one-thread columns for a like-for-like result. Change the four with `--threads`.
- Some Python libraries remember work between calls. GeoPandas keeps the spatial index of a join, for
  example. Those tests get new inputs for every run, so that the whole job is timed each time.
- "About equal" means that the slower side took no more than 1.2 times as long.
- Each test also produces a check value, such as a total area or a count. The two languages should agree
  to within 0.1%. Simplify is the known exception: Rust keeps 1.3% more vertices.

## Saved results

| Folder | What it holds |
|---|---|
| `results/cloud` | A complete run of this code on a cloud machine, made from a clean copy. |
| `results/macbook-pro` | A complete run on a MacBook Pro with an Intel Core i9-9880H, 16 GB of memory and macOS 14.6.1. |
| `results/cloud-repeat` | An earlier complete run on the same type of machine, to show how much times vary. |
| `results/extra-cloud`, `results/extra-macbook-pro` | The tests in [`extra`](extra), which has its own notes. |
| `results/published` | The original figures from 24 December 2026, made with earlier scripts. |

Apart from the Mac runs and the extra tests, these are from cloud machines reported as an Intel Xeon at 2.10 GHz with four
virtual cores and about 16 GB of memory. Specs and versions are in each folder's `machine.json`.

The two complete cloud runs gave the same check values and put all 25 operations in the same group (faster, about
equal or slower). Half of the operation times were within about 3% of each other, and most were within 10%.
Compared with the original figures, three close calls changed group: reprojecting points, erase and slope.
Treat any gap of less than about 1.3 times as too close to call.

The Mac run gave the same tally as the cloud run: on one thread, Rust was faster on 14 operations, about
equal on 3 and slower on 8. Two operations switched sides:

- **Writing a raster (4):** Rust was slower in the cloud and faster on the Mac. The Mac used rasterio 1.4.3,
  the newest version for that system. On a cloud machine that version was also about three times slower
  than 1.5.2, so this is a difference between rasterio versions.
- **Selecting by window (17):** Rust was faster in the cloud and slower on the Mac. The cause is not known.
  Package versions do not explain it.

## Versions

`uv.lock` and the two `Cargo.lock` files pin every package. Intel Macs get slightly older versions of
NumPy, Numba, pyproj and rasterio, because the newest ones have no ready-made package for macOS 14 on
Intel. Each run records the versions and your
computer's specs in `machine.json`, but not its name or serial number.

## Limits

- One dataset per operation, and areas with far more vertices than most people's data.
- The main benchmark measures time only. Memory has its own tests in [`extra`](extra).
- Totals and counts are compared, not every individual shape.
- Operation 24 is not quite like for like. GDAL approximates the projection by default, and the Rust code
  does not. The `+exact_projection` row shows GDAL without that shortcut. On Intel Macs, ignore that row:
  rasterio 1.4.3 does not act on the setting.
- Operation 4 labels its test file half a cell off the true position. This does not affect the timing.

## Licence

Anyone can use, change and share this code, with no credit needed. It is under the
[MIT No Attribution licence](LICENSE). The downloaded data has its own terms, credited below.

## Data credits

- [Natural Earth](https://www.naturalearthdata.com) 5.1.2, public domain.
- Copernicus DEM GLO-30, one tile. © DLR e.V. 2010-2014 and © Airbus Defence and Space GmbH 2014-2018,
  provided under COPERNICUS by the European Union and ESA; all rights reserved.
- Contains modified Copernicus Sentinel data 2024, from the Sentinel-2 cloud-optimised GeoTIFFs on AWS.

The data is downloaded when you run the code. None of it is stored in this repository.

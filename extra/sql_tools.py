# /// script
# requires-python = "==3.13.*"
# dependencies = ["duckdb==2.0.1", "sedonadb==0.5.0", "geoarrow-pyarrow==0.3.0", "geopandas==1.2.1", "shapely==2.2.0", "pyarrow==27.0.0", "numpy==2.5.5", "pandas"]
# ///
"""GeoPandas against two tools that use SQL: SedonaDB (Rust) and DuckDB (C++). Same data, same answers.

    uv run extra/sql_tools.py all                  everything, each in its own process
    uv run extra/sql_tools.py TOOL JOB THREADS     one job. TOOL: geopandas, sedona or duckdb

Run `uv run python run.py data` first. The packages for this test are listed at the top of this file,
and uv installs them separately from the rest. DuckDB also downloads its spatial extension.
"""
import json, os, subprocess, sys, time
from pathlib import Path

os.environ.setdefault("DO_NOT_TRACK", "1")
ROOT = Path(__file__).resolve().parent.parent
DATA = Path(os.environ.get("GIS_BENCH_DATA", ROOT / "data"))
WORK = DATA / "sql_tools"  # the same inputs as GeoParquet, and DuckDB's extension
LIMIT = 300  # seconds for one job
JOBS = ["join", "summary", "buffer", "dissolve", "reproject"]
SQL = {
    "join": "SELECT count(*) AS n FROM areas a JOIN points p ON ST_Intersects(a.geometry, p.geometry)",
    "buffer": {
        "sedona": "SELECT sum(ST_Area(ST_Buffer(geometry, 0.1, 'quad_segs=16'))) AS n FROM areas",
        "duckdb": "SELECT sum(ST_Area(ST_Buffer(geometry, 0.1, 16))) AS n FROM areas",
    },
    "dissolve": {  # SedonaDB also has ST_Union_Agg, but it was far slower
        "sedona": "SELECT ST_Area(ST_UnaryUnion(ST_Collect_Agg(geometry))) AS n FROM areas",
        "duckdb": "SELECT ST_Area(ST_Union_Agg(geometry)) AS n FROM areas",
    },
    "dissolve-coverage": {"duckdb": "SELECT ST_Area(ST_CoverageUnion_Agg(geometry)) AS n FROM areas"},
    "reproject": {
        "sedona": "SELECT avg(ST_X(ST_Transform(geometry, 'EPSG:32610'))) AS n FROM lonlat",
        "duckdb": ["SELECT avg(ST_X(ST_Transform(geometry, 'EPSG:4326', 'EPSG:32610', always_xy := true))) AS n FROM lonlat",
                   "SELECT avg(ST_X(ST_Transform(geometry, 'EPSG:32610'))) AS n FROM lonlat"],
    },
}
# A whole job: read two files, match points to areas, count and average per country, save.
SUMMARY = """SELECT a.country, count(*) AS points, avg(p.value) AS mean_value
             FROM {areas} a JOIN {points} p ON ST_Intersects(a.geometry, p.geometry) GROUP BY a.country"""


def prepare():
    """Write the same inputs as GeoParquet, which all three can read."""
    import geopandas as gpd, numpy as np, shapely
    if (WORK / "lonlat.parquet").exists():
        return
    WORK.mkdir(parents=True, exist_ok=True)
    states = gpd.read_file(DATA / "ne_10m_admin_1_states_provinces.shp")
    states = gpd.GeoDataFrame({"country": states["adm0_a3"]}, geometry=states.geometry.make_valid(), crs=4326)
    states.to_parquet(WORK / "areas.parquet", row_group_size=250)  # small groups, so threads can share them
    xy = np.fromfile(DATA / "points.bin").reshape(-1, 2)
    value = np.random.default_rng(2).random(len(xy))
    gpd.GeoDataFrame({"value": value}, geometry=shapely.points(xy), crs=4326).to_parquet(WORK / "points.parquet", row_group_size=100_000)
    lonlat = np.fromfile(DATA / "points_utm10.bin").reshape(-1, 2)
    gpd.GeoDataFrame(geometry=shapely.points(lonlat), crs=4326).to_parquet(WORK / "lonlat.parquet", row_group_size=100_000)


def geopandas_job(job):
    import geopandas as gpd, shapely
    def load(name):
        return gpd.read_parquet(WORK / f"{name}.parquet")
    if job == "summary":
        def run():
            joined = gpd.sjoin(load("areas"), load("points"), predicate="intersects")
            table = joined.groupby("country").agg(points=("value", "size"), mean_value=("value", "mean"))
            table.reset_index().to_parquet(WORK / "out_geopandas.parquet")
            return len(table), int(table.points.sum()), float((table.mean_value * table.points).sum())
        return None, lambda _: run()
    areas = load("areas") if job != "reproject" else None
    other = load("points") if job == "join" else load("lonlat") if job == "reproject" else None
    def fresh():  # new objects each time, because GeoPandas keeps its spatial index
        return [None if x is None else gpd.GeoDataFrame(geometry=x.geometry.values.copy(), crs=4326) for x in (areas, other)]
    runs = {
        "join": lambda d: len(gpd.sjoin(d[0], d[1], predicate="intersects")),
        "buffer": lambda d: float(d[0].buffer(0.1, quad_segs=16).area.sum()),
        "dissolve": lambda d: float(shapely.union_all(d[0].geometry.values).area),
        "dissolve-coverage": lambda d: float(shapely.coverage_union_all(d[0].geometry.values).area),
        "reproject": lambda d: float(d[1].to_crs(32610).geometry.x.mean()),
    }
    return fresh, runs[job]


def sedona_job(job, threads):
    import sedonadb
    sd = sedonadb.connect()
    sd.sql(f"SET datafusion.execution.target_partitions = {threads}").execute()
    if job == "summary":
        def run(_):
            sd.read_parquet(WORK / "areas.parquet").to_view("areas_file", overwrite=True)
            sd.read_parquet(WORK / "points.parquet").to_view("points_file", overwrite=True)
            table = sd.sql(SUMMARY.format(areas="areas_file", points="points_file")).to_pandas()
            table.to_parquet(WORK / "out_sedona.parquet")
            return len(table), int(table.points.sum()), float((table.mean_value * table.points).sum())
        return None, run
    for name in ("areas", "points", "lonlat"):
        sd.read_parquet(WORK / f"{name}.parquet").to_memtable().to_view(name)
    sql = SQL[job] if isinstance(SQL[job], str) else SQL[job]["sedona"]
    return None, lambda _: float(sd.sql(sql).to_pandas().iloc[0, 0])


def duckdb_job(job, threads):
    import duckdb
    db = duckdb.connect()
    db.execute(f"SET extension_directory = '{WORK}/duckdb-extensions'")  # keep it out of the home folder
    db.execute("INSTALL spatial")
    db.execute("LOAD spatial")
    db.execute(f"SET threads = {threads}")
    if job == "summary":
        def run(_):
            query = SUMMARY.format(areas=f"'{WORK}/areas.parquet'", points=f"'{WORK}/points.parquet'")
            table = db.execute(query).df()
            table.to_parquet(WORK / "out_duckdb.parquet")
            return len(table), int(table.points.sum()), float((table.mean_value * table.points).sum())
        return None, run
    for name in ("areas", "points", "lonlat"):
        db.execute(f"CREATE TABLE {name} AS SELECT * FROM '{WORK}/{name}.parquet'")
    sql = SQL[job] if isinstance(SQL[job], str) else SQL[job]["duckdb"]
    if isinstance(sql, list):  # newer versions take the source projection from the data: use the first that works
        for sql in sql:
            try:
                db.execute(sql + " LIMIT 1").fetchone()
                break
            except duckdb.Error as problem:
                print(problem, file=sys.stderr)
    return None, lambda _: float(db.execute(sql).fetchone()[0])


def one(tool, job, threads):
    make = {"geopandas": lambda: geopandas_job(job), "sedona": lambda: sedona_job(job, threads),
            "duckdb": lambda: duckdb_job(job, threads)}[tool]
    fresh, run = make()
    times, cpu, answer = [], [], None
    while len(times) < 5 and sum(times) < 15:  # slow jobs get fewer runs
        given = fresh() if fresh else None
        c, t = time.process_time(), time.perf_counter()
        answer = run(given)
        times.append(time.perf_counter() - t)
        cpu.append(time.process_time() - c)
    times_sorted = sorted(times)
    print(json.dumps({"tool": tool, "job": job, "threads": threads, "seconds": times_sorted[len(times) // 2],
                      "fastest": times_sorted[0], "slowest": times_sorted[-1], "first": times[0], "runs": len(times),
                      "cores_used": sum(cpu) / sum(times), "answer": answer}))


def everything():
    import importlib.metadata as md
    subprocess.run([sys.executable, __file__, "prepare"], check=True)
    versions = {p: md.version(p) for p in ("geopandas", "shapely", "sedonadb", "duckdb", "pyarrow", "numpy")}
    print(" ".join(f"{k} {v}" for k, v in versions.items()))
    rows = []
    plan = [("geopandas", j, 1) for j in JOBS + ["dissolve-coverage"]]
    plan += [(t, j, n) for t in ("sedona", "duckdb") for j in JOBS for n in (1, 4)]
    plan += [("duckdb", "dissolve-coverage", n) for n in (1, 4)]
    only = os.environ.get("TOOLS_ONLY")  # for example TOOLS_ONLY=sedona
    for tool, job, threads in [p for p in plan if not only or p[0] in only.split(",")]:
        try:
            done = subprocess.run([sys.executable, __file__, tool, job, str(threads)], capture_output=True, text=True,
                                  timeout=LIMIT)
        except subprocess.TimeoutExpired:
            rows.append({"tool": tool, "job": job, "threads": threads, "error": f"stopped after {LIMIT} s"})
            print(f"{tool:10} {job:18} {threads}  stopped after {LIMIT} s", flush=True)
            continue
        lines = [l for l in done.stdout.splitlines() if l.startswith("{")]
        if done.returncode or not lines:
            error = (done.stderr.strip().splitlines() or ["no output"])[-1][:300]
            rows.append({"tool": tool, "job": job, "threads": threads, "error": error})
            print(f"{tool:10} {job:18} {threads}  FAILED: {error}", flush=True)
            continue
        r = json.loads(lines[-1])
        rows.append(r)
        print(f"{tool:10} {job:18} {threads}  {r['seconds']:8.3f} s  ({r['fastest']:.3f} to {r['slowest']:.3f}, "
              f"{r['cores_used']:.1f} cores)  {r['answer']}", flush=True)
    folder = ROOT / "results" / "local"
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "sql_tools.json").write_text(json.dumps({"versions": versions, "rows": rows}, indent=1))


if __name__ == "__main__":
    if sys.argv[1:] == ["prepare"]:
        prepare()
    elif sys.argv[1:] == ["all"]:
        everything()
    else:
        one(sys.argv[1], sys.argv[2], int(sys.argv[3]))

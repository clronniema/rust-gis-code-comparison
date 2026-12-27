# /// script
# requires-python = "==3.13.*"
# dependencies = ["duckdb==2.0.1"]
# ///
"""Is there a faster way to write the DuckDB join? Run extra/sql_tools.py first, which makes the inputs.

    uv run extra/duckdb_join.py              four threads
    uv run extra/duckdb_join.py 1            another number of threads
"""
import os
import sys
import time
from pathlib import Path

import duckdb

DATA = Path(os.environ.get("GIS_BENCH_DATA", Path(__file__).resolve().parent.parent / "data")) / "sql_tools"
db = duckdb.connect()
db.execute(f"SET extension_directory = '{DATA}/duckdb-extensions'")
db.execute("INSTALL spatial")
db.execute("LOAD spatial")
db.execute(f"SET threads = {int(sys.argv[1]) if len(sys.argv) > 1 else 4}")
for name in ("areas", "points"):
    db.execute(f"CREATE TABLE {name} AS SELECT * FROM '{DATA}/{name}.parquet'")
A, P = "a.geometry", "p.geometry"
TESTS = {
    "as in sql_tools.py": f"areas a JOIN points p ON ST_Intersects({A}, {P})",
    "points first": f"points p JOIN areas a ON ST_Intersects({A}, {P})",
    "arguments swapped": f"points p JOIN areas a ON ST_Intersects({P}, {A})",
    "ST_Contains": f"points p JOIN areas a ON ST_Contains({A}, {P})",
    "ST_Within": f"points p JOIN areas a ON ST_Within({P}, {A})",
    "ST_ContainsProperly": f"points p JOIN areas a ON ST_ContainsProperly({A}, {P})",
    "ST_DWithin, distance 0": f"points p JOIN areas a ON ST_DWithin({A}, {P}, 0)",
}
for label, source in TESTS.items():
    start = time.perf_counter()
    count = db.execute(f"SELECT count(*) FROM {source}").fetchone()[0]
    print(f"{label:24} {time.perf_counter() - start:8.2f} s  {count}", flush=True)

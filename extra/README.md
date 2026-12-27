# Extra tests

These came after the main benchmark, so `run.py` does not run them. Follow the steps in the
[main README](../README.md) first, up to and including `uv run python run.py data`. Run everything from the
top folder of the repository. New results go to `results/local/`, or are only printed.

| Question | Command | Files |
|---|---|---|
| Are SedonaDB (built in Rust) and DuckDB (built in C++) faster than GeoPandas? | `uv run extra/sql_tools.py all` | `sql_tools.py` |
| Is there a faster way to write the DuckDB join? | `uv run extra/duckdb_join.py`, after the one above | `duckdb_join.py` |
| Is hand-written Rust faster than the geo and proj-core packages? | `cargo run --release --locked --manifest-path rust/Cargo.toml --bin handmade` | `../rust/src/bin/handmade.rs` |
| How much memory do bigger jobs need? | `uv run python extra/memory_big.py`, and add `--large` with 16 GB or more | `memory_big.py`, `memory_jobs.py`, `../rust/src/bin/memory.rs` |
| How much memory does each of the 25 operations need? | `uv run python extra/memory_ops.py` | `memory_ops.py` |
| How much memory does each step add? (Linux only) | See below | `memory_steps.patch` |

## Notes

- **Whole program or one step:** `memory_big.py` and `memory_ops.py` report the peak of the whole program,
  including its packages and inputs. For most of the 25 operations that hides the step itself.
- **One step at a time:** the patch makes the main benchmark report each step's own peak, in megabytes, in
  place of its time. It needs Linux with the GNU C library. Undo it afterwards.

  ```
  git apply extra/memory_steps.patch
  uv run python run.py ops25 --threads 1 --name memory-steps
  git apply -R extra/memory_steps.patch
  ```

  Read the lines that start with `MEM`: test, side, run number, memory before, peak added, memory kept. The
  first run of each is the fairest, because later runs can reuse memory. The summary it writes will call the
  numbers seconds. Ignore that.
- **DuckDB** downloads its spatial extension the first time, into `data/sql_tools/`.
- `duckdb_join.py` joins two scripts that were run separately on the Mac. It has not been run in this form.

## Saved results

`results/extra-cloud` is from cloud machines with an Intel Xeon at 2.30 GHz, four virtual cores and 16 GB
of memory. `results/extra-macbook-pro` is from a MacBook Pro with an Intel Core i9-9880H, 16 GB of memory and
macOS 14.6.1. Both are from 26 December 2026.

| File | Where | What to know |
|---|---|---|
| `sql_tools.txt` | Both | Median seconds, then fastest and slowest, cores used and the answer. DuckDB could not be installed on the cloud machine. Its slow joins ran only once or twice each. |
| `duckdb_join.txt` | Mac | One run each. `ST_DWithin` with a distance of 0 was about three times faster than `ST_Intersects`. |
| `handmade.tsv` | Both | Median, fastest and slowest seconds. The hand-made dissolve gives the right area, but its shape failed the geo package's validity check. |
| `memory_big.tsv` | Both | Peak megabytes of the whole program. On a Mac, "footprint" also counts memory that macOS has compressed. |
| `memory_big_large.tsv` | Cloud | The same with 268 million cells and 20 million points, on a 2.10 GHz Xeon, 27 December 2026. |
| `memory_4gb_limit.txt` | Cloud | The large jobs with a hard limit of 4 GB, set with Linux control groups. Exit -9 means that the system stopped the program. That run used different random points, so the number of matches differs. |
| `memory_ops.tsv` | Both | Peak megabytes of the whole program. "idle" loads the packages and inputs, then does nothing. |
| `memory_steps.txt` | Cloud | Megabytes that each step added, from the patch. |

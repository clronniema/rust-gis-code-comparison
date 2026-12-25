# Original figures

Run by Claude on 24 December 2026, on a cloud machine with four virtual cores (Intel Xeon, 2.10 GHz),
about 16 GB of memory (recorded then as 15) and Linux, with Python 3.13 and Rust 1.100.1.

These timings came from an earlier version of the scripts, before they were tidied into this repository.
The operations, libraries and data are the same. The processor was not recorded for `languages.tsv`, so
that test may have run on different hardware. Where only the median was kept, the other columns are empty.

- `ops25.tsv`: the 25 operations. The Python time for operation 18 is the corrected one, 0.945 seconds.
  The first figure, 0.742, left out building the spatial index.
- `speed_test.tsv`: rounded to two decimals. For the join, the Python time was corrected from 0.67 to 0.95
  seconds for the same reason.
- `languages.tsv`: C, C++ and Rust, rounded to the nearest millisecond.

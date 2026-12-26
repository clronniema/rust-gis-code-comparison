# Results: cloud-repeat

Intel(R) Xeon(R) Processor @ 2.10GHz, 4 logical cores, 16 GB memory, Linux. Python 3.13.18, rustc 1.100.1 (20ddd0171 2026-11-25).

Times are medians in milliseconds. After a `+` is a variation on the Python method.

## 25 operations

| Operation | Rust, 1 thread | Rust, 4 threads | Python, 1 thread | One thread | Same result | original figures |
|---|--:|--:|--:|---|---|---|
| 01_read_vector | 142 | 141 | 245 | Rust faster (1.73x) | yes | Rust faster |
| 02_write_vector | 50 | 48 | 102 | Rust faster (2.05x) | file size | Rust faster |
| 03_read_raster | 333 | 132 | 223 | Rust slower (0.67x) | yes | Rust slower |
| 04_write_raster | 1,299 | 1,304 | 797 | Rust slower (0.61x) | file size | Rust slower |
| 05_reproject_points | 159 | 57 | 176 | about equal (1.11x) | yes | Rust faster |
| 06_geodesic_area | 826 | 306 | 1,398 | Rust faster (1.69x) | yes | Rust faster |
| 07_geodesic_distance | 1,082 | 317 | 1,199 | about equal (1.11x) | yes | about equal |
| 08_centroid | 5.9 | 1.2 | 22 | Rust faster (3.73x) | yes | Rust faster |
| 09_convex_hull | 44 | 19 | 176 | Rust faster (3.98x) | yes | Rust faster |
| 10_simplify | 167 | 73 | 228 | Rust faster (1.36x) | differs by 1.3% | Rust faster |
| 11_check_validity | 2,777 | 1,137 | 198 | Rust slower (0.07x) | yes | Rust slower |
| 12_buffer | 10,642 | 3,798 | 5,458 | Rust slower (0.51x) | yes | Rust slower |
| 13_dissolve | 293 | 244 | 668 | Rust faster (2.28x) | yes | Rust faster |
| 14_intersect | 4,472 | 2,001 | 1,648 | Rust slower (0.37x) | yes | Rust slower |
| 15_clip_lines | 352 | 262 | 220 | Rust slower (0.63x) | yes | Rust slower |
| 16_erase | 1,043 | 372 | 1,375 | Rust faster (1.32x) | yes | about equal |
| 17_select_by_window | 247 | 233 | 342 | Rust faster (1.38x) | yes | Rust faster |
| 18_points_in_polygons | 1,014 | 310 | 1,054 | about equal (1.04x) | yes | about equal |
| 19_nearest_neighbour | 254 | 92 | 686 | Rust faster (2.71x) | yes | Rust faster |
| 20_voronoi | 15 | 15 | 23 | Rust faster (1.49x) | yes | Rust faster |
| 21_ndvi | 23 | 8.5 | 102 | Rust faster (4.53x) | yes | Rust faster |
| 22_slope | 247 | 108 | 202 | Rust slower (0.82x) | yes | about equal |
| 23_zonal_mean | 77 | 76 | 257 | Rust faster (3.35x) | yes | Rust faster |
| 24_warp | 1,833 | 602 | 868 | Rust slower (0.47x) | yes | Rust slower |
| 25_rasterise | 287 | 271 | 879 | Rust faster (3.07x) | yes | Rust faster |

On one thread: Rust faster on 14, about equal on 3, Rust slower on 8. The multiplier is Python time divided by Rust time.

**Different from the original figures:**

- 05_reproject_points: original figures Rust faster, here about equal
- 16_erase: original figures about equal, here Rust faster
- 22_slope: original figures about equal, here Rust slower

Other Python methods:

| Test | Version | Threads | Median, ms | Check value |
|---|---|--:|--:|--:|
| 13_dissolve+default_method | python | 1 | 5,757 | 21,427.6121 |
| 23_zonal_mean+exactextract | python | 1 | 1,013 | 781.6467 |
| 24_warp+exact_projection | python | 1 | 2,570 | 761.7372 |

## First speed test

| Test | Version | Threads | Median, ms | Check value |
|---|---|--:|--:|--:|
| buffer | python | 1 | 5,350 | 24,755.4747 |
| buffer | python | 4 | 1,569 | 24,755.4747 |
| buffer | rust | 1 | 10,810 | 24,755.5707 |
| buffer | rust | 4 | 3,853 | 24,755.5707 |
| dissolve | python | 1 | 5,747 | 21,427.6121 |
| dissolve | rust | 1 | 307 | 21,427.6122 |
| dissolve+coverage_method | python | 1 | 689 | 21,427.6121 |
| join | python | 1 | 1,022 | 300,529.0000 |
| join | python | 4 | 778 | 300,529.0000 |
| join | rust | 1 | 1,020 | 300,529.0000 |
| join | rust | 4 | 309 | 300,529.0000 |
| join+points_on_left | python | 1 | 12,395 | 300,529.0000 |
| reproject | python | 1 | 174 | 499,855.6898 |
| reproject | rust | 1 | 157 | 499,855.6898 |
| reproject_proj4rs | rust | 1 | 212 | 499,855.6898 |

## Why the times differ

| Test | Version | Threads | Median, ms | Check value |
|---|---|--:|--:|--:|
| buffer | python | 1 | 5,528 | 24,755.4747 |
| buffer | rust | 1 | 10,925 | 24,755.5707 |
| buffer_simplified | python | 1 | 4,465 | 24,755.1123 |
| buffer_simplified | rust | 1 | 6,863 | 24,755.1952 |
| dissolve_in_pairs | python | 1 | 5,704 | 21,427.6121 |
| dissolve_in_pairs | rust | 1 | 4,925 | 21,427.6119 |
| dissolve_no_overlaps | python | 1 | 662 | 21,427.6121 |
| dissolve_one_pass | rust | 1 | 289 | 21,427.6122 |
| join_box_search | python | 1 | 273 | 1,022,588.0000 |
| join_box_search | rust | 1 | 304 | 1,022,588.0000 |
| join_box_search+points_indexed | python | 1 | 22 | 1,022,588.0000 |
| join_build_index | python | 1 | 422 | 300,529.0000 |
| join_build_index | rust | 1 | 5.6 | 4,596.0000 |
| join_exact_test | python | 1 | 651 | 300,529.0000 |
| join_exact_test | rust | 1 | 456 | 300,529.0000 |
| join_exact_test+unprepared | python | 1 | 6,760 | 300,529.0000 |
| join_make_points | python | 1 | 208 | 300,529.0000 |
| join_prepare_areas | rust | 1 | 73 | 4,596.0000 |
| join_search | python | 1 | 666 | 300,529.0000 |
| join_search | python | 4 | 205 | 300,529.0000 |
| reproject_20000_calls | python | 1 | 27 | 498,811.1018 |
| reproject_one_call | python | 1 | 174 | 499,855.6898 |

## Slope: plain loop, Numba and Rust called from Python

| Test | Version | Threads | Median, ms | Check value |
|---|---|--:|--:|--:|
| slope_full | numba | 1 | 203 | 20.7474 |
| slope_full | rust-from-python | 1 | 243 | 20.7474 |
| slope_full | rust-from-python | 4 | 95 | 20.7474 |
| slope_small | python-loop | 1 | 132 | 25.7379 |
| slope_small | rust-from-python | 1 | 5.1 | 25.7379 |
| slope_small | rust-from-python | 4 | 2.0 | 25.7379 |

## C, C++, Rust and NumPy

| Test | Version | Threads | Median, ms | Check value |
|---|---|--:|--:|--:|
| haversine | c++-clang | 1 | 392 | 50,027,497,337,794.1250 |
| haversine | c++-gcc | 1 | 387 | 50,027,497,337,794.1250 |
| haversine | c-clang | 1 | 384 | 50,027,497,337,794.1250 |
| haversine | c-gcc | 1 | 385 | 50,027,497,337,794.1250 |
| haversine | numpy | 1 | 430 | 50,027,497,337,796.4375 |
| haversine | rust | 1 | 384 | 50,027,497,337,794.1250 |
| point_in_polygon | c++-clang | 1 | 508 | 95,238.0000 |
| point_in_polygon | c++-gcc | 1 | 733 | 95,238.0000 |
| point_in_polygon | c-clang | 1 | 536 | 95,238.0000 |
| point_in_polygon | c-gcc | 1 | 710 | 95,238.0000 |
| point_in_polygon | numpy | 1 | 844 | 95,238.0000 |
| point_in_polygon | rust | 1 | 492 | 95,238.0000 |
| slope | c++-clang | 1 | 14 | 6,834,630.1796 |
| slope | c++-gcc | 1 | 16 | 6,834,630.1796 |
| slope | c-clang | 1 | 14 | 6,834,630.1796 |
| slope | c-gcc | 1 | 14 | 6,834,630.1796 |
| slope | numpy | 1 | 199 | 6,834,630.1796 |
| slope | rust | 1 | 15 | 6,834,630.1796 |
| sort | c++-clang | 1 | 543 | 0.0561 |
| sort | c++-gcc | 1 | 492 | 0.0561 |
| sort | c-clang | 1 | 937 | 0.0561 |
| sort | c-gcc | 1 | 963 | 0.0561 |
| sort | numpy | 1 | 71 | 0.0561 |
| sort | rust | 1 | 185 | 0.0561 |

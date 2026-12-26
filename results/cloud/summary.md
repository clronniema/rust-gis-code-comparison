# Results: cloud

Intel(R) Xeon(R) Processor @ 2.10GHz, 4 logical cores, 16 GB memory, Ubuntu 24.04.5 LTS. Python 3.13.18, rustc 1.100.1 (20ddd0171 2026-11-25).

Times are medians in milliseconds. After a `+` is a variation on the Python method.

## 25 operations

| Operation | Rust, 1 thread | Rust, 4 threads | Python, 1 thread | One thread | Same result | original figures |
|---|--:|--:|--:|---|---|---|
| 01_read_vector | 143 | 144 | 258 | Rust faster (1.80x) | yes | Rust faster |
| 02_write_vector | 53 | 66 | 104 | Rust faster (1.94x) | file size | Rust faster |
| 03_read_raster | 349 | 159 | 227 | Rust slower (0.65x) | yes | Rust slower |
| 04_write_raster | 1,320 | 1,333 | 811 | Rust slower (0.61x) | file size | Rust slower |
| 05_reproject_points | 157 | 64 | 178 | about equal (1.13x) | yes | Rust faster |
| 06_geodesic_area | 833 | 262 | 1,416 | Rust faster (1.70x) | yes | Rust faster |
| 07_geodesic_distance | 1,089 | 343 | 1,203 | about equal (1.10x) | yes | about equal |
| 08_centroid | 5.9 | 2.2 | 29 | Rust faster (4.90x) | yes | Rust faster |
| 09_convex_hull | 45 | 19 | 191 | Rust faster (4.26x) | yes | Rust faster |
| 10_simplify | 168 | 75 | 249 | Rust faster (1.48x) | differs by 1.3% | Rust faster |
| 11_check_validity | 2,782 | 1,229 | 212 | Rust slower (0.08x) | yes | Rust slower |
| 12_buffer | 10,768 | 3,847 | 5,729 | Rust slower (0.53x) | yes | Rust slower |
| 13_dissolve | 295 | 260 | 699 | Rust faster (2.37x) | yes | Rust faster |
| 14_intersect | 4,522 | 2,058 | 1,713 | Rust slower (0.38x) | yes | Rust slower |
| 15_clip_lines | 356 | 306 | 229 | Rust slower (0.64x) | yes | Rust slower |
| 16_erase | 1,037 | 325 | 1,340 | Rust faster (1.29x) | yes | about equal |
| 17_select_by_window | 264 | 248 | 353 | Rust faster (1.34x) | yes | Rust faster |
| 18_points_in_polygons | 1,106 | 332 | 1,110 | about equal (1.00x) | yes | about equal |
| 19_nearest_neighbour | 254 | 89 | 750 | Rust faster (2.95x) | yes | Rust faster |
| 20_voronoi | 15 | 14 | 23 | Rust faster (1.57x) | yes | Rust faster |
| 21_ndvi | 23 | 11 | 106 | Rust faster (4.61x) | yes | Rust faster |
| 22_slope | 261 | 110 | 215 | Rust slower (0.83x) | yes | about equal |
| 23_zonal_mean | 77 | 76 | 258 | Rust faster (3.38x) | yes | Rust faster |
| 24_warp | 1,795 | 609 | 828 | Rust slower (0.46x) | yes | Rust slower |
| 25_rasterise | 254 | 256 | 983 | Rust faster (3.87x) | yes | Rust faster |

On one thread: Rust faster on 14, about equal on 3, Rust slower on 8. The multiplier is Python time divided by Rust time.

**Different from the original figures:**

- 05_reproject_points: original figures Rust faster, here about equal
- 16_erase: original figures about equal, here Rust faster
- 22_slope: original figures about equal, here Rust slower

Other Python methods:

| Test | Version | Threads | Median, ms | Check value |
|---|---|--:|--:|--:|
| 13_dissolve+default_method | python | 1 | 5,921 | 21,427.6121 |
| 23_zonal_mean+exactextract | python | 1 | 1,029 | 781.6467 |
| 24_warp+exact_projection | python | 1 | 2,594 | 761.7372 |

## First speed test

| Test | Version | Threads | Median, ms | Check value |
|---|---|--:|--:|--:|
| buffer | python | 1 | 6,408 | 24,755.4747 |
| buffer | python | 4 | 2,006 | 24,755.4747 |
| buffer | rust | 1 | 10,720 | 24,755.5707 |
| buffer | rust | 4 | 3,516 | 24,755.5707 |
| dissolve | python | 1 | 5,756 | 21,427.6121 |
| dissolve | rust | 1 | 289 | 21,427.6122 |
| dissolve+coverage_method | python | 1 | 731 | 21,427.6121 |
| join | python | 1 | 1,038 | 300,529.0000 |
| join | python | 4 | 815 | 300,529.0000 |
| join | rust | 1 | 994 | 300,529.0000 |
| join | rust | 4 | 336 | 300,529.0000 |
| join+points_on_left | python | 1 | 12,653 | 300,529.0000 |
| reproject | python | 1 | 181 | 499,855.6898 |
| reproject | rust | 1 | 168 | 499,855.6898 |
| reproject_proj4rs | rust | 1 | 203 | 499,855.6898 |

## Why the times differ

| Test | Version | Threads | Median, ms | Check value |
|---|---|--:|--:|--:|
| buffer | python | 1 | 5,585 | 24,755.4747 |
| buffer | rust | 1 | 10,964 | 24,755.5707 |
| buffer_simplified | python | 1 | 4,623 | 24,755.1123 |
| buffer_simplified | rust | 1 | 6,946 | 24,755.1952 |
| dissolve_in_pairs | python | 1 | 5,937 | 21,427.6121 |
| dissolve_in_pairs | rust | 1 | 5,019 | 21,427.6119 |
| dissolve_no_overlaps | python | 1 | 784 | 21,427.6121 |
| dissolve_one_pass | rust | 1 | 301 | 21,427.6122 |
| join_box_search | python | 1 | 271 | 1,022,588.0000 |
| join_box_search | rust | 1 | 326 | 1,022,588.0000 |
| join_box_search+points_indexed | python | 1 | 24 | 1,022,588.0000 |
| join_build_index | python | 1 | 434 | 300,529.0000 |
| join_build_index | rust | 1 | 5.8 | 4,596.0000 |
| join_exact_test | python | 1 | 671 | 300,529.0000 |
| join_exact_test | rust | 1 | 511 | 300,529.0000 |
| join_exact_test+unprepared | python | 1 | 7,061 | 300,529.0000 |
| join_make_points | python | 1 | 204 | 300,529.0000 |
| join_prepare_areas | rust | 1 | 78 | 4,596.0000 |
| join_search | python | 1 | 664 | 300,529.0000 |
| join_search | python | 4 | 204 | 300,529.0000 |
| reproject_20000_calls | python | 1 | 28 | 498,811.1018 |
| reproject_one_call | python | 1 | 175 | 499,855.6898 |

## Slope: plain loop, Numba and Rust called from Python

| Test | Version | Threads | Median, ms | Check value |
|---|---|--:|--:|--:|
| slope_full | numba | 1 | 206 | 20.7474 |
| slope_full | rust-from-python | 1 | 246 | 20.7474 |
| slope_full | rust-from-python | 4 | 90 | 20.7474 |
| slope_small | python-loop | 1 | 138 | 25.7379 |
| slope_small | rust-from-python | 1 | 5.3 | 25.7379 |
| slope_small | rust-from-python | 4 | 2.7 | 25.7379 |

## C, C++, Rust and NumPy

| Test | Version | Threads | Median, ms | Check value |
|---|---|--:|--:|--:|
| haversine | c++-clang | 1 | 383 | 50,027,497,337,794.1250 |
| haversine | c++-gcc | 1 | 386 | 50,027,497,337,794.1250 |
| haversine | c-clang | 1 | 389 | 50,027,497,337,794.1250 |
| haversine | c-gcc | 1 | 390 | 50,027,497,337,794.1250 |
| haversine | numpy | 1 | 424 | 50,027,497,337,796.4375 |
| haversine | rust | 1 | 385 | 50,027,497,337,794.1250 |
| point_in_polygon | c++-clang | 1 | 503 | 95,238.0000 |
| point_in_polygon | c++-gcc | 1 | 731 | 95,238.0000 |
| point_in_polygon | c-clang | 1 | 543 | 95,238.0000 |
| point_in_polygon | c-gcc | 1 | 734 | 95,238.0000 |
| point_in_polygon | numpy | 1 | 834 | 95,238.0000 |
| point_in_polygon | rust | 1 | 504 | 95,238.0000 |
| slope | c++-clang | 1 | 14 | 6,834,630.1796 |
| slope | c++-gcc | 1 | 14 | 6,834,630.1796 |
| slope | c-clang | 1 | 16 | 6,834,630.1796 |
| slope | c-gcc | 1 | 17 | 6,834,630.1796 |
| slope | numpy | 1 | 186 | 6,834,630.1796 |
| slope | rust | 1 | 16 | 6,834,630.1796 |
| sort | c++-clang | 1 | 529 | 0.0561 |
| sort | c++-gcc | 1 | 497 | 0.0561 |
| sort | c-clang | 1 | 945 | 0.0561 |
| sort | c-gcc | 1 | 941 | 0.0561 |
| sort | numpy | 1 | 70 | 0.0561 |
| sort | rust | 1 | 189 | 0.0561 |

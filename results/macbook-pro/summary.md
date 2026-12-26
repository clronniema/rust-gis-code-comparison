# Results: macbook-pro

Intel(R) Core(TM) i9-9880H CPU @ 2.30GHz, 16 logical cores, 16 GB memory, macOS 14.6.1. Python 3.13.7, rustc 1.100.1 (20ddd0171 2026-11-25).

Times are medians in milliseconds. After a `+` is a variation on the Python method.

## 25 operations

| Operation | Rust, 1 thread | Rust, 4 threads | Python, 1 thread | One thread | Same result | cloud run |
|---|--:|--:|--:|---|---|---|
| 01_read_vector | 166 | 150 | 316 | Rust faster (1.91x) | yes | Rust faster |
| 02_write_vector | 87 | 101 | 154 | Rust faster (1.77x) | file size | Rust faster |
| 03_read_raster | 352 | 142 | 238 | Rust slower (0.68x) | yes | Rust slower |
| 04_write_raster | 1,132 | 1,136 | 1,927 | Rust faster (1.70x) | file size | Rust slower |
| 05_reproject_points | 149 | 41 | 146 | about equal (0.98x) | yes | about equal |
| 06_geodesic_area | 536 | 150 | 1,143 | Rust faster (2.13x) | yes | Rust faster |
| 07_geodesic_distance | 648 | 172 | 675 | about equal (1.04x) | yes | about equal |
| 08_centroid | 3.7 | 1.2 | 13 | Rust faster (3.49x) | yes | Rust faster |
| 09_convex_hull | 39 | 11 | 157 | Rust faster (4.00x) | yes | Rust faster |
| 10_simplify | 166 | 43 | 205 | Rust faster (1.23x) | differs by 1.3% | Rust faster |
| 11_check_validity | 3,156 | 1,298 | 152 | Rust slower (0.05x) | yes | Rust slower |
| 12_buffer | 8,354 | 2,470 | 5,929 | Rust slower (0.71x) | yes | Rust slower |
| 13_dissolve | 265 | 221 | 629 | Rust faster (2.37x) | yes | Rust faster |
| 14_intersect | 3,438 | 1,520 | 1,386 | Rust slower (0.40x) | yes | Rust slower |
| 15_clip_lines | 315 | 246 | 171 | Rust slower (0.54x) | yes | Rust slower |
| 16_erase | 888 | 247 | 1,358 | Rust faster (1.53x) | yes | Rust faster |
| 17_select_by_window | 399 | 388 | 227 | Rust slower (0.57x) | yes | Rust faster |
| 18_points_in_polygons | 838 | 242 | 875 | about equal (1.04x) | yes | about equal |
| 19_nearest_neighbour | 209 | 56 | 936 | Rust faster (4.47x) | yes | Rust faster |
| 20_voronoi | 16 | 15 | 21 | Rust faster (1.33x) | yes | Rust faster |
| 21_ndvi | 10 | 6.5 | 70 | Rust faster (6.76x) | yes | Rust faster |
| 22_slope | 166 | 49 | 127 | Rust slower (0.76x) | yes | Rust slower |
| 23_zonal_mean | 46 | 47 | 185 | Rust faster (3.99x) | yes | Rust faster |
| 24_warp | 1,312 | 344 | 894 | Rust slower (0.68x) | yes | Rust slower |
| 25_rasterise | 164 | 164 | 1,026 | Rust faster (6.27x) | yes | Rust faster |

On one thread: Rust faster on 14, about equal on 3, Rust slower on 8. The multiplier is Python time divided by Rust time.

**Different from the cloud run:**

- 04_write_raster: cloud run Rust slower, here Rust faster
- 17_select_by_window: cloud run Rust faster, here Rust slower

Other Python methods:

| Test | Version | Threads | Median, ms | Check value |
|---|---|--:|--:|--:|
| 13_dissolve+default_method | python | 1 | 5,039 | 21,427.6121 |
| 23_zonal_mean+exactextract | python | 1 | 1,348 | 781.6467 |
| 24_warp+exact_projection | python | 1 | 898 | 761.7321 |

## First speed test

| Test | Version | Threads | Median, ms | Check value |
|---|---|--:|--:|--:|
| buffer | python | 1 | 5,866 | 24,755.4747 |
| buffer | python | 4 | 1,764 | 24,755.4747 |
| buffer | rust | 1 | 8,378 | 24,755.5707 |
| buffer | rust | 4 | 2,444 | 24,755.5707 |
| dissolve | python | 1 | 5,047 | 21,427.6121 |
| dissolve | rust | 1 | 265 | 21,427.6122 |
| dissolve+coverage_method | python | 1 | 622 | 21,427.6121 |
| join | python | 1 | 875 | 300,529.0000 |
| join | python | 4 | 877 | 300,529.0000 |
| join | rust | 1 | 837 | 300,529.0000 |
| join | rust | 4 | 237 | 300,529.0000 |
| join+points_on_left | python | 1 | 6,114 | 300,529.0000 |
| reproject | python | 1 | 145 | 499,855.6898 |
| reproject | rust | 1 | 149 | 499,855.6898 |
| reproject_proj4rs | rust | 1 | 152 | 499,855.6898 |

## Why the times differ

| Test | Version | Threads | Median, ms | Check value |
|---|---|--:|--:|--:|
| buffer | python | 1 | 5,877 | 24,755.4747 |
| buffer | rust | 1 | 8,314 | 24,755.5707 |
| buffer_simplified | python | 1 | 4,873 | 24,755.1123 |
| buffer_simplified | rust | 1 | 5,267 | 24,755.1952 |
| dissolve_in_pairs | python | 1 | 5,015 | 21,427.6121 |
| dissolve_in_pairs | rust | 1 | 4,047 | 21,427.6119 |
| dissolve_no_overlaps | python | 1 | 628 | 21,427.6121 |
| dissolve_one_pass | rust | 1 | 271 | 21,427.6122 |
| join_box_search | python | 1 | 302 | 1,022,588.0000 |
| join_box_search | rust | 1 | 282 | 1,022,588.0000 |
| join_box_search+points_indexed | python | 1 | 33 | 1,022,588.0000 |
| join_build_index | python | 1 | 477 | 300,529.0000 |
| join_build_index | rust | 1 | 3.8 | 4,596.0000 |
| join_exact_test | python | 1 | 506 | 300,529.0000 |
| join_exact_test | rust | 1 | 368 | 300,529.0000 |
| join_exact_test+unprepared | python | 1 | 4,635 | 300,529.0000 |
| join_make_points | python | 1 | 252 | 300,529.0000 |
| join_prepare_areas | rust | 1 | 98 | 4,596.0000 |
| join_search | python | 1 | 588 | 300,529.0000 |
| join_search | python | 4 | 164 | 300,529.0000 |
| reproject_20000_calls | python | 1 | 33 | 498,811.1018 |
| reproject_one_call | python | 1 | 145 | 499,855.6898 |

## Slope: plain loop, Numba and Rust called from Python

| Test | Version | Threads | Median, ms | Check value |
|---|---|--:|--:|--:|
| slope_full | numba | 1 | 124 | 20.7474 |
| slope_full | rust-from-python | 1 | 169 | 20.7474 |
| slope_full | rust-from-python | 4 | 49 | 20.7474 |
| slope_small | python-loop | 1 | 162 | 25.7379 |
| slope_small | rust-from-python | 1 | 3.8 | 25.7379 |
| slope_small | rust-from-python | 4 | 1.0 | 25.7379 |

## C, C++, Rust and NumPy

| Test | Version | Threads | Median, ms | Check value |
|---|---|--:|--:|--:|
| haversine | c++-clang | 1 | 460 | 50,027,497,337,794.1250 |
| haversine | c-clang | 1 | 457 | 50,027,497,337,794.1250 |
| haversine | numpy | 1 | 376 | 50,027,497,337,796.4375 |
| haversine | rust | 1 | 256 | 50,027,497,337,794.1250 |
| point_in_polygon | c++-clang | 1 | 842 | 95,238.0000 |
| point_in_polygon | c-clang | 1 | 854 | 95,238.0000 |
| point_in_polygon | numpy | 1 | 625 | 95,238.0000 |
| point_in_polygon | rust | 1 | 498 | 95,238.0000 |
| slope | c++-clang | 1 | 12 | 6,834,630.1796 |
| slope | c-clang | 1 | 13 | 6,834,630.1796 |
| slope | numpy | 1 | 177 | 6,834,630.1796 |
| slope | rust | 1 | 13 | 6,834,630.1796 |
| sort | c++-clang | 1 | 344 | 0.0561 |
| sort | c-clang | 1 | 673 | 0.0561 |
| sort | numpy | 1 | 77 | 0.0561 |
| sort | rust | 1 | 152 | 0.0561 |

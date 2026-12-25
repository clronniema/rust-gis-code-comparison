//! The first speed test: dissolve, join, buffer and reproject.
use geo::*;
use gis_bench::{ops::*, *};

fn main() {
    let areas = load_areas("areas.bin");
    let points: Vec<Point> =
        load_xy("points.bin").iter().map(|p| Point::new(p[0], p[1])).collect();
    let lonlat: Vec<(f64, f64)> = load_xy("points_utm10.bin").iter().map(|p| (p[0], p[1])).collect();
    let total_area = |r: &Vec<MultiPolygon>| r.iter().map(|x| x.unsigned_area()).sum();
    let mean_x = |r: &Vec<(f64, f64)>| r.iter().map(|c| c.0).sum::<f64>() / r.len() as f64;
    let (one, many) = (pool(1), pool(many_threads()));

    time("dissolve", "rust", &one, || dissolve(&areas), |r| r.unsigned_area());
    for pool in [&one, &many] {
        time("join", "rust", pool, || points_in_polygons(&points, &areas), |r| r.len() as f64);
        time("buffer", "rust", pool, || buffer(&areas, 0.1), total_area);
    }
    time("reproject", "rust", &one, || reproject_points(&lonlat).unwrap(), mean_x);
    time("reproject_proj4rs", "rust", &one, || reproject_proj4rs(&lonlat), mean_x);
}

/// The same reprojection with the older proj4rs crate, for comparison.
fn reproject_proj4rs(lonlat: &[(f64, f64)]) -> Vec<(f64, f64)> {
    use proj4rs::{transform::transform, Proj};
    let from = Proj::from_proj_string("+proj=longlat +datum=WGS84 +no_defs").unwrap();
    let to = Proj::from_proj_string("+proj=utm +zone=10 +datum=WGS84 +units=m +no_defs").unwrap();
    let mut xyz: Vec<(f64, f64, f64)> =
        lonlat.iter().map(|c| (c.0.to_radians(), c.1.to_radians(), 0.0)).collect();
    transform(&from, &to, xyz.as_mut_slice()).unwrap();
    xyz.iter().map(|c| (c.0, c.1)).collect()
}

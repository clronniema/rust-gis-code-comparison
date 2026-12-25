//! Times the 25 operations in src/ops.rs on one thread and on several.
//! Usage: ops25 [numbers or ranges], for example `ops25 1-9 12`. With no arguments, runs all 25.
use geo::*;
use gis_bench::{ops::*, *};
use ndarray::Array2;

fn wanted() -> Vec<u32> {
    let list: Vec<u32> = std::env::args()
        .skip(1)
        .flat_map(|arg| {
            let (from, to) = arg.split_once('-').unwrap_or((&arg, &arg));
            from.parse::<u32>().unwrap()..=to.parse::<u32>().unwrap()
        })
        .collect();
    if list.is_empty() { (1..=25).collect() } else { list }
}

/// Mean of the cells that hold a number.
fn mean(grid: &Array2<f32>) -> f64 {
    let (sum, n) = grid
        .iter()
        .filter(|v| v.is_finite())
        .fold((0.0, 0u32), |(sum, n), &v| (sum + v as f64, n + 1));
    sum / n as f64
}

fn total_area(shapes: &Vec<MultiPolygon>) -> f64 {
    shapes.iter().map(|s| s.unsigned_area()).sum()
}

fn main() {
    let wanted = wanted();
    let pools = [pool(1), pool(many_threads())];
    // op!(number, name, what is timed, how the result is checked)
    macro_rules! op {
        ($n:expr, $name:expr, $run:expr, $check:expr) => {
            if wanted.contains(&$n) {
                for pool in &pools {
                    time(&format!("{:02}_{}", $n, $name), "rust", pool, $run, $check);
                }
            }
        };
    }

    // Inputs. None of this is timed.
    let areas = load_areas("areas.bin");
    let area_shapes: Vec<Geometry> = areas.iter().cloned().map(Geometry::MultiPolygon).collect();
    let xy = load_xy("points.bin");
    let points: Vec<Point> = xy.iter().map(|p| Point::new(p[0], p[1])).collect();
    let reversed: Vec<Point> = points.iter().rev().copied().collect();
    let lonlat: Vec<(f64, f64)> = load_xy("points_utm10.bin").iter().map(|p| (p[0], p[1])).collect();
    let towns = load_xy("towns.bin");
    let dem_path = data("dem.tif");
    let dem: Array2<f32> = read_raster(&dem_path).unwrap().into_dimensionality().unwrap();
    let file_size = |path: &str| std::fs::metadata(path).unwrap().len() as f64;

    // Files
    let shapefile = data("ne_10m_admin_1_states_provinces.shp");
    op!(1, "read_vector", || read_vector(&shapefile).unwrap(), |r| r.len() as f64);
    let out = std::env::temp_dir().join("gis_bench_rust.fgb").to_str().unwrap().to_owned();
    op!(2, "write_vector", || write_vector(&out, &areas).unwrap(), |_| file_size(&out));
    op!(3, "read_raster", || read_raster(&dem_path).unwrap(), |r| {
        r.iter().map(|&v| v as f64).sum::<f64>() / r.len() as f64
    });
    let out = std::env::temp_dir().join("gis_bench_rust.tif").to_str().unwrap().to_owned();
    op!(4, "write_raster", || write_raster(&out, &dem).unwrap(), |_| file_size(&out));

    // Measuring and reshaping
    op!(5, "reproject_points", || reproject_points(&lonlat).unwrap(), |r| {
        r.iter().map(|c| c.0).sum::<f64>() / r.len() as f64
    });
    op!(6, "geodesic_area", || geodesic_areas(&areas), |r| r.iter().sum::<f64>() / 1e6);
    op!(7, "geodesic_distance", || geodesic_distances(&points, &reversed), |r| {
        r.iter().sum::<f64>() / 1e6
    });
    op!(8, "centroid", || centroids(&areas), |r| r.iter().map(|p| p.unwrap().x()).sum());
    op!(9, "convex_hull", || convex_hulls(&areas), |r| r.iter().map(|h| h.unsigned_area()).sum());
    op!(10, "simplify", || simplify(&areas, 0.01), |r| {
        r.iter().map(|s| s.coords_count()).sum::<usize>() as f64
    });
    op!(11, "check_validity", || count_valid(&areas), |&n| n as f64);
    op!(12, "buffer", || buffer(&areas, 0.1), total_area);

    // Overlay
    op!(13, "dissolve", || dissolve(&areas), |r| r.unsigned_area());
    let cells: Vec<Rect> = (0..72)
        .flat_map(|i| (0..36).map(move |j| (-180.0 + 5.0 * i as f64, -90.0 + 5.0 * j as f64)))
        .map(|(x, y)| Rect::new((x, y), (x + 5.0, y + 5.0)))
        .collect();
    op!(14, "intersect", || intersect(&areas, &cells), |r| {
        r.iter().map(|x| x.2.unsigned_area()).sum()
    });
    if wanted.contains(&15) {
        let usa = load_areas("usa.bin").remove(0);
        let path = data("ne_10m_roads.shp");
        let roads = MultiLineString(
            shapefile::read_shapes_as::<_, shapefile::Polyline>(path)
                .unwrap()
                .into_iter()
                .flat_map(|line| MultiLineString::<f64>::from(line).0)
                .collect(),
        );
        op!(15, "clip_lines", || clip_lines(&roads, &usa), |r| Euclidean.length(r));
    }
    let step = std::f64::consts::PI / 32.0;
    let circle = |p: &[f64; 2]| {
        let corner = |k: usize| {
            let angle = (k % 64) as f64 * step;
            (p[0] + 0.25 * angle.cos(), p[1] + 0.25 * angle.sin())
        };
        Polygon::new((0..=64).map(corner).collect(), vec![])
    };
    let circles: Vec<Polygon> = towns.iter().map(circle).collect();
    op!(16, "erase", || erase(&areas, &circles), total_area);

    // Finding and joining
    let windows: Vec<_> = load_xy("windows.bin")
        .iter()
        .map(|p| rstar::AABB::from_corners(*p, [p[0] + 1.0, p[1] + 1.0]))
        .collect();
    op!(17, "select_by_window", || select_by_window(&xy, &windows), |&n| n as f64);
    op!(18, "points_in_polygons", || points_in_polygons(&points, &areas), |r| r.len() as f64);
    op!(19, "nearest_neighbour", || nearest_place(&xy, &towns), |r| {
        r.iter().map(|x| x.1).sum::<f64>() / 1e6
    });
    let town_points = MultiPoint(towns.iter().map(|p| Point::new(p[0], p[1])).collect());
    op!(20, "voronoi", || voronoi(&town_points).unwrap(), |r| r.len() as f64);

    // Rasters
    if wanted.contains(&21) {
        let (red, nir) = (load_band("red.bin"), load_band("nir.bin"));
        op!(21, "ndvi", || ndvi(&red, &nir), mean);
    }
    let dy = 111_320.0 / 3600.0; // metres per cell, using the latitude of the middle of the tile
    let dx = dy * 49.5f64.to_radians().cos();
    op!(22, "slope", || slope(&dem, dx as f32, dy as f32), mean);
    let zones = load_shapes("zones.bin");
    let dem_pixels =
        geo_rasterize::Transform::new(3600., 0., 0., -3600., -DEM_WEST * 3600., DEM_NORTH * 3600.);
    op!(23, "zonal_mean", || zonal_mean(&dem, &zones, dem_pixels).unwrap(), |r| {
        r.iter().sum::<f64>() / r.len() as f64
    });
    op!(24, "warp", || warp_to_utm(&dem, (500_000., 5_540_000.), 30., (3740, 2440)).unwrap(), mean);
    let world_pixels = geo_rasterize::Transform::new(20., 0., 0., -20., 3600., 1800.);
    op!(25, "rasterise", || rasterize(&area_shapes, (3600, 7200), world_pixels).unwrap(), |r| {
        r.iter().filter(|&&label| label > 0).count() as f64
    });
}

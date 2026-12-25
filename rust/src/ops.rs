//! 25 common GIS operations in Rust. Each function is what the benchmark times.
#![allow(clippy::type_complexity)]
use geo::algorithm::{bool_ops::unary_union, buffer::*};
use geo::indexed::IntervalTreeMultiPolygon;
use geo::*;
use ndarray::{Array2, ArrayD, Zip};
use rayon::prelude::*;
use rstar::{primitives::{GeomWithData, Rectangle}, RTree, AABB};

pub type Res<T> = Result<T, Box<dyn std::error::Error>>;


// Operation 1
pub fn read_vector(path: &str) -> Res<Vec<(MultiPolygon, shapefile::dbase::Record)>> {
    let rows = shapefile::read_as::<_, shapefile::Polygon, shapefile::dbase::Record>(path)?;
    rows.into_iter()
        .map(|(shape, attributes)| Ok((MultiPolygon::try_from(shape)?, attributes)))
        .collect()
}

// Operation 2
pub fn write_vector(path: &str, areas: &[MultiPolygon]) -> Res<()> {
    use flatgeobuf::{FgbWriter, GeometryType};
    let mut fgb = FgbWriter::create("areas", GeometryType::MultiPolygon)?;
    for area in areas {
        fgb.add_feature_geom(Geometry::MultiPolygon(area.clone()), |_| {})?;
    }
    let file = std::io::BufWriter::new(std::fs::File::create(path)?);
    Ok(fgb.write(file)?) // also builds the spatial index
}

// Operation 3
pub fn read_raster(path: &str) -> Res<ArrayD<f32>> {
    let file = geotiff_reader::GeoTiffFile::open(path)?;
    Ok(file.read_raster::<f32>()?)
}

// Operation 4
pub fn write_raster(path: &str, dem: &Array2<f32>) -> Res<()> {
    use geotiff_writer::{Compression, GeoTiffBuilder};
    let (rows, cols) = dem.dim();
    GeoTiffBuilder::new(cols as u32, rows as u32)
        .epsg(4326)
        .origin(-123.0, 50.0)
        .pixel_scale(1.0 / 3600.0, 1.0 / 3600.0)
        .tile_size(256, 256)
        .compression(Compression::Deflate)
        .write_2d(path, dem.view())?;
    Ok(())
}

// Operation 5
pub fn reproject_points(lonlat: &[(f64, f64)]) -> Res<Vec<(f64, f64)>> {
    let to_utm = proj_core::Transform::new("EPSG:4326", "EPSG:32610")?;
    let parts: Result<Vec<_>, _> = lonlat
        .par_chunks(10_000)
        .map(|chunk| to_utm.convert_batch(chunk))
        .collect();
    Ok(parts?.concat())
}

// Operation 6
pub fn geodesic_areas(areas: &[MultiPolygon]) -> Vec<f64> {
    // "signed" then abs: the unsigned version misreads clockwise rings as the rest of the Earth
    areas.par_iter().map(|a| a.geodesic_area_signed().abs()).collect() // square metres
}

// Operation 7
pub fn geodesic_distances(from: &[Point], to: &[Point]) -> Vec<f64> {
    from.par_iter()
        .zip(to)
        .map(|(a, b)| Geodesic.distance(*a, *b)) // metres
        .collect()
}

// Operation 8
pub fn centroids(areas: &[MultiPolygon]) -> Vec<Option<Point>> {
    areas.par_iter().map(|a| a.centroid()).collect()
}

// Operation 9
pub fn convex_hulls(areas: &[MultiPolygon]) -> Vec<Polygon> {
    areas.par_iter().map(|a| a.convex_hull()).collect()
}

// Operation 10
pub fn simplify(areas: &[MultiPolygon], tolerance: f64) -> Vec<MultiPolygon> {
    areas.par_iter().map(|a| a.simplify(tolerance)).collect()
}

// Operation 11
pub fn count_valid(areas: &[MultiPolygon]) -> usize {
    areas.par_iter().filter(|a| a.is_valid()).count()
}

// Operation 12
pub fn buffer(areas: &[MultiPolygon], distance: f64) -> Vec<MultiPolygon> {
    let step = std::f64::consts::FRAC_PI_2 / 16.0; // 16 segments per quarter circle
    let style = || BufferStyle::new(distance).line_join(LineJoin::Round(step));
    areas.par_iter().map(|a| a.buffer_with_style(style())).collect()
}

// Operation 13
pub fn dissolve(areas: &[MultiPolygon]) -> MultiPolygon {
    unary_union(areas)
}

// Operation 14
pub fn intersect(areas: &[MultiPolygon], cells: &[Rect]) -> Vec<(usize, usize, MultiPolygon)> {
    let tree = index(cells.iter().copied());
    areas
        .par_iter()
        .enumerate()
        .flat_map_iter(|(i, area)| {
            tree.locate_in_envelope_intersecting(envelope(area.bounding_rect().unwrap()))
                .filter(|cell| area.intersects(&cells[cell.data])) // skip boxes that only look close
                .map(move |cell| (i, cell.data, area.intersection(&cells[cell.data].to_polygon())))
        })
        .filter(|(_, _, shape)| !shape.0.is_empty())
        .collect()
}

pub type Box2 = GeomWithData<Rectangle<[f64; 2]>, usize>;
pub fn envelope(r: Rect) -> AABB<[f64; 2]> {
    AABB::from_corners([r.min().x, r.min().y], [r.max().x, r.max().y])
}
pub fn index(boxes: impl Iterator<Item = Rect>) -> RTree<Box2> {
    RTree::bulk_load(boxes.enumerate()
        .map(|(i, r)| GeomWithData::new(Rectangle::from_aabb(envelope(r)), i))
        .collect())
}

// Operation 15
pub fn clip_lines(lines: &MultiLineString, boundary: &MultiPolygon) -> MultiLineString {
    boundary.clip(lines, false) // false keeps the parts inside the boundary
}

// Operation 16
pub fn erase(areas: &[MultiPolygon], circles: &[Polygon]) -> Vec<MultiPolygon> {
    let tree = index(circles.iter().map(|c| c.bounding_rect().unwrap()));
    areas
        .par_iter()
        .map(|area| {
            let nearby: Vec<&Polygon> = tree
                .locate_in_envelope_intersecting(envelope(area.bounding_rect().unwrap()))
                .map(|hit| &circles[hit.data])
                .collect();
            if nearby.is_empty() { area.clone() } else { area.difference(&unary_union(nearby)) }
        })
        .collect()
}

// Operation 17
pub fn select_by_window(points: &[[f64; 2]], windows: &[AABB<[f64; 2]>]) -> usize {
    let tree = RTree::bulk_load(points.to_vec());
    windows.par_iter().map(|w| tree.locate_in_envelope(*w).count()).sum()
}

// Operation 18
pub fn points_in_polygons(points: &[Point], areas: &[MultiPolygon]) -> Vec<(usize, usize)> {
    let shapes: Vec<_> = areas.par_iter().map(IntervalTreeMultiPolygon::new).collect();
    let tree = index(areas.iter().map(|a| a.bounding_rect().unwrap()));
    points
        .par_iter()
        .enumerate()
        .flat_map_iter(|(i, p)| {
            let shapes = &shapes;
            tree.locate_in_envelope_intersecting(AABB::from_point([p.x(), p.y()]))
                .filter(move |hit| shapes[hit.data].intersects(p))
                .map(move |hit| (i, hit.data))
        })
        .collect()
}

// Operation 19
pub fn nearest_place(points: &[[f64; 2]], places: &[[f64; 2]]) -> Vec<(u64, f64)> {
    use kiddo::{ImmutableKdTree, SquaredEuclidean};
    let tree = ImmutableKdTree::new_from_slice(places).unwrap();
    points
        .par_iter()
        .map(|p| {
            let hit = tree.query(p).nearest_one::<SquaredEuclidean<f64>>().execute();
            (hit.item as u64, hit.distance.sqrt())
        })
        .collect()
}

// Operation 20
pub fn voronoi(places: &MultiPoint) -> Res<Vec<Polygon>> {
    Ok(places.voronoi_cells()?)
}

// Operation 21
pub fn ndvi(red: &Array2<u16>, nir: &Array2<u16>) -> Array2<f32> {
    Zip::from(red).and(nir).par_map_collect(|&r, &n| {
        let (r, n) = (r as f32, n as f32);
        (n - r) / (n + r)
    })
}

// Operation 22
pub fn slope(dem: &Array2<f32>, dx: f32, dy: f32) -> Array2<f32> {
    let mut out = Array2::from_elem(dem.dim(), f32::NAN);
    Zip::from(out.slice_mut(ndarray::s![1..-1, 1..-1]))
        .and(dem.windows((3, 3)))
        .par_for_each(|o, z| {
            let east = z[[0, 2]] + 2.0 * z[[1, 2]] + z[[2, 2]];
            let west = z[[0, 0]] + 2.0 * z[[1, 0]] + z[[2, 0]];
            let south = z[[2, 0]] + 2.0 * z[[2, 1]] + z[[2, 2]];
            let north = z[[0, 0]] + 2.0 * z[[0, 1]] + z[[0, 2]];
            let (gx, gy) = ((east - west) / (8.0 * dx), (south - north) / (8.0 * dy));
            *o = gx.hypot(gy).atan().to_degrees();
        });
    out
}

// Operation 23
pub fn zonal_mean(dem: &Array2<f32>, zones: &[Geometry], to_pixel: geo_rasterize::Transform) -> Res<Vec<f64>> {
    let labels = rasterize(zones, dem.dim(), to_pixel)?;
    let mut sums = vec![(0.0f64, 0u32); zones.len() + 1];
    Zip::from(&labels).and(dem).for_each(|&zone, &z| {
        sums[zone as usize].0 += z as f64;
        sums[zone as usize].1 += 1;
    });
    Ok(sums[1..].iter().map(|(sum, n)| sum / *n as f64).collect())
}

// Operation 24
pub fn warp_to_utm(dem: &Array2<f32>, origin: (f64, f64), size: f64, shape: (usize, usize)) -> Res<Array2<f32>> {
    // dem starts at 123 W, 50 N with 1/3600 degree pixels; output pixels are `size` metres.
    let to_lonlat = proj_core::Transform::new("EPSG:32610", "EPSG:4326")?;
    let (rows, cols) = dem.dim();
    let mut out = Array2::from_elem(shape, f32::NAN);
    out.outer_iter_mut().into_par_iter().enumerate().for_each(|(r, mut line)| {
        for (c, o) in line.iter_mut().enumerate() {
            let xy = (origin.0 + (c as f64 + 0.5) * size, origin.1 - (r as f64 + 0.5) * size);
            let Ok((lon, lat)) = to_lonlat.convert(xy) else { continue };
            let (x, y) = ((lon - DEM_WEST) * 3600.0 - 0.5, (DEM_NORTH - lat) * 3600.0 - 0.5);
            if x < 0.0 || y < 0.0 || x >= (cols - 1) as f64 || y >= (rows - 1) as f64 { continue }
            let (i, j) = (y as usize, x as usize);
            let (fy, fx) = ((y - i as f64) as f32, (x - j as f64) as f32);
            let top = dem[[i, j]] * (1.0 - fx) + dem[[i, j + 1]] * fx;
            let low = dem[[i + 1, j]] * (1.0 - fx) + dem[[i + 1, j + 1]] * fx;
            *o = top * (1.0 - fy) + low * fy; // bilinear
        }
    });
    Ok(out)
}
pub const DEM_WEST: f64 = -123.0 - 0.5 / 3600.0;
pub const DEM_NORTH: f64 = 50.0 + 0.5 / 3600.0;

// Operation 25
pub fn rasterize(shapes: &[Geometry], (rows, cols): (usize, usize), to_pixel: geo_rasterize::Transform) -> Res<Array2<u32>> {
    let mut grid = geo_rasterize::LabelBuilder::background(0u32)
        .width(cols)
        .height(rows)
        .geo_to_pix(to_pixel)
        .build()?;
    for (i, shape) in shapes.iter().enumerate() {
        grid.rasterize(shape, i as u32 + 1)?;
    }
    let pixels = grid.finish().into_raw_vec(); // the crate returns an older ndarray type
    Ok(Array2::from_shape_vec((rows, cols), pixels)?)
}


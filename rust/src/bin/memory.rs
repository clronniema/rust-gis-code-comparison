//! Memory test: one job per process, so the operating system can report its peak memory.
//! Usage: memory idle | areas | ndvi K | join POINTS_FILE | join-blocks POINTS_FILE
use geo::Point;
use gis_bench::{ops::*, *};
use ndarray::{concatenate, Array2, Axis};
use std::io::Read;

/// The 4,096 by 4,096 band repeated k times in both directions.
fn band(name: &str, k: usize) -> Array2<u16> {
    let one = load_band(name);
    if k == 1 { return one }
    let row = concatenate(Axis(1), &vec![one.view(); k]).unwrap();
    concatenate(Axis(0), &vec![row.view(); k]).unwrap()
}

/// Read the points in blocks of a million, straight into a list.
fn points(path: &str, mut each: impl FnMut(Vec<Point>)) {
    let mut file = std::fs::File::open(path).unwrap();
    let mut bytes = vec![0u8; 16_000_000];
    loop {
        let mut n = 0;
        while n < bytes.len() {
            let got = file.read(&mut bytes[n..]).unwrap();
            if got == 0 { break }
            n += got;
        }
        if n == 0 { break }
        let number = |b: &[u8]| f64::from_le_bytes(b.try_into().unwrap());
        each(bytes[..n].chunks_exact(16).map(|c| Point::new(number(&c[..8]), number(&c[8..]))).collect());
    }
}

fn main() {
    let args: Vec<String> = std::env::args().skip(1).collect();
    let result = pool(1).install(|| match args[0].as_str() {
        "idle" => 0,
        "areas" => load_areas("areas.bin").len(),
        "points" => { let mut all = vec![]; points(&args[1], |p| all.extend(p)); all.len() }
        "ndvi" => {
            let k = args[1].parse().unwrap();
            let (red, nir) = (band("red.bin", k), band("nir.bin", k));
            let out = ndvi(&red, &nir);
            (out.iter().filter(|v| v.is_finite()).map(|&v| v as f64).sum::<f64>() * 1000.0 / out.len() as f64).round() as usize
        }
        // The same formula, written one whole grid at a time, the way the NumPy version is.
        "ndvi-grids" => {
            let k = args[1].parse().unwrap();
            let (red, nir) = (band("red.bin", k), band("nir.bin", k));
            let (r, n) = (red.mapv(|v| v as f32), nir.mapv(|v| v as f32));
            let out = (&n - &r) / (&n + &r);
            (out.iter().filter(|v| v.is_finite()).map(|&v| v as f64).sum::<f64>() * 1000.0 / out.len() as f64).round() as usize
        }
        "read" => read_raster(&data("dem.tif")).unwrap().len(),
        "read-no-cache" => {
            let options = geotiff_reader::GeoTiffOpenOptions { block_cache_bytes: 0, block_cache_slots: 0, ..Default::default() };
            geotiff_reader::GeoTiffFile::open_with_options(data("dem.tif"), options).unwrap().read_raster::<f32>().unwrap().len()
        }
        "join" => {
            let areas = load_areas("areas.bin");
            let mut all = Vec::with_capacity(std::fs::metadata(&args[1]).unwrap().len() as usize / 16);
            points(&args[1], |block| all.extend(block));
            points_in_polygons(&all, &areas).len()
        }
        "join-blocks" => {
            let areas = load_areas("areas.bin");
            let mut found = 0;
            points(&args[1], |block| found += points_in_polygons(&block, &areas).len());
            found
        }
        other => panic!("unknown job {other}"),
    });
    println!("{result}");
}

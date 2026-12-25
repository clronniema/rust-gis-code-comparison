//! Shared by the four benchmark programs: finding the data, loading it, and timing.
pub mod ops;

use geo::{Geometry, MultiPolygon};
use geo_traits::to_geo::ToGeoGeometry;
use ndarray::Array2;
use rayon::ThreadPool;
use std::{hint::black_box, path::PathBuf, time::Instant};

/// Full path of a file in the data folder (`GIS_BENCH_DATA`, or `data/` at the top of the repo).
pub fn data(name: &str) -> String {
    let folder = std::env::var_os("GIS_BENCH_DATA")
        .map(PathBuf::from)
        .unwrap_or_else(|| PathBuf::from(concat!(env!("CARGO_MANIFEST_DIR"), "/../data")));
    folder.join(name).to_str().unwrap().to_owned()
}

fn read(name: &str) -> Vec<u8> {
    let path = data(name);
    std::fs::read(&path)
        .unwrap_or_else(|e| panic!("{path}: {e}. Run `uv run python run.py data` first."))
}

/// Geometries saved by python/get_data.py: a count, then a length and WKB bytes for each one.
pub fn load_shapes(name: &str) -> Vec<Geometry> {
    let bytes = read(name);
    let (mut at, mut shapes) = (4, vec![]);
    while at < bytes.len() {
        let len = u32::from_le_bytes(bytes[at..at + 4].try_into().unwrap()) as usize;
        at += 4;
        shapes.push(wkb::reader::read_wkb(&bytes[at..at + len]).unwrap().to_geometry());
        at += len;
    }
    shapes
}

pub fn to_multi(shape: Geometry) -> MultiPolygon {
    match shape {
        Geometry::Polygon(p) => MultiPolygon(vec![p]),
        Geometry::MultiPolygon(m) => m,
        other => panic!("expected an area, found {other:?}"),
    }
}

pub fn load_areas(name: &str) -> Vec<MultiPolygon> {
    load_shapes(name).into_iter().map(to_multi).collect()
}

/// Pairs of 64-bit floats: x, y, x, y, ...
pub fn load_xy(name: &str) -> Vec<[f64; 2]> {
    let number = |b: &[u8]| f64::from_le_bytes(b.try_into().unwrap());
    read(name).chunks_exact(16).map(|c| [number(&c[..8]), number(&c[8..])]).collect()
}

/// One 4,096 by 4,096 satellite band of 16-bit integers.
pub fn load_band(name: &str) -> Array2<u16> {
    let pixels = read(name).chunks_exact(2).map(|c| u16::from_le_bytes([c[0], c[1]])).collect();
    Array2::from_shape_vec((4096, 4096), pixels).unwrap()
}

/// How many threads the multi-threaded runs use (`GIS_BENCH_THREADS`, 4 by default).
pub fn many_threads() -> usize {
    std::env::var("GIS_BENCH_THREADS").ok().and_then(|n| n.parse().ok()).unwrap_or(4)
}

pub fn pool(threads: usize) -> ThreadPool {
    rayon::ThreadPoolBuilder::new().num_threads(threads).build().unwrap()
}

/// Print one result row, tab separated. The columns match python/common.py.
pub fn report(test: &str, side: &str, threads: usize, mut seconds: Vec<f64>, check: f64) {
    seconds.sort_by(f64::total_cmp);
    let n = seconds.len();
    println!(
        "{test}\t{side}\t{threads}\t{:.6}\t{:.6}\t{:.6}\t{n}\t{check:.6}",
        seconds[n / 2], seconds[0], seconds[n - 1]
    );
}

/// Time `f` five times inside a pool, or three times if three runs already took over six seconds.
/// `check` turns the last result into one number, which is compared with the Python result.
pub fn time<T: Send>(
    test: &str,
    side: &str,
    pool: &ThreadPool,
    f: impl Fn() -> T + Sync,
    check: impl Fn(&T) -> f64,
) {
    let mut seconds = vec![];
    let mut last = None;
    while seconds.len() < 5 && !(seconds.len() == 3 && seconds.iter().sum::<f64>() > 6.0) {
        drop(last.take()); // free the previous result before the clock starts
        let start = Instant::now();
        let result = pool.install(|| black_box(f()));
        seconds.push(start.elapsed().as_secs_f64());
        last = Some(result);
    }
    report(test, side, pool.current_num_threads(), seconds, check(last.as_ref().unwrap()));
}

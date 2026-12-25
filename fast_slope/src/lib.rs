use ndarray::{s, Array2, Zip};
use numpy::{IntoPyArray, PyArray2, PyReadonlyArray2};
use pyo3::prelude::*;

#[pyfunction]
fn slope<'py>(py: Python<'py>, dem: PyReadonlyArray2<'py, f32>, dx: f32, dy: f32) -> Bound<'py, PyArray2<f32>> {
    let dem = dem.as_array();
    let mut out = Array2::from_elem(dem.dim(), f32::NAN);
    Zip::from(out.slice_mut(s![1..-1, 1..-1]))
        .and(dem.windows((3, 3)))
        .par_for_each(|o, z| {
            let east = z[[0, 2]] + 2.0 * z[[1, 2]] + z[[2, 2]];
            let west = z[[0, 0]] + 2.0 * z[[1, 0]] + z[[2, 0]];
            let south = z[[2, 0]] + 2.0 * z[[2, 1]] + z[[2, 2]];
            let north = z[[0, 0]] + 2.0 * z[[0, 1]] + z[[0, 2]];
            let (gx, gy) = ((east - west) / (8.0 * dx), (south - north) / (8.0 * dy));
            *o = gx.hypot(gy).atan().to_degrees();
        });
    out.into_pyarray(py)
}

#[pymodule]
fn fast_slope(m: &Bound<'_, PyModule>) -> PyResult<()> {
    m.add_function(wrap_pyfunction!(slope, m)?)
}

//! Four short calculations, written the same way in C, C++ and Rust (see c/). One thread.
use std::time::Instant;
const W: usize = 4800;
const H: usize = 2700;
const NP: usize = 200000;
const NV: usize = 2000;
const ND: usize = 5_000_000;
struct R(u64);
impl R {
    fn r(&mut self) -> f64 {
        let s = &mut self.0;
        *s ^= *s << 13;
        *s ^= *s >> 7;
        *s ^= *s << 17;
        (*s >> 11) as f64 / 9007199254740992.0
    }
}
fn slope(z: &[f32], o: &mut [f32]) {
    for y in 1..H - 1 {
        let a = &z[(y - 1) * W..y * W];
        let b = &z[y * W..(y + 1) * W];
        let c = &z[(y + 1) * W..(y + 2) * W];
        let o = &mut o[y * W..(y + 1) * W];
        for x in 1..W - 1 {
            let gx = ((a[x + 1] + 2.0 * b[x + 1] + c[x + 1])
                - (a[x - 1] + 2.0 * b[x - 1] + c[x - 1]))
                / 240.0;
            let gy =
                ((c[x - 1] + 2.0 * c[x] + c[x + 1]) - (a[x - 1] + 2.0 * a[x] + a[x + 1])) / 240.0;
            o[x] = (gx * gx + gy * gy).sqrt();
        }
    }
}
fn inside(px: &[f64], py: &[f64], x: f64, y: f64) -> bool {
    let n = px.len();
    let py = &py[..n];
    let mut c = false;
    let mut j = n - 1;
    for i in 0..n {
        if (py[i] > y) != (py[j] > y) && x < (px[j] - px[i]) * (y - py[i]) / (py[j] - py[i]) + px[i]
        {
            c = !c
        }
        j = i;
    }
    c
}
fn hav(a: f64, b: f64, c: f64, d: f64) -> f64 {
    let r = std::f64::consts::PI / 180.0;
    let p = ((c - a) * r / 2.0).sin();
    let q = ((d - b) * r / 2.0).sin();
    2.0 * 6371008.8
        * (p * p + (a * r).cos() * (c * r).cos() * q * q)
            .sqrt()
            .asin()
}
fn run(name: &str, mut f: impl FnMut() -> (f64, f64)) {
    let (mut seconds, mut check) = (vec![], 0.0);
    for _ in 0..7 {
        let (time, result) = f();
        seconds.push(time);
        check = result;
    }
    gis_bench::report(name, "rust", 1, seconds, check);
}
fn main() {
    let mut g = R(88172645463325252);
    let z: Vec<f32> = (0..W * H).map(|_| (g.r() * 100.0) as f32).collect();
    let mut o = vec![0f32; W * H];
    let (mut vx, mut vy) = (vec![], vec![]);
    for i in 0..NV {
        let a = 2.0 * std::f64::consts::PI * i as f64 / NV as f64;
        let r = 50.0 + 40.0 * g.r();
        vx.push(r * a.cos());
        vy.push(r * a.sin());
    }
    let (mut x, mut y, mut u, mut v) = (vec![], vec![], vec![], vec![]);
    for _ in 0..ND {
        x.push(g.r() * 180.0 - 90.0);
        y.push(g.r() * 360.0 - 180.0);
        u.push(g.r() * 180.0 - 90.0);
        v.push(g.r() * 360.0 - 180.0);
    }
    run("slope", || {
        let t = Instant::now();
        slope(&z, &mut o);
        (t.elapsed().as_secs_f64(), o.iter().map(|&q| q as f64).sum())
    });
    run("point_in_polygon", || {
        let t = Instant::now();
        let c = (0..NP)
            .filter(|&i| inside(&vx, &vy, x[i], y[i] / 2.0))
            .count();
        (t.elapsed().as_secs_f64(), c as f64)
    });
    run("haversine", || {
        let t = Instant::now();
        let mut s = 0.0;
        for i in 0..ND {
            s += hav(x[i], y[i], u[i], v[i]);
        }
        (t.elapsed().as_secs_f64(), s)
    });
    run("sort", || {
        let mut w = x.clone();
        let t = Instant::now();
        w.sort_unstable_by(f64::total_cmp);
        (t.elapsed().as_secs_f64(), w[ND / 2])
    });
}

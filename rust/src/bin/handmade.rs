//! Hand-written versions of two operations, using no GIS package for the calculation.
use geo::*;
use gis_bench::{ops::*, *};
use std::collections::HashMap;

/// Longitude and latitude (WGS 84) to UTM, with Krueger's series to the sixth order.
fn utm(lonlat: &[(f64, f64)], zone: i32) -> Vec<(f64, f64)> {
    let (a, f) = (6378137.0_f64, 1.0 / 298.257223563);
    let n: f64 = f / (2.0 - f);
    let (n2, n3, n4, n5, n6) = (n.powi(2), n.powi(3), n.powi(4), n.powi(5), n.powi(6));
    let radius = 0.9996 * a / (1.0 + n) * (1.0 + n2 / 4.0 + n4 / 64.0 + n6 / 256.0);
    let c = [
        n / 2.0 - 2.0 / 3.0 * n2 + 5.0 / 16.0 * n3 + 41.0 / 180.0 * n4 - 127.0 / 288.0 * n5 + 7891.0 / 37800.0 * n6,
        13.0 / 48.0 * n2 - 3.0 / 5.0 * n3 + 557.0 / 1440.0 * n4 + 281.0 / 630.0 * n5 - 1983433.0 / 1935360.0 * n6,
        61.0 / 240.0 * n3 - 103.0 / 140.0 * n4 + 15061.0 / 26880.0 * n5 + 167603.0 / 181440.0 * n6,
        49561.0 / 161280.0 * n4 - 179.0 / 168.0 * n5 + 6601661.0 / 7257600.0 * n6,
        34729.0 / 80640.0 * n5 - 3418889.0 / 1995840.0 * n6,
        212378941.0 / 319334400.0 * n6,
    ];
    let e = (f * (2.0 - f)).sqrt();
    let middle = (zone * 6 - 183) as f64;
    lonlat
        .iter()
        .map(|&(lon, lat)| {
            let (s, dl) = (lat.to_radians().sin(), (lon - middle).to_radians());
            let t = (s.atanh() - e * (e * s).atanh()).sinh();
            let (sin_l, cos_l) = dl.sin_cos();
            let xi = t.atan2(cos_l);
            let eta = (sin_l / t.hypot(cos_l)).asinh();
            // sin(2j xi), cos(2j xi), sinh(2j eta), cosh(2j eta) from the j = 1 values
            let (s1, c1) = (2.0 * xi).sin_cos();
            let ex = (2.0 * eta).exp();
            let (sh1, ch1) = ((ex - 1.0 / ex) / 2.0, (ex + 1.0 / ex) / 2.0);
            let (mut sj, mut cj, mut shj, mut chj) = (s1, c1, sh1, ch1);
            let (mut x, mut y) = (eta, xi);
            for k in c {
                y += k * sj * chj;
                x += k * cj * shj;
                (sj, cj) = (sj * c1 + cj * s1, cj * c1 - sj * s1);
                (shj, chj) = (shj * ch1 + chj * sh1, chj * ch1 + shj * sh1);
            }
            (500_000.0 + radius * x, radius * y)
        })
        .collect()
}

#[derive(Default, Clone, Copy)]
struct Mix(u64);
impl std::hash::Hasher for Mix {
    fn finish(&self) -> u64 { self.0 ^ (self.0 >> 32) }
    fn write(&mut self, _: &[u8]) { unreachable!() }
    fn write_u64(&mut self, v: u64) { self.0 = (self.0.rotate_left(5) ^ v).wrapping_mul(0x517cc1b727220a95); }
}
type Fast = std::hash::BuildHasherDefault<Mix>;
type P = (u64, u64);
fn key(c: Coord) -> P { ((c.x + 0.0).to_bits(), (c.y + 0.0).to_bits()) }
fn coord(p: P) -> Coord { Coord { x: f64::from_bits(p.0), y: f64::from_bits(p.1) } }
fn twice_area(r: &[Coord]) -> f64 {
    let o = r[0];
    r.windows(2).map(|w| (w[0].x - o.x) * (w[1].y - o.y) - (w[1].x - o.x) * (w[0].y - o.y)).sum()
}

/// Dissolve areas that share borders exactly: an edge used in both directions is inside, so drop it.
fn dissolve_by_edges(areas: &[MultiPolygon]) -> MultiPolygon {
    let total: usize = areas.iter().map(|a| a.coords_count()).sum();
    let mut edges: HashMap<(P, P), i32, Fast> = HashMap::with_capacity_and_hasher(total, Fast::default());
    let mut add = |ring: &LineString, outer: bool| {
        if ring.0.len() < 4 { return; }
        let forward = (twice_area(&ring.0) > 0.0) == outer;
        for w in ring.0.windows(2) {
            let (a, b) = if forward { (key(w[0]), key(w[1])) } else { (key(w[1]), key(w[0])) };
            if a == b { continue; }
            if a < b { *edges.entry((a, b)).or_default() += 1 } else { *edges.entry((b, a)).or_default() -= 1 }
        }
    };
    for p in areas.iter().flat_map(|a| &a.0) {
        add(p.exterior(), true);
        p.interiors().iter().for_each(|r| add(r, false));
    }
    let mut next: HashMap<P, Vec<P>, Fast> = HashMap::default();
    for ((a, b), n) in edges {
        for _ in 0..n.abs() { if n > 0 { next.entry(a).or_default().push(b) } else { next.entry(b).or_default().push(a) } }
    }
    let starts: Vec<P> = next.keys().copied().collect();
    let (mut outers, mut holes) = (vec![], vec![]);
    for s in starts {
        while let Some(mut at) = next.get_mut(&s).and_then(|v| v.pop()) {
            let mut ring = vec![coord(s), coord(at)];
            while at != s {
                let Some(b) = next.get_mut(&at).and_then(|v| v.pop()) else { break };
                at = b;
                ring.push(coord(at));
            }
            let ring_area = twice_area(&ring);
            if ring_area > 0.0 { outers.push((ring_area, LineString(ring))) } else { holes.push(LineString(ring)) }
        }
    }
    // put each hole in the smallest outline that contains it
    outers.sort_by(|a, b| a.0.total_cmp(&b.0));
    let mut out: Vec<Polygon> = outers.into_iter().map(|(_, r)| Polygon::new(r, vec![])).collect();
    let boxes: Vec<Rect> = out.iter().map(|p| p.bounding_rect().unwrap()).collect();
    let mut lost = 0;
    for h in holes {
        let hb = h.bounding_rect().unwrap();
        let mid = Point::from((h.0[0] + h.0[1]) / 2.0);
        match (0..out.len()).find(|&i| boxes[i].contains(&hb) && {
            let shell = Polygon::new(out[i].exterior().clone(), vec![]);
            shell.intersects(&mid)
        }) {
            Some(i) => out[i].interiors_push(h),
            None => lost += 1,
        }
    }
    if lost > 0 && std::env::var_os("SAY").is_some() { eprintln!("holes without an outline: {lost}"); }
    MultiPolygon(out)
}

fn main() {
    let areas = load_areas("areas.bin");
    let lonlat: Vec<(f64, f64)> = load_xy("points_utm10.bin").iter().map(|p| (p[0], p[1])).collect();
    let one = pool(1);
    let mean_x = |r: &Vec<(f64, f64)>| r.iter().map(|c| c.0).sum::<f64>() / r.len() as f64;
    let (a, b) = (reproject_points(&lonlat).unwrap(), utm(&lonlat, 10));
    let worst = a.iter().zip(&b).map(|(p, q)| (p.0 - q.0).hypot(p.1 - q.1)).fold(0.0, f64::max);
    println!("largest difference {worst:e} m");
    for _ in 0..2 {
        time("reproject", "package", &one, || reproject_points(&lonlat).unwrap(), mean_x);
        time("reproject", "handmade", &one, || utm(&lonlat, 10), mean_x);
        time("dissolve", "package", &one, || dissolve(&areas), |r| r.unsigned_area());
        time("dissolve", "handmade", &one, || dissolve_by_edges(&areas), |r| r.unsigned_area());
    }
    std::env::set_var("SAY", "1");
    let (p, h) = (dissolve(&areas), dissolve_by_edges(&areas));
    println!("polygons {} {}  holes {} {} vertices {} {}", p.0.len(), h.0.len(),
        p.0.iter().map(|p| p.interiors().len()).sum::<usize>(), h.0.iter().map(|p| p.interiors().len()).sum::<usize>(), p.coords_count(), h.coords_count());
    if std::env::var_os("CHECK_VALID").is_some() {
        println!("valid {} {}", p.is_valid(), h.is_valid()); // takes minutes on shapes this large
    }
}

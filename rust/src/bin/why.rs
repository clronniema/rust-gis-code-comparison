//! Splits the dissolve, join and buffer into parts, to show where the time goes. One thread.
use geo::{indexed::IntervalTreeMultiPolygon, *};
use gis_bench::{ops::*, *};
use rstar::AABB;
use std::time::Instant;

fn main() {
    let one = pool(1);
    let areas = load_areas("areas.bin");
    let area = |r: &MultiPolygon| r.unsigned_area();
    let total_area = |r: &Vec<MultiPolygon>| r.iter().map(|x| x.unsigned_area()).sum();

    // Dissolve: all areas in one pass, against merging in pairs as Shapely's default does.
    time("dissolve_one_pass", "rust", &one, || dissolve(&areas), area);
    let sorted = neighbours_together(&areas);
    time("dissolve_in_pairs", "rust", &one, || merge_in_pairs(&sorted), area);

    // Buffer: full outlines, against outlines that Shapely simplified first.
    time("buffer", "rust", &one, || buffer(&areas, 0.1), total_area);
    let simplified = load_areas("areas_simplified.bin");
    time("buffer_simplified", "rust", &one, || buffer(&simplified, 0.1), total_area);

    // Join: the four parts of ops::points_in_polygons, timed separately.
    let points = load_xy("points.bin");
    let mut parts = [const { Vec::<f64>::new() }; 4];
    let mut counts = [0; 4];
    for _ in 0..5 {
        let start = Instant::now();
        let prepared: Vec<_> = areas.iter().map(IntervalTreeMultiPolygon::new).collect();
        let t1 = start.elapsed();
        let tree = index(areas.iter().map(|a| a.bounding_rect().unwrap()));
        let t2 = start.elapsed();
        let pairs: Vec<(usize, usize)> = points
            .iter()
            .enumerate()
            .flat_map(|(p, xy)| {
                tree.locate_in_envelope_intersecting(AABB::from_point(*xy)).map(move |a| (a.data, p))
            })
            .collect();
        let t3 = start.elapsed();
        let hit = |&&(a, p): &&(usize, usize)| {
            prepared[a].intersects(&Point::new(points[p][0], points[p][1]))
        };
        let hits = pairs.iter().filter(hit).count();
        let t4 = start.elapsed();
        for (part, t) in parts.iter_mut().zip([t1, t2 - t1, t3 - t2, t4 - t3]) {
            part.push(t.as_secs_f64());
        }
        counts = [prepared.len(), areas.len(), pairs.len(), hits];
    }
    let names = ["join_prepare_areas", "join_build_index", "join_box_search", "join_exact_test"];
    for ((name, seconds), count) in names.iter().zip(parts).zip(counts) {
        report(name, "rust", 1, seconds, count as f64);
    }
}

/// Order the areas in vertical strips, so that neighbours are merged first.
fn neighbours_together(areas: &[MultiPolygon]) -> Vec<MultiPolygon> {
    let mut placed: Vec<(Point, &MultiPolygon)> =
        areas.iter().map(|a| (a.centroid().unwrap(), a)).collect();
    placed.sort_by(|a, b| a.0.x().total_cmp(&b.0.x()));
    for strip in placed.chunks_mut(68) {
        strip.sort_by(|a, b| a.0.y().total_cmp(&b.0.y()));
    }
    placed.into_iter().map(|(_, a)| a.clone()).collect()
}

fn merge_in_pairs(areas: &[MultiPolygon]) -> MultiPolygon {
    let mut round = areas.to_vec();
    while round.len() > 1 {
        round = round
            .chunks(2)
            .map(|pair| if pair.len() == 2 { pair[0].union(&pair[1]) } else { pair[0].clone() })
            .collect();
    }
    round.remove(0)
}

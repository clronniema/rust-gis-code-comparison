"""Turns the result files in a folder into summary.md, and compares them with the saved cloud run."""
import json
from pathlib import Path

SAVED = Path(__file__).resolve().parent.parent / "results"
EQUAL = 1.2  # times within 20% of each other count as about equal
SAME_RESULT = 0.001  # the two languages' results should agree to within 0.1%
FILE_SIZES = ("02_", "04_")  # these checks are file sizes, which differ between writers


def read(path):
    """{(test, side, threads): (median seconds, check value)}"""
    if not path.exists():
        return {}
    rows = [line.split("\t") for line in path.read_text(encoding="utf-8").splitlines()[1:]
            if line and not line.startswith("#")]
    return {(r[0], r[1], int(r[2])): (float(r[3]), float(r[7]) if r[7] else None) for r in rows}


def verdict(python, rust):
    ratio = python / rust
    if ratio >= EQUAL:
        return "Rust faster"
    return "Rust slower" if ratio <= 1 / EQUAL else "about equal"


def ms(seconds):
    return f"{seconds * 1000:,.1f}" if seconds < 0.01 else f"{seconds * 1000:,.0f}"


def ops25_table(now, published, label):
    many = max((k[2] for k in now), default=1)
    lines = [f"| Operation | Rust, 1 thread | Rust, {many} threads | Python, 1 thread | One thread | Same result | {label} |",
             "|---|--:|--:|--:|---|---|---|"]
    tally, changed = {}, []
    for test in sorted({k[0] for k in now if "+" not in k[0]}):
        rust, python = now.get((test, "rust", 1)), now.get((test, "python", 1))
        if not rust or not python:
            continue
        result = verdict(python[0], rust[0])
        tally[result] = tally.get(result, 0) + 1
        off = abs(rust[1] / python[1] - 1)
        same = "file size" if test.startswith(FILE_SIZES) else "yes" if off <= SAME_RESULT else f"differs by {off:.1%}"
        old = published.get((test, "rust", 1)), published.get((test, "python", 1))
        before = verdict(old[1][0], old[0][0]) if all(old) else ""
        if before and before != result:
            changed.append(f"{test}: {label} {before}, here {result}")
        lines.append(f"| {test} | {ms(rust[0])} | {ms(now[(test, 'rust', many)][0])} | {ms(python[0])} "
                     f"| {result} ({python[0] / rust[0]:.2f}x) | {same} | {before} |")
    count = ", ".join(f"{k} on {tally.get(k, 0)}" for k in ("Rust faster", "about equal", "Rust slower"))
    lines += ["", f"On one thread: {count}. The multiplier is Python time divided by Rust time."]
    if changed:
        lines += ["", f"**Different from the {label}:**", ""] + [f"- {c}" for c in changed]
    return lines


def plain_table(now):
    lines = ["| Test | Version | Threads | Median, ms | Check value |", "|---|---|--:|--:|--:|"]
    for (test, side, threads), (seconds, check) in sorted(now.items()):
        value = "" if check is None else f"{check:,.4f}"
        lines.append(f"| {test} | {side} | {threads} | {ms(seconds)} | {value} |")
    return lines


def write(folder):
    # The cloud run is the reference. It is itself compared with the original figures.
    base, label = ("published", "original figures") if folder.name.startswith("cloud") else ("cloud", "cloud run")
    out = [f"# Results: {folder.name}", ""]
    if (folder / "machine.json").exists():
        m = json.loads((folder / "machine.json").read_text())
        out += [f"{m['processor']}, {m['logical_cores']} logical cores, {m['memory_gb']} GB memory, {m['system']}. "
                f"Python {m['python']}, {m['rust']}.", ""]
    out += ["Times are medians in milliseconds. After a `+` is a variation on the Python method.", ""]
    for name, title in (("ops25", "25 operations"), ("speed_test", "First speed test"), ("why", "Why the times differ"),
                        ("slope", "Slope: plain loop, Numba and Rust called from Python"), ("languages", "C, C++, Rust and NumPy")):
        now = read(folder / f"{name}.tsv")
        if not now:
            continue
        out += [f"## {title}", ""]
        out += ops25_table(now, read(SAVED / base / "ops25.tsv"), label) if name == "ops25" else plain_table(now)
        extra = {k: v for k, v in now.items() if "+" in k[0]}
        if name == "ops25" and extra:
            out += ["", "Other Python methods:", ""] + plain_table(extra)
        out.append("")
    (folder / "summary.md").write_text("\n".join(out), encoding="utf-8")

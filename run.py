"""Runs the benchmarks. Start with `uv run python run.py data`, then `uv run python run.py all`.

  data        download the public data and build the inputs (needs the internet, about 100 MB)
  ops25       25 common GIS operations, Rust and Python
  speed_test  dissolve, join, buffer and reproject, including Python's slower defaults
  why         the same steps split into parts, to show where the time goes
  slope       a plain Python loop against the same loop in Rust, called from Python
  languages   four short calculations in C, C++, Rust and NumPy
  all         the five benchmarks above, one after the other
  summary     rebuild summary.md from saved results
"""
import argparse
import json
import os
import platform
import shutil
import subprocess
import sys
from importlib import metadata
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "python"))
import summary

ROOT = Path(__file__).resolve().parent
BENCHMARKS = ["ops25", "speed_test", "why", "slope", "languages"]
HEADER = "test\tside\tthreads\tmedian_s\tfastest_s\tslowest_s\truns\tcheck\n"
PACKAGES = ["shapely", "geopandas", "pyogrio", "pyproj", "rasterio", "scipy", "numpy", "numba",
            "xarray", "xarray-spatial", "exactextract"]


def output(*command, cwd=ROOT):
    try:
        done = subprocess.run(command, cwd=cwd, capture_output=True, text=True)
        return done.stdout.strip() if done.returncode == 0 else ""
    except OSError:
        return ""


def first_line(text):
    return text.splitlines()[0] if text else ""


def python(script, *args):
    return [sys.executable, ROOT / "python" / script, *args]


def rust(program, *args):
    """Compile if needed, then return the command that runs the program."""
    subprocess.run(["cargo", "build", "--release", "--locked", "--bin", program], cwd=ROOT / "rust", check=True)
    folder = Path(os.environ.get("CARGO_TARGET_DIR", ROOT / "rust" / "target"))
    return [folder / "release" / (program + (".exe" if os.name == "nt" else "")), *args]


def c_compilers():
    """(C compiler, C++ compiler, name). On a Mac, `gcc` is usually Clang under another name."""
    found = {}
    pairs = [("clang", "clang++"), ("gcc", "g++")] + [(f"gcc-{v}", f"g++-{v}") for v in range(20, 11, -1)]
    for c, cpp in pairs:
        if shutil.which(c) and shutil.which(cpp):
            name = "clang" if "clang" in output(c, "--version").lower() else "gcc"
            found.setdefault(name, (c, cpp))
    return found


def machine():
    """What a reader needs to interpret the timings. No computer name, user name or serial number."""
    system = platform.system()
    if system == "Darwin":
        ask = lambda key: output("sysctl", "-n", key)
        cpu, cores, memory = ask("machdep.cpu.brand_string"), ask("hw.physicalcpu"), ask("hw.memsize")
        model, version = ask("hw.model"), "macOS " + platform.mac_ver()[0]
    elif system == "Linux":
        lines = Path("/proc/cpuinfo").read_text().splitlines()
        cpu = next((x.split(":")[1].strip() for x in lines if x.startswith("model name")), platform.machine())
        cores, version = "", platform.freedesktop_os_release().get("PRETTY_NAME", "Linux")
        cpu_id = [x.split(":")[1].strip() for x in lines if x.startswith(("cpu family", "model\t", "stepping"))][:3]
        model = "CPU family {}, model {}, stepping {}".format(*cpu_id) if len(cpu_id) == 3 else ""
        memory = os.sysconf("SC_PAGE_SIZE") * os.sysconf("SC_PHYS_PAGES")
    else:
        cpu, cores, memory, model = platform.processor(), "", 0, ""
        version = f"{system} {platform.release()}"
    info = {
        "system": version, "model": model, "processor": cpu, "architecture": platform.machine(),
        "physical_cores": int(cores) if cores else None, "logical_cores": os.cpu_count(),
        "memory_gb": round(int(memory) / 2**30) if memory else None,
        "python": platform.python_version(),
        "rust": output("rustc", "--version", cwd=ROOT / "rust"),
        "python_packages": {p: metadata.version(p) for p in PACKAGES},
        "c_compilers": {name: first_line(output(c, "--version")) for name, (c, _) in c_compilers().items()},
    }
    import shapely
    info["geos"] = shapely.geos_version_string
    return info


def commands(name, threads, only):
    """Each benchmark is a list of (command, extra environment settings)."""
    if name == "ops25":
        return [(rust("ops25", *only), {}), (python("bench_ops25.py", *only), {})]
    if name == "speed_test":
        return [(rust("speed_test"), {}), (python("bench_speed_test.py"), {})]
    if name == "why":
        return [(rust("why"), {}), (python("bench_why.py"), {})]
    if name == "slope":
        return [(python("bench_slope.py"), {"RAYON_NUM_THREADS": str(n)}) for n in (1, threads)]
    build = ROOT / "build"
    build.mkdir(exist_ok=True)
    out = [(rust("languages"), {})]
    for label, (c, cpp) in c_compilers().items():
        for compiler, language, source in ((c, "c", "languages.c"), (cpp, "c++", "languages.cpp")):
            program = build / f"languages_{language.replace('+', 'p')}_{label}"
            side = f'-DSIDE="{language}-{label}"'
            subprocess.run([compiler, "-O3", side, ROOT / "c" / source, "-lm", "-o", program], check=True)
            out.append(([program], {}))
    return out + [(python("bench_languages.py"), {})]


def run(name, folder, threads, only):
    rows = [HEADER]
    for command, settings in commands(name, threads, only):
        env = {**os.environ, "GIS_BENCH_THREADS": str(threads), **settings}
        with subprocess.Popen(command, env=env, stdout=subprocess.PIPE, text=True) as process:
            for line in process.stdout:
                print(line, end="", flush=True)
                rows.append(line)
        if process.returncode:
            sys.exit(f"{Path(command[-1]).name} stopped with an error, so nothing was saved for {name}.")
    (folder / f"{name}.tsv").write_text("".join(rows), encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("what", choices=["data", *BENCHMARKS, "all", "summary"])
    parser.add_argument("only", nargs="*", help="for ops25: numbers or ranges, such as 1-9 12")
    parser.add_argument("--name", default="local", help="results go to results/NAME (default: local)")
    parser.add_argument("--threads", type=int, default=4, help="for the multi-threaded runs (default: 4)")
    args = parser.parse_args()
    if args.only and args.what != "ops25":
        parser.error("only ops25 takes operation numbers")
    if args.what == "data":
        sys.exit(subprocess.run(python("get_data.py")).returncode)
    folder = ROOT / "results" / args.name
    if args.what != "summary":
        if not (ROOT / "data" / "windows.bin").exists() and "GIS_BENCH_DATA" not in os.environ:
            sys.exit("No data yet. Run `uv run python run.py data` first.")
        folder.mkdir(parents=True, exist_ok=True)
        before = machine()
        for name in BENCHMARKS if args.what == "all" else [args.what]:
            print(f"\n== {name}", flush=True)
            run(name, folder, args.threads, args.only)
        # Cloud containers can move to other hardware, so check that the machine stayed the same.
        same = machine() == before
        info = {**before, "threads": args.threads, "same_machine_at_end": same}
        (folder / "machine.json").write_text(json.dumps(info, indent=2) + "\n", encoding="utf-8")
        if not same:
            print("\nThe machine changed during the run, so these timings should not be compared.")
    summary.write(folder)
    print(f"\nSaved in {folder.relative_to(ROOT)}. Read summary.md there.")


if __name__ == "__main__":
    main()

"""Run a command and return (output, exit code, peak memory in MB, macOS "footprint" in MB or None)."""
import os
import re
import subprocess
import sys
import tempfile


def run(command, env=None):
    command = [str(c) for c in command]
    timer = os.environ.get("PEAK_TIMER", "/usr/bin/time -l" if sys.platform == "darwin" else "")
    if timer:
        # macOS can compress memory, which hides some of it from the usual peak. The footprint includes it.
        with tempfile.TemporaryFile("w+") as err:
            done = subprocess.run([*timer.split(), *command], stdout=subprocess.PIPE, stderr=err, text=True, env=env)
            err.seek(0)
            text = err.read()
        rss = re.search(r"(\d+)\s+maximum resident set size", text)
        foot = re.search(r"(\d+)\s+peak memory footprint", text)
        if rss:
            return done.stdout, done.returncode, int(rss[1]) / 1e6, int(foot[1]) / 1e6 if foot else None
        sys.exit(f"Could not read the peak memory of {command[0]}:\n{text[-500:]}")
    p = subprocess.Popen(command, stdout=subprocess.PIPE, text=True, env=env)
    out = p.stdout.read()
    _, status, use = os.wait4(p.pid, 0)
    p.returncode = os.waitstatus_to_exitcode(status)
    return out, p.returncode, use.ru_maxrss * (1 if sys.platform == "darwin" else 1024) / 1e6, None

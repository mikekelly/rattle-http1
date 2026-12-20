"""Runs every test of E's driver in turn, each in its own process (single-process, modest), and
prints a summary; exits non-zero if any fails.

Run: python3 -I tests/run_all.py (from the repository root), after
`tools/b build //cli:http1cli`. $HTTP1CLI names another driver binary."""

import hashlib
import os
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
TESTS = ["fixtures.py", "framing.py", "limits.py", "engine.py", "scans.py", "connection.py", "differential.py"]


def main():
    sys.path.insert(0, HERE)
    from driver import BINARY
    with open(BINARY, "rb") as f:
        print(f"driver {BINARY} sha256 {hashlib.sha256(f.read()).hexdigest()}")
    failed = []
    for name in TESTS:
        start = time.monotonic()
        proc = subprocess.run([sys.executable, "-I", os.path.join(HERE, name)], capture_output=True, text=True)
        took = time.monotonic() - start
        lines = (proc.stdout + proc.stderr).strip().splitlines()
        last = lines[-1] if lines else "(no output)"
        status = "ok" if proc.returncode == 0 else f"FAILED (status {proc.returncode})"
        print(f"{name:18} {status:22} {took:6.1f}s  {last}")
        for line in lines[:-1]:
            if line.strip().startswith("note:") or proc.returncode != 0:
                print(f"    {line.strip()}")
        if proc.returncode != 0:
            failed.append(name)
    print(f"summary: {len(TESTS) - len(failed)} of {len(TESTS)} test files pass" + (f"; failed: {', '.join(failed)}" if failed else ""))
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()

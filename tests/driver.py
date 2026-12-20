"""Runs the http1cli driver: one request per line in, one answer per line out; and the shared
pieces of E's tests (the configuration, message builders and the summaries' checksum).

Adapted from rattle-tls's tests/driver.py, itself from rattle-sha2's (MIT, Copyright (c) 2026
Mike Kelly). The binary is bazel-bin/cli/http1cli under the repository root, or $HTTP1CLI."""

import os
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BINARY = os.environ.get("HTTP1CLI", os.path.join(ROOT, "bazel-bin", "cli", "http1cli"))

AUTH = b"example.test:8443"
DATE = b"Sun, 20 Dec 2026 16:00:00 GMT"


def run(lines):
    """Sends the lines, and returns the exit status and the lines printed."""
    proc = subprocess.run([BINARY], input="".join(line + "\n" for line in lines),
                          capture_output=True, text=True)
    return proc.returncode, proc.stdout.splitlines()


def answers(lines):
    """Answers to well-formed requests: one line each, and exit status 0."""
    status, out = run(lines)
    if status != 0:
        nxt = lines[len(out)][:160] if len(out) < len(lines) else ""
        raise SystemExit(f"FAIL: the driver exited with status {status} on well-formed input "
                         f"(answered {len(out)} of {len(lines)}; next: {nxt})")
    if len(out) != len(lines):
        raise SystemExit(f"FAIL: {len(lines)} requests but {len(out)} answers")
    return out


def hx(data):
    """Bytes as the protocol's hex, `-` for none."""
    return data.hex() if data else "-"


def unhx(text):
    """The protocol's hex back to bytes."""
    return b"" if text == "-" else bytes.fromhex(text)


def fx(fields):
    """Fields as the protocol's FIELDS."""
    return ",".join(hx(n) + ":" + hx(v) for n, v in fields) if fields else "-"


class Tally:
    """Counts agreements and records disagreements; `done` prints and exits 1 at any."""

    def __init__(self, name):
        self.name = name
        self.ok = 0
        self.bad = []
        self.notes = []

    def check(self, label, want, got, context=""):
        if want == got:
            self.ok += 1
            return True
        self.bad.append((label, want, got, context))
        return False

    def note(self, text):
        self.notes.append(text)

    def done(self):
        for label, want, got, context in self.bad[:15]:
            print(f"FAIL {label}: {context[:200]}\n  want {str(want)[:300]}\n  got  {str(got)[:300]}")
        for n in self.notes:
            print(f"  note: {n}")
        total = self.ok + len(self.bad)
        print(f"{self.name}: {self.ok} of {total} checks agree")
        sys.stdout.flush()
        if self.bad:
            raise SystemExit(1)
        return total


# ---- Messages


def request(method=b"GET", target=b"/", fields=None, body=b"", version=b"HTTP/1.1", host=True):
    """A request's bytes; `fields` are (name, raw value) pairs written `name: value` (or
    `name:value` when the value begins with whitespace or is given raw)."""
    out = method + b" " + target + b" " + version + b"\r\n"
    if host:
        out += b"Host: " + AUTH + b"\r\n"
    for n, v in fields or []:
        out += n + b":" + (v if v[:1] in (b" ", b"\t") else b" " + v if v else b"") + b"\r\n"
    return out + b"\r\n" + body


def response(status=b"200", reason=b"OK", fields=None, body=b"", version=b"HTTP/1.1"):
    out = version + b" " + status + b" " + reason + b"\r\n"
    for n, v in fields or []:
        out += n + b":" + (v if v[:1] in (b" ", b"\t") else b" " + v if v else b"") + b"\r\n"
    return out + b"\r\n" + body


def trimmed(fields, host=True):
    """The fields as parsed: Host first if sent, values without surrounding OWS."""
    out = [(b"Host", AUTH)] if host else []
    return out + [(n, v.strip(b" \t")) for n, v in fields or []]


# ---- The summaries' checksum (src/main.rt, "Partitions")


def _mix(h, x):
    return (h % 2**32) * 31 + x


def _mix_bytes(h, xs):
    for b in xs:
        h = _mix(h, b)
    return _mix(h, 256)


def _mix_fields(h, fs):
    for n, v in fs:
        h = _mix_bytes(h, n)
        h = _mix_bytes(h, v)
    return _mix(h, 257)


METHOD_INDEX = {"GET": 0, "HEAD": 1, "POST": 2}


def sum_request(method, target, fields, body):
    h = _mix(0, METHOD_INDEX[method])
    h = _mix_bytes(h, target)
    h = _mix_fields(h, fields)
    return _mix_bytes(h, body)


def sum_response(status, reason, fields, body):
    h = _mix(0, status)
    h = _mix_bytes(h, reason)
    h = _mix_fields(h, fields)
    return _mix_bytes(h, body)


def parse_fields(text):
    if text == "-":
        return []
    return [tuple(unhx(p) for p in item.split(":")) for item in text.split(",")]

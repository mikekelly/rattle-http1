"""Differential and loopback compatibility against Python's standard library (h11 is not
installed, and nothing is installed): compatibility evidence only, not a proof obligation.

1. Responses: `http.client.HTTPResponse`, fed each response fixture through a socket stand-in.
   On every fixture that our parser completes, Python must agree on status, reason, fields,
   body and consumed length. Where we refuse and Python accepts, the fixture must be in
   DELIBERATE_RESPONSE (our strict refusals, PLAN §3 / E-2 / D-H3); any other difference fails.
2. Requests: `http.server.BaseHTTPRequestHandler` (protocol_version "HTTP/1.1") parsing the
   request line and fields of each request fixture, the body read by its Content-Length. On
   every fixture that our parser completes, Python must agree on method, target, fields, body
   and consumed length; where we refuse and Python's `parse_request` accepts, the fixture must
   be in DELIBERATE_REQUEST.
3. Loopback on 127.0.0.1 (ephemeral ports): a Python `http.server` answering the bytes that our
   `client` encodes, and a Python `http.client` request whose raw bytes our `server` parses and
   answers.

Run: python3 -I tests/differential.py (from the repository root)."""

import http.client
import http.server
import io
import os
import socket
import sys
import threading

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from driver import AUTH, DATE, Tally, answers, fx, hx, parse_fields, unhx  # noqa: E402
from fixtures import REQUESTS, RESPONSES, req_line, resp_line  # noqa: E402

# Responses that we refuse and Python accepts, each for a stated reason.
DELIBERATE_RESPONSE = {
    "204-cl": "RFC 9110 §8.6: a 204 with Content-Length is refused (Python reads no body)",
    "205-no-cl": "D-H3: close-delimited bodies are refused (Python reads to close)",
    "101": "D-H3: 1xx refused",
    "199": "D-H3: 1xx refused",
    "http10": "E-2: only HTTP/1.1 status lines",
    "cl-list": "strict: a Content-Length list refused",
    "cl-not-digits": "strict 1*DIGIT (Python falls back to reading to close)",
    "conn-bad": "Connection elements must be tokens",
    "obs-fold": "E-2: obs-fold refused (Python unfolds)",
    "ws-before-colon": "RFC 9112 §5.1: whitespace before the colon refused",
    "no-cl": "D-H3: close-delimited bodies are refused",
    "too-large-head": "the 8,192-byte head limit",
    "status-line-long": "the 512-byte status line limit",
    "33-fields": "the 32-field limit (Python allows 100)",
    "ctl-in-reason": "RFC 9112 §4: reason bytes are HTAB, SP, VCHAR or obs-text",
    "mixed-unsupported-before-fields": "E-2: only HTTP/1.1 (and obs-fold)",
    "mixed-204-cl-before-head-rule": "RFC 9110 §8.6",
    "no-reason-sp": "RFC 9112 §4: the SP before an empty reason is required",
    "600": "RFC 9110 §15: codes are 100-599 (Python accepts any three digits from 100)",
    "cut-head": "incomplete for us",
    "te-gzip": "D-H3: close-delimited by a non-chunked coding (RFC 9112 §6.3 rule 4), refused (Python reads to close)",
    "te-chunked-gzip": "the same",
    "te-invalid": "RFC 9112 §6.1: transfer codings are tokens (E-3)",
    "te-params": "E-3: no transfer-coding parameters",
    "te-gzip-cl": "RFC 9112 §6.1: Content-Length with Transfer-Encoding refused",
}

# Requests that we refuse and Python's parse_request accepts (it checks only the request line's
# shape, the version and the header syntax; methods, targets, Host and framing are left to the
# handler).
DELIBERATE_REQUEST = {
    "row2-one-sp": "RFC 9112 §3: method SP target SP version (Python reads `GET /HTTP/1.1` as an HTTP/0.9 request for /HTTP/1.1)",
    "row2-version-two-digits": "RFC 9112 §2.3: HTTP/DIGIT.DIGIT (Python reads HTTP/1.10 as version 1.10)",
    "row5-bare-lf-in-value": "only CRLF ends a line (Python ends the field at the bare LF and reads the rest as another line)",
    "conn-bad": "Connection elements must be tokens", "conn-bad-head": "the same, for HEAD",
    "row2-double-sp": "RFC 9112 §3: exactly one SP (Python splits on runs of whitespace)",
    "row2-double-sp-head": "the same", "row2-head-tab": "the same (HTAB)", "row2-method-not-token": "RFC 9110 §9.1: the method is a token",
    "row2-trailing-sp": "exactly two SP",
    "row3-414": "the 2,048-byte target limit", "row4-400": "the 2,100-byte request line limit",
    "row5-33-fields": "the 32-field limit (Python allows 100)", "row5-long-line": "the 4,096-byte field line limit",
    "row5-obs-fold": "obs-fold refused", "row5-ws-before-colon": "RFC 9112 §5.1",
    "row5-ctl-in-value": "RFC 9110 §5.5", "row5-del-in-value": "RFC 9110 §5.5",
    "row5-bare-cr-in-value": "RFC 9110 §5.5", "row5-nul-in-name": "the name is a token",
    "row5-empty-name": "the name is a token", "row5-no-colon": "a field line needs a colon",
    "row5-sp-first-field": "whitespace after the start line",
    "row6-http10": "E-2: 501 for other versions (Python serves HTTP/1.0)",
    "row6-http09-head": "E-2", "row7-get-star": "asterisk-form only for OPTIONS",
    "row7-post-star": "the same", "row7-connect-origin": "CONNECT needs authority-form",
    "row7-get-ip-authority": "not a target form for GET", "row7-fragment": "no fragment in a target",
    "row7-abs-fragment": "the same", "row7-quote": "not a pchar", "row7-pct-bad": "percent triplets validated",
    "row7-pct-short": "the same", "row7-pct-end": "the same", "row7-pct-half": "the same", "row7-pct-head": "the same",
    "row8-no-host": "RFC 9112 §3.2: exactly one Host", "row8-two-hosts": "the same",
    "row8-mismatch": "Host must be our authority", "row8-case": "byte for byte", "row8-no-port": "the same",
    "row9-cl-te": "RFC 9112 §6.1", "row10-cl-twice-same": "strict Content-Length", "row10-cl-plus": "the same", "row10-cl-minus": "the same",
    "row11-te-gzip": "RFC 9112 §6.3 rule 4", "row11-te-chunked-twice": "the same", "row11-te-two-lines": "the same",
    "row11-te-empty": "the same", "row11-te-params": "E-3", "row11-te-chunked-gzip": "the same",
    "row12-expect-bad": "token lists", "row12-expect-params": "E-3", "row12-upgrade-bad": "token lists",
    "row13-put": "GET, HEAD, POST only", "row13-lower-get": "the same", "row13-options-star": "the same",
    "row13-options-origin": "the same", "row13-connect-authority": "the same", "row13-delete": "the same",
    "row14-absolute": "D-H1: origin-form only", "row14-absolute-head": "the same",
    "row14-scheme-like-authority": "the same", "row14-absolute-post": "the same",
    "row15-te-chunked": "no chunked", "row15-te-gzip-chunked": "the same", "row15-expect": "no Expect",
    "row15-upgrade": "no Upgrade", "row16-413": "the 65,536-byte body limit",
    "row16-413-head": "the same", "mixed-414-on-long-line": "the target limit",
    "mixed-501-method-big-body": "methods", "mixed-400-line5-of-40": "field names are tokens",
    "mixed-431-before-bad-line": "the 32-field limit", "mixed-400-target-before-host": "targets",
    "mixed-400-host-before-method": "Host",
    "mixed-501-te-before-expect": "no chunked", "mixed-501-version-before-host": "E-2",
    "row1-431": "the 8,192-byte head limit", "row1-bare-lf": "only CRLF ends a line",
    "row17-waits": "incomplete for us", "row17-waits-max": "incomplete for us", "incomplete-head": "incomplete for us",
}


# Fixtures that we refuse and Python refuses too (agreement, listed so that a change shows).
BOTH_REFUSE_RESPONSE = set(['099', '100', '204-te', 'bad-version', 'chunked', 'cl-big', 'cl-huge', 'cl-max-waits', 'cl-te', 'cl-twice', 'cut-body', 'mixed-1xx-before-te', 'mixed-malformed-before-version', 'status-2-digits', 'status-4-digits', 'te-chunked-twice'])
BOTH_REFUSE_REQUEST = set(['empty', 'mixed-400-cl-before-method', 'mixed-400-line-before-414', 'row1-431-head', 'row10-cl-empty', 'row10-cl-hex', 'row10-cl-list', 'row16-413-huge', 'row2-bad-version', 'row2-empty-line-first', 'row2-empty-method', 'row2-lower-version', 'row2-three-sp', 'row6-http20'])


class Tracked(io.BytesIO):
    """The bytes, remembering how far they were read when closed."""

    at = None

    def close(self):
        if not self.closed:
            self.at = self.tell()
        super().close()

    def position(self):
        return self.at if self.closed else self.tell()


class Sock:
    """A socket stand-in: `makefile` gives the bytes."""

    def __init__(self, data):
        self.file = Tracked(data)

    def makefile(self, *_args, **_kwargs):
        return self.file


def python_response(method, data):
    """What http.client makes of the bytes: (status, reason, fields, body, consumed) or an error."""
    s = Sock(data)
    r = http.client.HTTPResponse(s, method=method)
    try:
        r.begin()
        body = r.read()
    except Exception as e:  # noqa: BLE001
        return ("error", type(e).__name__)
    fields = [(n.encode("latin-1"), v.encode("latin-1").strip(b" \t")) for n, v in r.getheaders()]
    return ("ok", r.status, r.reason.encode("latin-1"), fields, body, s.file.position())


class Handler(http.server.BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def __init__(self, data):  # noqa: D107 (no socket: parse only)
        self.rfile = io.BytesIO(data)
        self.wfile = io.BytesIO()
        self.client_address = ("127.0.0.1", 0)
        self.request_version = self.default_request_version
        self.close_connection = True

    def log_message(self, *_args):
        pass


def python_request(data):
    h = Handler(data)
    try:
        h.raw_requestline = h.rfile.readline(65537)
        if not h.parse_request():
            return ("refused", h.wfile.getvalue().split(b"\r\n", 1)[0].decode("latin-1"))
        fields = [(n.encode("latin-1"), v.encode("latin-1").strip(b" \t")) for n, v in h.headers.items()]
        n = int(h.headers.get("Content-Length", "0"))
        body = h.rfile.read(n)
        return ("ok", h.command, h.path.encode("latin-1"), fields, body, h.rfile.tell())
    except Exception as e:  # noqa: BLE001
        return ("error", type(e).__name__)


def ours(lines):
    return answers(lines)


def compare_responses(t):
    lines = [f"resp {m} {hx(msg + suffix)}" for _, m, msg, _, suffix in RESPONSES]
    got = ours(lines)
    seen_deliberate = set()
    agreed = 0
    for (name, m, msg, exp, suffix), g in zip(RESPONSES, got):
        assert g == resp_line(exp, len(msg)), (name, g)  # fixtures.py checks this too
        py = python_response(m, msg + suffix)
        w = g.split(" ")
        if w[0] == "complete":
            mine = ("ok", int(w[2]), unhx(w[3]), parse_fields(w[4]), unhx(w[5]), int(w[1]))
            if t.check(f"response {name}", mine, py, "Python http.client vs ours"):
                agreed += 1
        elif py[0] == "ok":
            seen_deliberate.add(name)
            t.check(f"response {name} is a listed deliberate difference", True, name in DELIBERATE_RESPONSE,
                    f"we answer {g}; Python accepts {str(py)[:120]}")
    stale = sorted(set(DELIBERATE_RESPONSE) - seen_deliberate)
    t.check("responses: the deliberate differences are exactly the listed ones", [], stale)
    both = {name for name, _, _, exp, _ in RESPONSES if exp[0] != "complete"} - seen_deliberate
    t.check("responses: both refuse exactly the listed ones", sorted(BOTH_REFUSE_RESPONSE), sorted(both))
    t.note(f"responses: {agreed} complete fixtures agree with http.client; {len(seen_deliberate)} deliberate "
           f"differences (we refuse, Python accepts); listed but Python also refuses: {stale}")


def compare_requests(t):
    lines = [f"req {hx(AUTH)} {hx(msg + suffix)}" for _, msg, _, suffix in REQUESTS]
    got = ours(lines)
    seen = set()
    agreed = 0
    for (name, msg, exp, suffix), g in zip(REQUESTS, got):
        assert g == req_line(exp, len(msg)), (name, g)
        py = python_request(msg + suffix)
        w = g.split(" ")
        if w[0] == "complete":
            mine = ("ok", w[2], unhx(w[3]), parse_fields(w[4]), unhx(w[5]), int(w[1]))
            if t.check(f"request {name}", mine, py, "Python BaseHTTPRequestHandler vs ours"):
                agreed += 1
        elif py[0] == "ok":
            seen.add(name)
            t.check(f"request {name} is a listed deliberate difference", True, name in DELIBERATE_REQUEST,
                    f"we answer {g}; Python accepts {str(py)[:120]}")
    stale = sorted(set(DELIBERATE_REQUEST) - seen)
    t.check("requests: the deliberate differences are exactly the listed ones", [], stale)
    both = {name for name, _, exp, _ in REQUESTS if exp[0] != "complete"} - seen
    t.check("requests: both refuse exactly the listed ones", sorted(BOTH_REFUSE_REQUEST), sorted(both))
    t.note(f"requests: {agreed} complete fixtures agree with BaseHTTPRequestHandler; {len(seen)} deliberate "
           f"differences (we refuse, Python's parse_request accepts); listed but Python also refuses: {stale}")


# ---- Loopback


class Answering(http.server.BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, *_args):
        pass

    def _answer(self, body, head=False):
        self.send_response(200)
        self.send_header("Content-Type", "text/plain")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Connection", "close")
        self.end_headers()
        if not head:
            self.wfile.write(body)
        self.close_connection = True

    def do_GET(self):  # noqa: N802
        self._answer(b"pong " + self.path.encode())

    def do_HEAD(self):  # noqa: N802
        self._answer(b"pong " + self.path.encode(), head=True)

    def do_POST(self):  # noqa: N802
        n = int(self.headers.get("Content-Length", "0"))
        self._answer(b"got " + self.rfile.read(n))


def exchange(port, data):
    with socket.create_connection(("127.0.0.1", port), timeout=10) as s:
        s.sendall(data)
        out = b""
        while True:
            chunk = s.recv(65536)
            if not chunk:
                return out
            out += chunk


def loopback_client(t):
    """Our client's encoded requests, answered by Python's http.server; our client parses the answer."""
    srv = http.server.HTTPServer(("127.0.0.1", 0), Answering)
    port = srv.server_address[1]
    th = threading.Thread(target=srv.serve_forever, daemon=True)
    th.start()
    auth = b"127.0.0.1:%d" % port
    host = [(b"Host", auth), (b"Connection", b"close")]
    runs = [("GET", b"/health", host, b"", b"pong /health"),
            ("HEAD", b"/health", host, b"", b""),
            ("POST", b"/acme/new-order", host + [(b"Content-Type", b"application/jose+json"), (b"Content-Length", b"9")], b'{"a":"b"}', b'got {"a":"b"}')]
    try:
        for m, target, fields, body, want_body in runs:
            sub = f"submit={m}/{hx(target)}/{fx(fields)}/{hx(body)}"
            [line] = answers([f"client {hx(auth)} {sub} out"])
            step, queued = line.split(" ")
            request_bytes = unhx(queued)
            reply = exchange(port, request_bytes)
            [line2] = answers([f"client {hx(auth)} {sub} w={len(request_bytes)} in={hx(reply)} eof left"])
            w = line2.split(" ")
            d = w[2].split(";")
            ok = (d[1].startswith("deliver.200.4f4b.") and d[1].split(".")[4] == hx(want_body)
                  and d[2] == "close" and w[4] == "-")
            t.check(f"loopback client {m} {target.decode()}", True, ok, f"Python answered {reply[:200]!r}; ours: {line2[:300]}")
    finally:
        srv.shutdown()
        srv.server_close()


def loopback_server(t):
    """Python's http.client requests, parsed by our server engine, which answers through the driver."""
    ls = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    ls.bind(("127.0.0.1", 0))
    ls.listen(1)
    port = ls.getsockname()[1]
    auth = b"127.0.0.1:%d" % port
    results = []

    def serve_one():
        c, _ = ls.accept()
        with c:
            c.settimeout(10)
            data = b""
            while b"\r\n\r\n" not in data:
                data += c.recv(65536)
            head, _, rest = data.partition(b"\r\n\r\n")
            n = 0
            for ln in head.split(b"\r\n")[1:]:
                k, _, v = ln.partition(b":")
                if k.strip().lower() == b"content-length":
                    n = int(v.strip())
            while len(rest) < n:
                rest += c.recv(65536)
            raw = data[:len(head) + 4] + rest
            body = b"seen"
            rf = [(b"Date", DATE), (b"Content-Length", b"%d" % len(body)), (b"Connection", b"close")]
            [line] = answers([f"server {hx(auth)} {hx(DATE)} in={hx(raw)} respond=200/{hx(b'OK')}/{fx(rf)}/{hx(body)} out"])
            results.append((raw, line))
            w = line.split(" ")
            c.sendall(unhx(w[2]) if len(w) == 3 else b"")

    try:
        for m, body in (("GET", None), ("HEAD", None), ("POST", b"\x00\x01binary\xff" * 50)):
            th = threading.Thread(target=serve_one, daemon=True)
            th.start()
            conn = http.client.HTTPConnection("127.0.0.1", port, timeout=10)
            conn.request(m, "/acme/directory?x=1", body=body, headers={"Connection": "close"})
            r = conn.getresponse()
            got_body = r.read()
            conn.close()
            th.join(10)
            raw, line = results[-1]
            dispatched = line.split(" ")[0].split(";")[1].split(".")
            ok = (dispatched[0] == "dispatch" and dispatched[1] == m and unhx(dispatched[2]) == b"/acme/directory?x=1"
                  and unhx(dispatched[4]) == (body or b"") and r.status == 200
                  and got_body == (b"" if m == "HEAD" else b"seen"))
            t.check(f"loopback server {m}", True, ok, f"Python sent {raw[:200]!r}; ours: {line[:300]}")
    finally:
        ls.close()


def main():
    t = Tally("differential")
    compare_responses(t)
    compare_requests(t)
    loopback_client(t)
    loopback_server(t)
    t.note("compatibility evidence only (Python's http.client and http.server; h11 is not installed)")
    t.done()


if __name__ == "__main__":
    main()

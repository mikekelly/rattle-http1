"""The scans and small functions of `http1_wire` one by one (`prim`), the byte classes against
their RFC definitions for all 256 bytes, and the encoders' other commands (`ser-*`, `send-*`,
`error-msg`, `same-*`, `outward`), each with a hand-written answer.

Run: python3 -I tests/scans.py (from the repository root)."""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from driver import AUTH, DATE, Tally, answers, fx, hx, request, response, trimmed  # noqa: E402
from framing import REASONS, error_response  # noqa: E402

DIGIT = set(b"0123456789")
ALPHA = set(b"ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz")
TCHAR = DIGIT | ALPHA | set(b"!#$%&'*+-.^_`|~")  # RFC 9110 §5.6.2
UNRESERVED = DIGIT | ALPHA | set(b"-._~")  # RFC 3986 §2.3
SUB_DELIMS = set(b"!$&'()*+,;=")  # RFC 3986 §2.2
PCHAR = UNRESERVED | SUB_DELIMS | set(b":@")  # RFC 3986 §3.3, pct-encoded apart
CLASSES = {
    "tchar": TCHAR,
    "fieldchar": {9, 32} | set(range(0x21, 0x7F)) | set(range(0x80, 0x100)),  # RFC 9110 §5.5
    "pathchar": PCHAR | set(b"/?"),
    "abschar": PCHAR | set(b"/?[]"),
    "authchar": UNRESERVED | SUB_DELIMS | set(b":[]"),
    "schemechar": ALPHA | DIGIT | set(b"+-."),  # RFC 3986 §3.1
    "ows": {9, 32},  # RFC 9110 §5.6.3
    "digit": DIGIT,
    "hostchar": set(b"abcdefghijklmnopqrstuvwxyz0123456789-."),  # PLAN §1, `auth`
}
# "%" (37) is in none of pathchar, abschar and authchar: a percent triplet is uri_ok's business
# (RFC 3986 §2.1, pct-encoded), so the class itself answers false for it.


def main():
    t = Tally("scans")
    cases = []

    def add(label, line, want):
        cases.append((label, line, want))

    for name, members in CLASSES.items():
        for c in range(256):
            add(f"in_class {name} {c}", f"prim in_class {name} {c}", "true" if c in members else "false")
    G = request(b"GET", b"/a", [(b"X", b"  v  ")])
    add("byte_at 0", f"prim byte_at {hx(G)} 0", str(G[0]))
    add("byte_at beyond", f"prim byte_at {hx(G)} {len(G)}", "0")
    add("all_in tchar GET", f"prim all_in tchar {hx(G)} 0 3", "true")
    add("all_in tchar GET SP", f"prim all_in tchar {hx(G)} 0 4", "false")
    add("all_in empty range", f"prim all_in digit {hx(G)} 5 5", "true")
    add("find SP", f"prim find 32 {hx(G)} 0 {len(G)}", "3")
    add("find second SP", f"prim find 32 {hx(G)} 4 {len(G)}", "6")
    add("find none", f"prim find 64 {hx(G)} 0 {len(G)}", str(len(G)))
    add("find_crlf", f"prim find_crlf {hx(G)} 0 {len(G)}", str(G.index(b"\r\n")))
    add("find_crlf none", f"prim find_crlf {hx(b'ab\r')} 0 3", "3")
    add("ends_head at the end", f"prim ends_head {hx(G)} {len(G)}", "true")
    add("ends_head one before", f"prim ends_head {hx(G)} {len(G) - 1}", "false")
    add("ends_head below 4", f"prim ends_head {hx(b'\r\n\r\n')} 3", "false")
    add("head_end", f"prim head_end {hx(G + b'\r\n\r\n')}", str(len(G)))
    add("head_end none", f"prim head_end {hx(G[:-1])}", "none")
    add("head_end beyond 8192", f"prim head_end {hx(b'a' * 8189 + b'\r\n\r\n')}", "none")
    add("head_end at 8192", f"prim head_end {hx(b'a' * 8188 + b'\r\n\r\n')}", "8192")
    v = G.index(b"  v")
    add("skip ows", f"prim skip ows {hx(G)} {v} {len(G)}", str(v + 2))
    add("rskip ows", f"prim rskip ows {hx(G)} {v} {v + 5}", str(v + 3))
    add("rskip all ows", f"prim rskip ows {hx(b'   ')} 0 3", "0")
    add("uri_ok triplets", f"prim uri_ok pathchar {hx(b'/a%2Fb')} 0 6", "true")
    add("uri_ok bad triplet", f"prim uri_ok pathchar {hx(b'/a%2Gb')} 0 6", "false")
    add("uri_ok short triplet", f"prim uri_ok pathchar {hx(b'/a%2')} 0 4", "false")
    add("lower_is", f"prim lower_is {hx(b'xContent-LENGTHx')} 1 15 {hx(b'content-length')}", "true")
    add("lower_is length differs", f"prim lower_is {hx(b'Host')} 0 3 {hx(b'host')}", "false")
    add("named", f"prim named {hx(b'HoSt')} {hx(b'host')}", "true")
    add("named not", f"prim named {hx(b'Hosts')} {hx(b'host')}", "false")
    add("same_at", f"prim same_at {hx(G)} 4 {hx(b'/a')}", "true")
    add("same_at case", f"prim same_at {hx(G)} 0 {hx(b'get')}", "false")
    add("is_lit", f"prim is_lit {hx(G)} 0 3 {hx(b'GET')}", "true")
    add("is_lit longer range", f"prim is_lit {hx(G)} 0 4 {hx(b'GET')}", "false")
    add("same", f"prim same {hx(b'abc')} {hx(b'abc')}", "true")
    add("same prefix", f"prim same {hx(b'abc')} {hx(b'ab')}", "false")
    add("same empty", "prim same - -", "true")
    for text, ok in ((b"0", True), (b"0065536", True), (b"", False), (b"1 ", False), (b"+1", False), (b"1,1", False)):
        add(f"length_syntax {text!r}", f"prim length_syntax {hx(text)}", "true" if ok else "false")
    for text, n in ((b"0", 0), (b"0065536", 65536), (b"65537", 65537), (b"99999999999999999999", None)):
        if n is None:
            add("decimal capped", f"prim decimal {hx(text)}", None)  # checked below: above 65,536
        else:
            add(f"decimal {text!r}", f"prim decimal {hx(text)}", str(n))
    add("slice", f"prim slice {hx(G)} 4 6", hx(b"/a"))
    add("slice beyond", f"prim slice {hx(b'abc')} 2 9", hx(b"c"))
    add("slice reversed", f"prim slice {hx(b'abc')} 2 1", "-")
    for k, values, want in (("token", [b"close"], "true 1 0 false"),
                            ("token", [b"gzip, chunked"], "true 2 1 true"),
                            ("token", [b"chunked", b"chunked"], "true 2 2 true"),
                            ("token", [b",, a ,"], "true 1 0 false"),
                            ("token", [b"a b"], "false 1 0 false"),  # invalid; the other parts as scanned
                            ("protocol", [b"h2c/1, websocket"], "true 2 0 false"),
                            ("protocol", [b"a/b/c"], "false 1 0 false")):
        add(f"scan_list {k} {values}", f"prim scan_list {k} {','.join(hx(v) for v in values)}", want)
    add("imf_shape", f"prim imf_shape {hx(DATE)}", "true")
    add("imf_shape short", f"prim imf_shape {hx(DATE[:-1])}", "false")
    add("imf_shape lower gmt", f"prim imf_shape {hx(DATE[:-3] + b'gmt')}", "false")
    for a, ok in ((AUTH, True), (b"a:1", True), (b"a:65535", True), (b"a:123456", False), (b"A:1", False),
                  (b":1", False), (b"a:", False), (b"a", False), (b"a:1:2", False), (b"a_b:1", False)):
        add(f"auth_shape {a!r}", f"prim auth_shape {hx(a)}", "true" if ok else "false")
    line = b"Name:  value \t"
    add("field_line", f"prim field_line {hx(line)} 0 {len(line)}", f"{hx(b'Name')}:{hx(b'value')}")
    add("field_line no colon", f"prim field_line {hx(b'Name')} 0 4", "invalid")
    add("field_line oversize", f"prim field_line {hx(b'X:' + b'v' * 4095)} 0 4097", "oversize")
    add("field_line at 4096", f"prim field_line {hx(b'X:' + b'v' * 4094)} 0 4096", f"{hx(b'X')}:{hx(b'v' * 4094)}")
    l0 = G.index(b"\r\n")
    add("fields", f"prim fields {hx(G)} {l0} {len(G)}", fx(trimmed([(b"X", b"v")])))
    add("fields obs-fold", f"prim fields {hx(b'GET / HTTP/1.1\r\nX: a\r\n b\r\n\r\n')} 14 27", "invalid")
    add("summarize", f"prim summarize {fx([(b'Host', AUTH), (b'content-length', b'5'), (b'Transfer-Encoding', b'gzip, chunked'), (b'Expect', b'x'), (b'Upgrade', b'h2c/1'), (b'Connection', b'close')])}",
        f"1 {hx(AUTH)} 1 {hx(b'5')} 1 true/2/1/true 1 true 1 true true")
    add("summarize empty", "prim summarize -", "0 - 0 - 0 true/0/0/false 0 true 0 true true")
    add("head_prefix", f"prim head_prefix {hx(b'HEAD /')}", "true")
    add("head_prefix tab", f"prim head_prefix {hx(b'HEAD\t/')}", "false")
    add("head_prefix short", f"prim head_prefix {hx(b'HEAD')}", "false")
    add("request_head", f"prim request_head {hx(AUTH)} {hx(G)} {len(G)}", f"ok GET {hx(b'/a')} {fx(trimmed([(b'X', b'v')]))} 0")
    add("request_head refused", f"prim request_head {hx(AUTH)} {hx(b'PUT / HTTP/1.1\r\nHost: ' + AUTH + b'\r\n\r\n')} 40", "refused 501")
    RB = response(fields=[(b"Content-Length", b"5")], body=b"hello")
    add("response_head", f"prim response_head GET {hx(RB)} {len(RB) - 5}", f"ok 200 4f4b {fx([(b'Content-Length', b'5')])} 5")
    add("response_head HEAD", f"prim response_head HEAD {hx(RB)} {len(RB) - 5}", f"ok 200 4f4b {fx([(b'Content-Length', b'5')])} 0")
    add("response_head failed", f"prim response_head GET {hx(response(b'100', b'Continue'))} {len(response(b'100', b'Continue'))}", "failed unsupported")
    # The encoders' other commands.
    hf = trimmed([(b"Connection", b"close")])
    health = request(b"GET", b"/health", [(b"Connection", b"close")])
    add("ser-req", f"ser-req GET {hx(b'/health')} {fx(hf)} -", hx(health))
    add("ser-req any request", f"ser-req POST {hx(b'x y')} {fx([(b'A', b' b ')])} {hx(b'zz')}", hx(b"POST x y HTTP/1.1\r\nA:  b \r\n\r\nzz"))
    rf = [(b"Date", DATE), (b"Content-Length", b"2"), (b"Connection", b"close")]
    add("ser-resp GET", f"ser-resp GET 200 {hx(b'OK')} {fx(rf)} {hx(b'ok')}", hx(response(fields=rf, body=b"ok")))
    add("ser-resp HEAD", f"ser-resp HEAD 200 {hx(b'OK')} {fx(rf)} {hx(b'ok')}", hx(response(fields=rf)))
    add("send-req", f"send-req {hx(AUTH)} GET {hx(b'/health')} {fx(hf)} -", "true")
    add("send-req other host", f"send-req {hx(b'other.test:1')} GET {hx(b'/health')} {fx(hf)} -", "false")
    add("send-req CL mismatch", f"send-req {hx(AUTH)} POST {hx(b'/')} {fx(hf + [(b'Content-Length', b'3')])} {hx(b'ab')}", "false")
    add("send-req body without CL", f"send-req {hx(AUTH)} POST {hx(b'/')} {fx(hf)} {hx(b'ab')}", "false")
    add("send-req absolute", f"send-req {hx(AUTH)} GET {hx(b'http://x/')} {fx(hf)} -", "false")
    add("send-resp", f"send-resp GET 200 {hx(b'OK')} {fx(rf)} {hx(b'ok')}", "true")
    add("send-resp no Date", f"send-resp GET 200 {hx(b'OK')} {fx(rf[1:])} {hx(b'ok')}", "false")
    add("send-resp two Dates", f"send-resp GET 200 {hx(b'OK')} {fx(rf[:1] + rf)} {hx(b'ok')}", "false")
    add("send-resp 204 with body", f"send-resp GET 204 {hx(b'No Content')} {fx([rf[0], rf[2]])} {hx(b'x')}", "false")
    add("send-resp 204", f"send-resp GET 204 {hx(b'No Content')} {fx([rf[0], rf[2]])} -", "true")
    add("send-resp 205 empty", f"send-resp GET 205 {hx(b'Reset Content')} {fx([rf[0], (b'Content-Length', b'0'), rf[2]])} -", "true")
    add("send-resp 304", f"send-resp GET 304 {hx(b'Not Modified')} {fx([rf[0], rf[2]])} -", "false")
    add("send-resp 405 without Allow", f"send-resp GET 405 {hx(b'Method Not Allowed')} {fx([rf[0], (b'Content-Length', b'0'), rf[2]])} -", "false")
    add("send-resp 405 with Allow", f"send-resp GET 405 {hx(b'Method Not Allowed')} {fx([rf[0], (b'Allow', b'GET, HEAD'), (b'Content-Length', b'0'), rf[2]])} -", "true")
    add("send-resp 101", f"send-resp GET 101 {hx(b'Switching')} {fx([rf[0], (b'Content-Length', b'0'), rf[2]])} -", "false")
    add("send-resp Trailer", f"send-resp GET 200 {hx(b'OK')} {fx(rf + [(b'Trailer', b'X')])} {hx(b'ok')}", "false")
    add("send-resp HEAD keeps CL", f"send-resp HEAD 200 {hx(b'OK')} {fx(rf)} {hx(b'ok')}", "true")
    # Conformance review B1: 205 has no content, so its one Content-Length is 0 (RFC 9110
    # §15.3.6), for HEAD too; 204 has none (RFC 9110 §8.6).
    f205 = lambda cl: [rf[0], (b"Content-Length", cl), rf[2]]  # noqa: E731
    add("send-resp 205 HEAD, CL 1", f"send-resp HEAD 205 {hx(b'Reset Content')} {fx(f205(b'1'))} -", "false")
    add("send-resp 205 HEAD, CL 0", f"send-resp HEAD 205 {hx(b'Reset Content')} {fx(f205(b'0'))} -", "true")
    add("send-resp 205 HEAD, no CL", f"send-resp HEAD 205 {hx(b'Reset Content')} {fx([rf[0], rf[2]])} -", "false")
    add("send-resp 205 with body", f"send-resp GET 205 {hx(b'Reset Content')} {fx(f205(b'1'))} {hx(b'x')}", "false")
    add("send-resp 204 HEAD with CL 0", f"send-resp HEAD 204 {hx(b'No Content')} {fx(f205(b'0'))} -", "false")
    add("send-resp TE", f"send-resp GET 200 {hx(b'OK')} {fx(rf + [(b'TE', b'trailers')])} {hx(b'ok')}", "false")
    # Our server sends no Connection option but close either (RFC 9110 §7.6.1; PROFILE: the
    # server answers with Connection: close).
    add("send-resp Connection: x-foo", f"send-resp GET 200 {hx(b'OK')} {fx(rf + [(b'Connection', b'x-foo')])} {hx(b'ok')}", "false")
    add("send-resp HEAD Connection: keep-alive", f"send-resp HEAD 200 {hx(b'OK')} {fx(rf + [(b'Connection', b'keep-alive')])} {hx(b'ok')}", "false")
    add("send-resp close twice, any case", f"send-resp GET 200 {hx(b'OK')} {fx(rf + [(b'connection', b'CLOSE')])} {hx(b'ok')}", "true")
    # Conformance review S2: our client sends no Trailer, TE, Transfer-Encoding, Upgrade or Expect,
    # and no Connection option but close (RFC 9110 §7.6.1, §10.1.4).
    for label, extra in (("Trailer", [(b"Trailer", b"X")]), ("TE trailers", [(b"TE", b"trailers")]),
                         ("TE chunked", [(b"TE", b"chunked")]), ("Connection: Host", [(b"Connection", b"Host")]),
                         ("Upgrade", [(b"Upgrade", b"h2c")]), ("Expect", [(b"Expect", b"100-continue")])):
        add(f"send-req {label}", f"send-req {hx(AUTH)} GET {hx(b'/health')} {fx(hf + extra)} -", "false")
    add("send-req Connection: close, TE", f"send-req {hx(AUTH)} GET {hx(b'/health')} {fx(trimmed([(b'Connection', b'close, TE')]))} -", "false")
    add("send-req close twice, any case", f"send-req {hx(AUTH)} GET {hx(b'/health')} {fx(hf + [(b'connection', b'CLOSE')])} -", "true")
    # Conformance review S1: RFC 9110 §5.6.7's day-names and months, case-sensitive.
    days, months = b"Mon Tue Wed Thu Fri Sat Sun".split(), b"Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split()
    for i, dn in enumerate(days):
        add(f"imf_shape {dn.decode()}", f"prim imf_shape {hx(dn + DATE[3:])}", "true")
        add(f"imf_shape {dn.decode().upper()}", f"prim imf_shape {hx(dn.upper() + DATE[3:])}", "false")
        add(f"imf_shape {dn.decode().lower()}", f"prim imf_shape {hx(dn.lower() + DATE[3:])}", "false")
    for mn in months:
        add(f"imf_shape {mn.decode()}", f"prim imf_shape {hx(DATE[:8] + mn + DATE[11:])}", "true")
        add(f"imf_shape {mn.decode().upper()}", f"prim imf_shape {hx(DATE[:8] + mn.upper() + DATE[11:])}", "false")
    add("imf_shape Foo/Xxx", f"prim imf_shape {hx(b'Foo, 20 Xxx 2026 16:00:00 GMT')}", "false")
    add("imf_shape month as day", f"prim imf_shape {hx(b'Jan, 20 Dec 2026 16:00:00 GMT')}", "false")
    add("imf_shape day as month", f"prim imf_shape {hx(b'Sun, 20 Sun 2026 16:00:00 GMT')}", "false")
    # Conformance review S5: the host is 1 to 253 bytes (a canonical DnsName's maximum).
    for n, want in ((253, "true"), (254, "false")):
        add(f"auth_shape host {n}", f"prim auth_shape {hx(b'a' * n + b':65535')}", want)
        add(f"auth_shape dotted host {n}", f"prim auth_shape {hx((b'a' * 62 + b'.') * 4 + b'a' * (n - 252) + b':1')}", want)
    for code in (400, 413, 414, 431, 501, 500):
        body = REASONS[code] + b"\n"
        fields = [(b"Date", DATE), (b"Content-Type", b"text/plain"), (b"Content-Length", b"%d" % len(body)), (b"Connection", b"close")]
        add(f"error-msg {code}", f"error-msg {code} {hx(DATE)}", f"{code} {hx(REASONS[code])} {fx(fields)} {hx(body)}")
        for h in (0, 1):
            add(f"error {code} {h}", f"error {code} {h} {hx(DATE)}", hx(error_response(code, h)))
    add("same-req", f"same-req GET 2f - - GET 2f - -", "true")
    add("same-req method", f"same-req GET 2f - - HEAD 2f - -", "false")
    add("same-req fields", f"same-req GET 2f {fx([(b'A', b'b')])} - GET 2f {fx([(b'a', b'b')])} -", "false")
    add("same-resp", f"same-resp 200 4f4b - {hx(b'x')} 200 4f4b - {hx(b'x')}", "true")
    add("same-resp body", f"same-resp 200 4f4b - {hx(b'x')} 200 4f4b - {hx(b'y')}", "false")
    add("outward", f"outward {fx(rf + [(b'connection', b'close'), (b'Allow', b'GET'), (b'Upgrade', b'x'), (b'Trailer', b'y')])}",
        f"2 1 {hx(DATE)} 1 1 {hx(b'2')} 2")
    add("outward empty", "outward -", "0 0 - 0 0 - 0")

    got = answers([line for _, line, _ in cases])
    for (label, line, want), g in zip(cases, got):
        if want is None:
            t.check(label, True, g.isdigit() and int(g) > 65536, f"{line[:120]} answered {g}")
        else:
            t.check(label, want, g, line[:160])
    t.done()


if __name__ == "__main__":
    main()

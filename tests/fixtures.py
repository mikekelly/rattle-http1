"""E's fixture table: messages with their expected outcome, consumed length and suffix, each
written by hand from docs/PLAN.md §3 (the frozen dispositions) and RFC 9110/9112, and checked
against the driver's `req`/`req-eof` and `resp`/`resp-eof`.

Run: python3 -I tests/fixtures.py (from the repository root)."""

import base64
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from driver import AUTH, DATE, Tally, answers, fx, hx, request, response, trimmed  # noqa: E402

SEED_ACME = 9112  # public seed of the ACME-shaped bodies


def acme_jws(size=14800):
    """A JWS in the flattened JSON serialization (RFC 7515 §7.2.2), of `size` bytes, shaped like
    an ACME finalize POST (RFC 8555 §7.4): a protected header, a CSR payload, a signature."""
    rng = random.Random(SEED_ACME)
    b64 = lambda b: base64.urlsafe_b64encode(b).rstrip(b"=")  # noqa: E731
    protected = b64(b'{"alg":"ES256","kid":"https://example.test:8443/acme/acct/1","nonce":"'
                    + b64(bytes(rng.randrange(256) for _ in range(16)))
                    + b'","url":"https://example.test:8443/acme/order/1/finalize"}')
    sig = b64(bytes(rng.randrange(256) for _ in range(64)))
    shell = b'{"protected":"' + protected + b'","payload":"","signature":"' + sig + b'"}'
    need = size - len(shell)
    payload = b64(bytes(rng.randrange(256) for _ in range(need)))[:need]
    out = b'{"protected":"' + protected + b'","payload":"' + payload + b'","signature":"' + sig + b'"}'
    assert len(out) == size
    return out


def pem_chain(size=22298):
    """A PEM certificate chain (RFC 7468) of exactly `size` bytes."""
    rng = random.Random(SEED_ACME + 1)
    out = b""
    while True:
        der = bytes(rng.randrange(256) for _ in range(1500))
        b = base64.b64encode(der)
        lines = b"".join(b[i:i + 64] + b"\n" for i in range(0, len(b), 64))
        block = b"-----BEGIN CERTIFICATE-----\n" + lines + b"-----END CERTIFICATE-----\n"
        if len(out) + len(block) > size:
            break
        out += block
    tail_hdr, tail_end = b"-----BEGIN CERTIFICATE-----\n", b"\n-----END CERTIFICATE-----\n"
    room = size - len(out) - len(tail_hdr) - len(tail_end)
    b = base64.b64encode(bytes(rng.randrange(256) for _ in range(room)))[:room]
    out += tail_hdr + b + tail_end
    assert len(out) == size
    return out


# Expectations: ("complete", METHOD, target, fields, body) — consumed is the message's length,
# the suffix follows; ("refused", CODE, H); ("incomplete",). For responses, ("complete",
# STATUS, reason, fields, body); ("failed", KIND); ("incomplete",).

R = request
F = trimmed


def C(method, target, fields, body=b"", host=True):
    return ("complete", method, target, F(fields, host), body)


def REF(code, h=0):
    return ("refused", code, h)


INC = ("incomplete",)

BINARY = bytes(range(256))
JWS = acme_jws()

# (name, message, expectation, suffix)
REQUESTS = [
    ("get-health", R(b"GET", b"/health", [(b"Connection", b"close")]), C("GET", b"/health", [(b"Connection", b"close")]), b""),
    ("get-health-suffix", R(b"GET", b"/health", [(b"Connection", b"close")]), C("GET", b"/health", [(b"Connection", b"close")]), b"GET /next HTTP/1.1\r\n"),
    ("head", R(b"HEAD", b"/"), C("HEAD", b"/", []), b""),
    ("post-binary", R(b"POST", b"/upload", [(b"Content-Type", b"application/octet-stream"), (b"Content-Length", b"256")], BINARY),
     C("POST", b"/upload", [(b"Content-Type", b"application/octet-stream"), (b"Content-Length", b"256")], BINARY), b"\x00\xffNEXT"),
    ("acme-jws", R(b"POST", b"/acme/order/1/finalize", [(b"Content-Type", b"application/jose+json"), (b"Content-Length", str(len(JWS)).encode()), (b"Connection", b"close")], JWS),
     C("POST", b"/acme/order/1/finalize", [(b"Content-Type", b"application/jose+json"), (b"Content-Length", str(len(JWS)).encode()), (b"Connection", b"close")], JWS), b""),
    ("get-with-body", R(b"GET", b"/", [(b"Content-Length", b"3")], b"abc"), C("GET", b"/", [(b"Content-Length", b"3")], b"abc"), b"zz"),
    ("ows-and-repeats", R(b"GET", b"/", [(b"X", b"  a \t"), (b"x", b"b"), (b"X", b"\tc")]), C("GET", b"/", [(b"X", b"  a \t"), (b"x", b"b"), (b"X", b"\tc")]), b""),
    ("empty-value", R(b"GET", b"/", [(b"X-Empty", b"")]), C("GET", b"/", [(b"X-Empty", b"")]), b""),
    ("obs-text-value", R(b"GET", b"/", [(b"X", b"caf\xc3\xa9 \x80\xff")]), C("GET", b"/", [(b"X", b"caf\xc3\xa9 \x80\xff")]), b""),
    ("cl-zero", R(b"POST", b"/", [(b"Content-Length", b"0")]), C("POST", b"/", [(b"Content-Length", b"0")]), b"rest"),
    ("cl-leading-zeros", R(b"POST", b"/", [(b"Content-Length", b"0003")], b"abc"), C("POST", b"/", [(b"Content-Length", b"0003")], b"abc"), b""),
    ("te-field-is-ordinary", R(b"GET", b"/", [(b"TE", b"trailers"), (b"Trailer", b"X")]), C("GET", b"/", [(b"TE", b"trailers"), (b"Trailer", b"X")]), b""),
    # Connection nominations: options are tokens; empty elements allowed; the list is kept.
    ("conn-nominates", R(b"GET", b"/", [(b"Connection", b"close, X-Foo"), (b"X-Foo", b"1")]), C("GET", b"/", [(b"Connection", b"close, X-Foo"), (b"X-Foo", b"1")]), b""),
    ("conn-empty-elements", R(b"GET", b"/", [(b"Connection", b",, close ,")]), C("GET", b"/", [(b"Connection", b",, close ,")]), b""),
    ("conn-keep-alive", R(b"GET", b"/", [(b"Connection", b"keep-alive"), (b"Keep-Alive", b"timeout=5")]), C("GET", b"/", [(b"Connection", b"keep-alive"), (b"Keep-Alive", b"timeout=5")]), b""),
    ("conn-bad", R(b"GET", b"/", [(b"Connection", b"close, @")]), REF(400), b""),
    ("conn-bad-head", R(b"HEAD", b"/", [(b"Connection", b"a b")]), REF(400, 1), b""),
    # Row 1: no head end within 8,192 bytes.
    ("row1-431", b"GET /" + b"a" * 8187, REF(431), b""),
    ("row1-431-head", b"HEAD /" + b"a" * 8186, REF(431, 1), b""),
    ("row1-bare-lf", (b"GET / HTTP/1.1\nHost: " + AUTH + b"\nX: " + b"y" * 8200 + b"\n\n")[:8192], REF(431), b""),
    # Row 2: the request line.
    ("row2-one-sp", b"GET /HTTP/1.1\r\nHost: " + AUTH + b"\r\n\r\n", REF(400), b""),
    ("row2-three-sp", b"GET / x HTTP/1.1\r\nHost: " + AUTH + b"\r\n\r\n", REF(400), b""),
    ("row2-double-sp", b"GET  / HTTP/1.1\r\nHost: " + AUTH + b"\r\n\r\n", REF(400), b""),
    ("row2-double-sp-head", b"HEAD  / HTTP/1.1\r\nHost: " + AUTH + b"\r\n\r\n", REF(400, 1), b""),
    ("row2-head-tab", b"HEAD\t/ HTTP/1.1\r\nHost: " + AUTH + b"\r\n\r\n", REF(400, 0), b""),
    ("row2-empty-method", b" / HTTP/1.1\r\nHost: " + AUTH + b"\r\n\r\n", REF(400), b""),
    ("row2-method-not-token", R(b"GE(T", b"/"), REF(400), b""),
    ("row2-bad-version", R(version=b"HTTP/1.x"), REF(400), b""),
    ("row2-lower-version", R(version=b"http/1.1"), REF(400), b""),
    ("row2-version-two-digits", R(version=b"HTTP/1.10"), REF(400), b""),
    ("row2-empty-line-first", b"\r\n" + R(b"GET", b"/"), REF(400), b""),
    ("row2-trailing-sp", b"GET / HTTP/1.1 \r\nHost: " + AUTH + b"\r\n\r\n", REF(400), b""),
    # Row 3 and 4: target and line length (the boundaries themselves are in limits.py).
    ("row3-414", R(b"GET", b"/" + b"a" * 2048), REF(414), b""),
    ("row4-400", R(b"X" * 60, b"/" + b"a" * 2047), REF(400), b""),
    # Row 5: field lines.
    ("row5-33-fields", R(b"GET", b"/", [(b"X%d" % i, b"v") for i in range(32)]), REF(431), b""),
    ("row5-32-fields", R(b"GET", b"/", [(b"X%d" % i, b"v") for i in range(31)]), C("GET", b"/", [(b"X%d" % i, b"v") for i in range(31)]), b""),
    ("row5-long-line", R(b"GET", b"/", [(b"X", b"v" * 4095)]), REF(431), b""),
    ("row5-obs-fold", R(b"GET", b"/", [(b"X", b"y\r\n z")]), REF(400), b""),
    ("row5-sp-first-field", b"GET / HTTP/1.1\r\n Host: " + AUTH + b"\r\n\r\n", REF(400), b""),
    ("row5-no-colon", b"GET / HTTP/1.1\r\nHost: " + AUTH + b"\r\nNoColon\r\n\r\n", REF(400), b""),
    ("row5-ws-before-colon", b"GET / HTTP/1.1\r\nHost: " + AUTH + b"\r\nX : y\r\n\r\n", REF(400), b""),
    ("row5-empty-name", b"GET / HTTP/1.1\r\nHost: " + AUTH + b"\r\n: y\r\n\r\n", REF(400), b""),
    ("row5-ctl-in-value", R(b"GET", b"/", [(b"X", b"a\x01b")]), REF(400), b""),
    ("row5-del-in-value", R(b"GET", b"/", [(b"X", b"a\x7fb")]), REF(400), b""),
    ("row5-bare-cr-in-value", R(b"GET", b"/", [(b"X", b"a\rb")]), REF(400), b""),
    ("row5-bare-lf-in-value", R(b"GET", b"/", [(b"X", b"a\nb")]), REF(400), b""),
    ("row5-nul-in-name", b"GET / HTTP/1.1\r\nHost: " + AUTH + b"\r\nX\x00: y\r\n\r\n", REF(400), b""),
    # Row 6: valid HTTP/1.x outside the profile.
    ("row6-http10", R(version=b"HTTP/1.0"), REF(501), b""),
    ("row6-http20", R(version=b"HTTP/2.0"), REF(501), b""),
    ("row6-http09-head", R(b"HEAD", version=b"HTTP/0.9"), REF(501, 1), b""),
    # Row 7: targets by method (RFC 9112 §3.2).
    ("row7-get-star", R(b"GET", b"*"), REF(400), b""),
    ("row7-post-star", R(b"POST", b"*"), REF(400), b""),
    ("row7-connect-origin", R(b"CONNECT", b"/x"), REF(400), b""),
    ("row7-get-ip-authority", R(b"GET", b"127.0.0.1:443"), REF(400), b""),
    ("row7-fragment", R(b"GET", b"/a#f"), REF(400), b""),
    ("row7-abs-fragment", R(b"GET", b"http://example.test/a#f"), REF(400), b""),
    ("row7-quote", R(b"GET", b'/a"b'), REF(400), b""),
    ("row7-pct-bad", R(b"GET", b"/a%ZZ"), REF(400), b""),
    ("row7-pct-short", R(b"GET", b"/a%2"), REF(400), b""),
    ("row7-pct-end", R(b"GET", b"/a%"), REF(400), b""),
    ("row7-pct-half", R(b"GET", b"/a%G1"), REF(400), b""),
    ("row7-pct-head", R(b"HEAD", b"/%%41"), REF(400, 1), b""),
    ("pct-ok", R(b"GET", b"/a%2Fb%2f?x=%41&y=?/"), C("GET", b"/a%2Fb%2f?x=%41&y=?/", []), b""),
    ("pchar-all", R(b"GET", b"/AZaz09-._~!$&'()*+,;=:@/?"), C("GET", b"/AZaz09-._~!$&'()*+,;=:@/?", []), b""),
    # Row 8: Host.
    ("row8-no-host", R(host=False), REF(400), b""),
    ("row8-two-hosts", R(fields=[(b"Host", AUTH)]), REF(400), b""),
    ("row8-mismatch", R(host=False, fields=[(b"Host", b"other.test:8443")]), REF(400), b""),
    ("row8-case", R(host=False, fields=[(b"Host", b"EXAMPLE.test:8443")]), REF(400), b""),
    ("row8-no-port", R(host=False, fields=[(b"Host", b"example.test")]), REF(400), b""),
    ("row8-lower-name", R(host=False, fields=[(b"host", b" example.test:8443 ")]), C("GET", b"/", [(b"host", b" example.test:8443 ")], host=False), b""),
    # Row 9-12: framing and list syntax.
    ("row9-cl-te", R(b"POST", b"/", [(b"Content-Length", b"3"), (b"Transfer-Encoding", b"chunked")]), REF(400), b""),
    ("row10-cl-twice-same", R(b"POST", b"/", [(b"Content-Length", b"1"), (b"Content-Length", b"1")]), REF(400), b""),
    ("row10-cl-list", R(b"POST", b"/", [(b"Content-Length", b"1, 1")]), REF(400), b""),
    ("row10-cl-plus", R(b"POST", b"/", [(b"Content-Length", b"+5")]), REF(400), b""),
    ("row10-cl-minus", R(b"POST", b"/", [(b"Content-Length", b"-1")]), REF(400), b""),
    ("row10-cl-hex", R(b"POST", b"/", [(b"Content-Length", b"0x10")]), REF(400), b""),
    ("row10-cl-empty", R(b"POST", b"/", [(b"Content-Length", b"")]), REF(400), b""),
    ("row11-te-gzip", R(b"POST", b"/", [(b"Transfer-Encoding", b"gzip")]), REF(400), b""),
    ("row11-te-chunked-twice", R(b"POST", b"/", [(b"Transfer-Encoding", b"chunked, chunked")]), REF(400), b""),
    ("row11-te-two-lines", R(b"POST", b"/", [(b"Transfer-Encoding", b"chunked"), (b"Transfer-Encoding", b"chunked")]), REF(400), b""),
    ("row11-te-empty", R(b"POST", b"/", [(b"Transfer-Encoding", b"")]), REF(400), b""),
    ("row11-te-params", R(b"POST", b"/", [(b"Transfer-Encoding", b"chunked;q=1")]), REF(400), b""),
    ("row11-te-chunked-gzip", R(b"POST", b"/", [(b"Transfer-Encoding", b"chunked, gzip")]), REF(400), b""),
    ("row12-expect-bad", R(b"GET", b"/", [(b"Expect", b"=")]), REF(400), b""),
    ("row12-expect-params", R(b"GET", b"/", [(b"Expect", b"100-continue;x=1")]), REF(400), b""),
    ("row12-upgrade-bad", R(b"GET", b"/", [(b"Upgrade", b"a/b/c")]), REF(400), b""),
    # Row 13-15: outside the profile.
    ("row13-put", R(b"PUT", b"/"), REF(501), b""),
    ("row13-lower-get", R(b"get", b"/"), REF(501), b""),
    ("row13-options-star", R(b"OPTIONS", b"*"), REF(501), b""),
    ("row13-options-origin", R(b"OPTIONS", b"/"), REF(501), b""),
    ("row13-connect-authority", R(b"CONNECT", b"example.test:443"), REF(501), b""),
    ("row13-delete", R(b"DELETE", b"/x"), REF(501), b""),
    ("row14-absolute", R(b"GET", b"http://example.test:8443/x?y"), REF(501), b""),
    ("row14-absolute-head", R(b"HEAD", b"https://example.test:8443/"), REF(501, 1), b""),
    ("row14-scheme-like-authority", R(b"GET", b"example.test:8443"), REF(501), b""),
    ("row14-absolute-post", R(b"POST", b"http://[::1]:8443/"), REF(501), b""),
    ("row15-te-chunked", R(b"POST", b"/", [(b"Transfer-Encoding", b"chunked")]), REF(501), b""),
    ("row15-te-gzip-chunked", R(b"POST", b"/", [(b"Transfer-Encoding", b"gzip, chunked")]), REF(501), b""),
    ("row15-expect", R(b"POST", b"/", [(b"Expect", b"100-continue")]), REF(501), b""),
    ("row15-upgrade", R(b"GET", b"/", [(b"Upgrade", b"websocket, h2c/1")]), REF(501), b""),
    # Row 16-17: body.
    ("row16-413", R(b"POST", b"/", [(b"Content-Length", b"65537")]), REF(413), b""),
    ("row16-413-huge", R(b"POST", b"/", [(b"Content-Length", b"99999999999999999999999999999999")]), REF(413), b""),
    ("row16-413-head", R(b"HEAD", b"/", [(b"Content-Length", b"70000")]), REF(413, 1), b""),
    ("row17-waits", R(b"POST", b"/", [(b"Content-Length", b"10")], b"abc"), INC, b""),
    ("row17-waits-max", R(b"POST", b"/", [(b"Content-Length", b"0065536")]), INC, b""),
    ("incomplete-head", b"GET / HTTP/1.1\r\nHost: " + AUTH + b"\r\n\r", INC, b""),
    ("empty", b"", INC, b""),
    # Mixed faults: the first failing row decides.
    ("mixed-414-on-long-line", R(b"X" * 100, b"/" + b"a" * 2048), REF(414), b""),
    ("mixed-501-method-big-body", R(b"PUT", b"/", [(b"Content-Length", b"99999")]), REF(501), b""),
    ("mixed-400-line5-of-40", R(b"GET", b"/", [(b"X%d" % i, b"v") for i in range(4)] + [(b"Bad Name", b"v")] + [(b"Y%d" % i, b"v") for i in range(34)]), REF(400), b""),
    ("mixed-431-before-bad-line", R(b"GET", b"/", [(b"X%d" % i, b"v") for i in range(32)] + [(b"Bad Name", b"v")]), REF(431), b""),
    ("mixed-501-version-before-host", R(version=b"HTTP/1.0", host=False), REF(501), b""),
    ("mixed-400-target-before-host", R(b"GET", b"*", host=False), REF(400), b""),
    ("mixed-400-host-before-method", R(b"PUT", b"/", host=False), REF(400), b""),
    ("mixed-400-cl-before-method", R(b"PUT", b"/", [(b"Content-Length", b"x")]), REF(400), b""),
    ("mixed-501-te-before-expect", R(b"POST", b"/", [(b"Expect", b"100-continue"), (b"Transfer-Encoding", b"chunked")]), REF(501), b""),
    ("mixed-400-line-before-414", R(b"GET", b"/" + b"a" * 3000, version=b"HTTP/1.x"), REF(400), b""),
]

RS = response
CL = lambda n: (b"Content-Length", str(n).encode())  # noqa: E731


def RC(status, reason, fields, body=b""):
    return ("complete", status, reason, [(n, v.strip(b" \t")) for n, v in fields], body)


def FAIL(kind):
    return ("failed", kind)


def pem_fields(n):
    return [(b"Date", DATE), (b"Content-Type", b"application/pem-certificate-chain"), CL(n),
            (b"Link", b'<https://example.test:8443/acme/cert/1/1>;rel="alternate"'), (b"Connection", b"close")]


# The whole PEM response is 22,298 bytes: its head (with a five-digit Content-Length) and the chain.
PEM = pem_chain(22298 - len(response(fields=pem_fields(10000))))
PEM_FIELDS = pem_fields(len(PEM))
assert len(response(fields=PEM_FIELDS, body=PEM)) == 22298
# PROFILE's generated maximum is the PEM body's: a chain of exactly 22,298 bytes (conformance
# review N5), besides the whole response of that size above.
PEM_MAX = pem_chain(22298)
PEM_MAX_FIELDS = pem_fields(len(PEM_MAX))
assert len(PEM_MAX) == 22298

# (name, outstanding method, message, expectation, suffix)
RESPONSES = [
    ("200", "GET", RS(fields=[CL(5), (b"Connection", b"close")], body=b"hello"), RC(200, b"OK", [CL(5), (b"Connection", b"close")], b"hello"), b"HTTP/1.1"),
    ("200-binary", "POST", RS(fields=[CL(256)], body=BINARY), RC(200, b"OK", [CL(256)], BINARY), b""),
    ("pem-chain", "POST", RS(fields=PEM_FIELDS, body=PEM), RC(200, b"OK", PEM_FIELDS, PEM), b""),
    ("pem-chain-head", "HEAD", RS(fields=PEM_FIELDS), RC(200, b"OK", PEM_FIELDS), b""),
    ("pem-chain-body-max", "POST", RS(fields=PEM_MAX_FIELDS, body=PEM_MAX), RC(200, b"OK", PEM_MAX_FIELDS, PEM_MAX), b""),
    ("head-ignores-cl", "HEAD", RS(fields=[CL(5)]), RC(200, b"OK", [CL(5)]), b"hello"),
    ("head-no-cl", "HEAD", RS(), RC(200, b"OK", []), b""),
    ("204", "POST", RS(b"204", b"No Content", [(b"Connection", b"close")]), RC(204, b"No Content", [(b"Connection", b"close")]), b"xyz"),
    ("204-then-response", "GET", RS(b"204", b"No Content"), RC(204, b"No Content", []), RS(fields=[CL(0)])),
    ("204-cl", "GET", RS(b"204", b"No Content", [CL(0)]), FAIL("malformed"), b""),
    ("204-te", "GET", RS(b"204", b"No Content", [(b"Transfer-Encoding", b"chunked")]), FAIL("malformed"), b""),
    ("205-cl0", "GET", RS(b"205", b"Reset Content", [CL(0)]), RC(205, b"Reset Content", [CL(0)]), b""),
    ("205-no-cl", "GET", RS(b"205", b"Reset Content"), FAIL("unsupported"), b""),
    ("304", "GET", RS(b"304", b"Not Modified", [CL(99999)]), RC(304, b"Not Modified", [CL(99999)]), b""),
    ("304-then-garbage", "GET", RS(b"304", b"Not Modified"), RC(304, b"Not Modified", []), b"\x00garbage\r\n\r\n"),
    ("head-then-response", "HEAD", RS(fields=[CL(3)]), RC(200, b"OK", [CL(3)]), RS(fields=[CL(0)])),
    ("cl-zero", "GET", RS(fields=[CL(0)]), RC(200, b"OK", [CL(0)]), b"abc"),
    ("empty-reason", "GET", RS(reason=b"", fields=[CL(0)]), RC(200, b"", [CL(0)]), b""),
    ("reason-obs-text", "GET", RS(reason=b"D\xe9j\xe0 \tvu", fields=[CL(0)]), RC(200, b"D\xe9j\xe0 \tvu", [CL(0)]), b""),
    ("404-body", "GET", RS(b"404", b"Not Found", [CL(9)], b"not found"), RC(404, b"Not Found", [CL(9)], b"not found"), b""),
    ("599", "GET", RS(b"599", b"X", [CL(0)]), RC(599, b"X", [CL(0)]), b""),
    ("upgrade-ordinary", "GET", RS(fields=[(b"Upgrade", b"h2c"), (b"Trailer", b"X"), CL(0)]), RC(200, b"OK", [(b"Upgrade", b"h2c"), (b"Trailer", b"X"), CL(0)]), b""),
    ("100", "GET", RS(b"100", b"Continue"), FAIL("unsupported"), b""),
    ("101", "GET", RS(b"101", b"Switching Protocols", [(b"Upgrade", b"websocket")]), FAIL("unsupported"), b""),
    ("199", "GET", RS(b"199", b"X", [CL(0)]), FAIL("unsupported"), b""),
    ("099", "GET", RS(b"099", b"X", [CL(0)]), FAIL("malformed"), b""),
    ("600", "GET", RS(b"600", b"X", [CL(0)]), FAIL("malformed"), b""),
    ("status-2-digits", "GET", RS(b"20", b"OK", [CL(0)]), FAIL("malformed"), b""),
    ("status-4-digits", "GET", RS(b"2000", b"OK", [CL(0)]), FAIL("malformed"), b""),
    ("no-reason-sp", "GET", b"HTTP/1.1 200\r\nContent-Length: 0\r\n\r\n", FAIL("malformed"), b""),
    ("ctl-in-reason", "GET", RS(reason=b"O\x01K", fields=[CL(0)]), FAIL("malformed"), b""),
    ("http10", "GET", RS(fields=[CL(0)], version=b"HTTP/1.0"), FAIL("unsupported"), b""),
    ("bad-version", "GET", RS(fields=[CL(0)], version=b"HTTP/x.1"), FAIL("malformed"), b""),
    ("chunked", "GET", RS(fields=[(b"Transfer-Encoding", b"chunked")]), FAIL("unsupported"), b""),
    ("cl-te", "GET", RS(fields=[CL(3), (b"Transfer-Encoding", b"chunked")]), FAIL("malformed"), b""),
    # Conformance review S4: a valid transfer-coding list is refused as Unsupported whatever its
    # last coding (close-delimited by RFC 9112 §6.3 rule 4: D-H3); only an invalid list, or one
    # with Content-Length, is Malformed.
    ("te-gzip", "GET", RS(fields=[(b"Transfer-Encoding", b"gzip")]), FAIL("unsupported"), b""),
    ("te-chunked-gzip", "GET", RS(fields=[(b"Transfer-Encoding", b"chunked, gzip")]), FAIL("unsupported"), b""),
    ("te-chunked-twice", "GET", RS(fields=[(b"Transfer-Encoding", b"chunked"), (b"Transfer-Encoding", b"chunked")]), FAIL("unsupported"), b""),
    ("te-invalid", "GET", RS(fields=[(b"Transfer-Encoding", b"@")]), FAIL("malformed"), b""),
    ("te-params", "GET", RS(fields=[(b"Transfer-Encoding", b"gzip;q=1")]), FAIL("malformed"), b""),
    ("te-gzip-cl", "GET", RS(fields=[CL(0), (b"Transfer-Encoding", b"gzip")]), FAIL("malformed"), b""),
    ("cl-twice", "GET", RS(fields=[CL(3), CL(3)]), FAIL("malformed"), b""),
    ("cl-list", "GET", RS(fields=[(b"Content-Length", b"3, 3")]), FAIL("malformed"), b""),
    ("cl-not-digits", "GET", RS(fields=[(b"Content-Length", b"abc")]), FAIL("malformed"), b""),
    ("conn-bad", "GET", RS(fields=[CL(0), (b"Connection", b"a b")]), FAIL("malformed"), b""),
    ("obs-fold", "GET", RS(fields=[(b"X", b"a\r\n b"), CL(0)]), FAIL("malformed"), b""),
    ("ws-before-colon", "GET", b"HTTP/1.1 200 OK\r\nContent-Length : 0\r\n\r\n", FAIL("malformed"), b""),
    ("no-cl", "GET", RS(fields=[(b"Connection", b"close")], body=b"abc"), FAIL("unsupported"), b""),
    ("cl-big", "GET", RS(fields=[CL(65537)]), FAIL("too_large"), b""),
    ("cl-huge", "GET", RS(fields=[(b"Content-Length", b"18446744073709551617")]), FAIL("too_large"), b""),
    ("cl-big-head", "HEAD", RS(fields=[CL(65537)]), RC(200, b"OK", [CL(65537)]), b""),
    ("cl-max-waits", "GET", RS(fields=[CL(65536)]), INC, b""),
    ("cut-body", "GET", RS(fields=[CL(5)], body=b"hel"), INC, b""),
    ("cut-head", "GET", b"HTTP/1.1 200 OK\r\nContent-Length: 0\r\n", INC, b""),
    ("too-large-head", "GET", b"HTTP/1.1 200 OK\r\nX: " + b"a" * 8180, FAIL("too_large"), b""),
    ("status-line-long", "GET", RS(reason=b"r" * 600, fields=[CL(0)]), FAIL("too_large"), b""),
    ("33-fields", "GET", RS(fields=[CL(0)] + [(b"X%d" % i, b"v") for i in range(32)]), FAIL("too_large"), b""),
    ("mixed-malformed-before-version", "GET", RS(b"2x0", fields=[CL(0)], version=b"HTTP/1.0"), FAIL("malformed"), b""),
    ("mixed-unsupported-before-fields", "GET", RS(fields=[(b"X", b"a\r\n b")], version=b"HTTP/1.0"), FAIL("unsupported"), b""),
    ("mixed-1xx-before-te", "GET", RS(b"100", b"Continue", [CL(1), (b"Transfer-Encoding", b"chunked")]), FAIL("unsupported"), b""),
    ("mixed-204-cl-before-head-rule", "HEAD", RS(b"204", b"No Content", [CL(0)]), FAIL("malformed"), b""),
]


def req_line(exp, n):
    """The `req` answer that an expectation gives."""
    if exp[0] == "complete":
        _, m, t, fs, body = exp
        return f"complete {n} {m} {hx(t)} {fx(fs)} {hx(body)}"
    if exp[0] == "refused":
        return f"refused {exp[1]} {exp[2]}"
    return exp[0]


def resp_line(exp, n):
    if exp[0] == "complete":
        _, s, r, fs, body = exp
        return f"complete {n} {s} {hx(r)} {fx(fs)} {hx(body)}"
    if exp[0] == "failed":
        return f"failed {exp[1]}"
    return exp[0]


def at_eof(line):
    return "truncated" if line == "incomplete" else line


def resp_at_eof(line):
    return "failed truncated" if line == "incomplete" else line


def request_cases():
    """(label, line, wanted answer) for every request fixture, with and without EOF."""
    out = []
    for name, msg, exp, suffix in REQUESTS:
        want = req_line(exp, len(msg))
        out.append((f"req {name}", f"req {hx(AUTH)} {hx(msg + suffix)}", want))
        out.append((f"req-eof {name}", f"req-eof {hx(AUTH)} {hx(msg + suffix)}", at_eof(want)))
    return out


def response_cases():
    out = []
    for name, method, msg, exp, suffix in RESPONSES:
        want = resp_line(exp, len(msg))
        out.append((f"resp {name}", f"resp {method} {hx(msg + suffix)}", want))
        out.append((f"resp-eof {name}", f"resp-eof {method} {hx(msg + suffix)}", resp_at_eof(want)))
    return out


def main():
    t = Tally("fixtures")
    cases = request_cases() + response_cases()
    got = answers([line for _, line, _ in cases])
    for (label, line, want), g in zip(cases, got):
        t.check(label, want, g, line[:160])
    t.note(f"{len(REQUESTS)} request and {len(RESPONSES)} response fixtures, each with and without EOF; "
           f"ACME JWS body {len(JWS)} bytes (seed {SEED_ACME}), PEM chain response {len(response(fields=PEM_FIELDS, body=PEM))} bytes, body {len(PEM)} (seed {SEED_ACME + 1})")
    t.done()


if __name__ == "__main__":
    main()

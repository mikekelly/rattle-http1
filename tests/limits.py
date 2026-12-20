"""Each limit of PLAN §3 on both sides of its boundary, in both directions where it applies,
and the output capacity (`enc-*` with a reduced capacity, and the server's 500 fallback).

Run: python3 -I tests/limits.py (from the repository root)."""

import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from driver import AUTH, DATE, Tally, answers, fx, hx, request, response, sum_request, trimmed  # noqa: E402
from framing import error_response  # noqa: E402

SEED = 65536  # public seed of the bodies and partitions here


def complete_req(msg, m, target, fields, body=b"", host=True):
    return f"complete {len(msg)} {m} {hx(target)} {fx(trimmed(fields, host))} {hx(body)}"


def complete_resp(msg, status, reason, fields, body=b""):
    return f"complete {len(msg)} {status} {hx(reason)} {fx([(n, v.strip(b' ')) for n, v in fields])} {hx(body)}"


def filler_head(total, method=b"GET", ending=True):
    """A request head of exactly `total` bytes through its CRLF CRLF: Host, then filler fields of
    at most 4,000 bytes each."""
    base = request(method, b"/")
    need = total - len(base)
    fields = []
    while need > 0:
        # Each line costs len(name) + 2 (": ") + len(value) + 2 (CRLF).
        take = min(need, 4000)
        if need - take and need - take < 8:
            take -= 8
        name = b"X-Fill-%d" % len(fields)
        fields.append((name, b"f" * (take - len(name) - 4)))
        need -= take
    msg = request(method, b"/", fields)
    assert len(msg) == total, (len(msg), total)
    return msg, fields


def filler_resp_head(total):
    base = response(fields=[(b"Content-Length", b"0")])
    need = total - len(base)
    fields = [(b"Content-Length", b"0")]
    while need > 0:
        take = min(need, 4000)
        if need - take and need - take < 8:
            take -= 8
        name = b"X-Fill-%d" % len(fields)
        fields.append((name, b"f" * (take - len(name) - 4)))
        need -= take
    msg = response(fields=fields)
    assert len(msg) == total, (len(msg), total)
    return msg, fields


def fill_to(make, base, total):
    """`base`, then filler fields of at most 4,000 bytes a line, so that the head that
    `make(fields)` writes is exactly `total` bytes."""
    fields = list(base)
    need = total - len(make(fields))
    while need > 0:
        take = min(need, 4000)
        if need - take and need - take < 16:
            take -= 16
        name = b"X-Fill-%d" % len(fields)
        fields.append((name, b"f" * (take - len(name) - 4)))
        need -= take
    assert len(make(fields)) == total, (len(make(fields)), total)
    return fields


def main():
    t = Tally("limits")
    a = hx(AUTH)
    rng = random.Random(SEED)
    cases = []

    def add(label, line, want):
        cases.append((label, line, want))

    # Target: 2,048 / 2,049 raw octets (PLAN §3 row 3).
    for n, ok in ((2048, True), (2049, False)):
        target = b"/" + b"b" * (n - 1)
        msg = request(b"GET", target)
        add(f"target {n}", f"req {a} {hx(msg)}", complete_req(msg, "GET", target, []) if ok else "refused 414 0")
    # Percent triplets count raw: a 2,049-octet target of triplets is 414.
    target = b"/" + b"%41" * 682 + b"bb"
    assert len(target) == 2049
    add("target 2049 with triplets", f"req {a} {hx(request(b'GET', target))}", "refused 414 0")
    # Request line: 2,100 / 2,101, a 2,048-byte target with 42/43-byte unsupported methods.
    target = b"/" + b"t" * 2047
    for n, want in ((42, "refused 501 0"), (43, "refused 400 0")):
        method = b"M" * n
        msg = request(method, target)
        assert len(method + b" " + target + b" HTTP/1.1") == 2058 + n
        add(f"request line {2058 + n}", f"req {a} {hx(msg)}", want)
    # Status line: 512 / 513.
    for n, ok in ((512, True), (513, False)):
        reason = b"r" * (n - len(b"HTTP/1.1 200 "))
        msg = response(reason=reason, fields=[(b"Content-Length", b"0")])
        add(f"status line {n}", f"resp GET {hx(msg)}",
            complete_resp(msg, 200, reason, [(b"Content-Length", b"0")]) if ok else "failed too_large")
    # Field line: 4,096 / 4,097 (name, colon and untrimmed value, CRLF excluded), both directions.
    for n, ok in ((4096, True), (4097, False)):
        value = b" " + b"v" * (n - 4) + b" "  # "X:" + value: OWS on both sides counts
        line = b"X:" + value
        assert len(line) == n
        msg = request(b"GET", b"/", [(b"X", value)])
        add(f"request field line {n}", f"req {a} {hx(msg)}",
            complete_req(msg, "GET", b"/", [(b"X", value)]) if ok else "refused 431 0")
        rmsg = response(fields=[(b"X", value), (b"Content-Length", b"0")])
        add(f"response field line {n}", f"resp GET {hx(rmsg)}",
            complete_resp(rmsg, 200, b"OK", [(b"X", value), (b"Content-Length", b"0")]) if ok else "failed too_large")
    # Field count: 32 / 33 physical lines.
    for n, ok in ((32, True), (33, False)):
        fields = [(b"X", b"%d" % i) for i in range(n - 1)]
        msg = request(b"GET", b"/", fields)
        add(f"request fields {n}", f"req {a} {hx(msg)}", complete_req(msg, "GET", b"/", fields) if ok else "refused 431 0")
        rfields = [(b"Content-Length", b"0")] + fields
        rmsg = response(fields=rfields)
        add(f"response fields {n}", f"resp GET {hx(rmsg)}", complete_resp(rmsg, 200, b"OK", rfields) if ok else "failed too_large")
    # Head: 8,192 / 8,193, a head that ends exactly at 8,192, and 8,191 / 8,192 bytes with no end.
    msg, fields = filler_head(8192)
    add("request head ends at 8192", f"req {a} {hx(msg + b'NEXT')}", complete_req(msg, "GET", b"/", fields))
    msg2, fields2 = filler_head(8193)
    add("request head ends at 8193", f"req {a} {hx(msg2)}", "refused 431 0")
    add("request 8191 bytes, no end", f"req {a} {hx(msg[:8191])}", "incomplete")
    add("request 8191 bytes, no end, EOF", f"req-eof {a} {hx(msg[:8191])}", "truncated")
    add("request 8192 bytes, no end", f"req {a} {hx(msg2[:8192])}", "refused 431 0")
    hmsg, hfields = filler_head(8193, method=b"HEAD")
    add("HEAD request head ends at 8193", f"req {a} {hx(hmsg)}", "refused 431 1")
    rmsg, rfields = filler_resp_head(8192)
    add("response head ends at 8192", f"resp GET {hx(rmsg)}", complete_resp(rmsg, 200, b"OK", rfields))
    rmsg2, _ = filler_resp_head(8193)
    add("response head ends at 8193", f"resp GET {hx(rmsg2)}", "failed too_large")
    add("response 8191 bytes, no end", f"resp GET {hx(rmsg[:8191])}", "incomplete")
    add("response 8191 bytes, no end, EOF", f"resp-eof GET {hx(rmsg[:8191])}", "failed truncated")
    add("response 8192 bytes, no end", f"resp GET {hx(rmsg2[:8192])}", "failed too_large")
    # The server engine at the head limit: 8,192 bytes with no end are refused after exactly 8,192.
    add("server 8192 bytes, no end", f"server {a} {hx(DATE)} in={hx(rmsg2[:8100])} in={hx(rmsg2[8100:8192] + b'more')} left",
        f"8100;need 92;fail.refusal-431;write.{len(error_response(431, 0))} {hx(b'more')}")
    # Body: 65,536 / 65,537, both directions.
    body = bytes(rng.randrange(256) for _ in range(65536))
    for n, ok in ((65536, True), (65537, False)):
        fields = [(b"Content-Length", b"%d" % n)]
        msg = request(b"POST", b"/b", fields, body[:n] if ok else b"")
        add(f"request body {n}", f"req {a} {hx(msg)}", complete_req(msg, "POST", b"/b", fields, body) if ok else "refused 413 0")
        rmsg = response(fields=fields, body=body[:n] if ok else b"")
        add(f"response body {n}", f"resp POST {hx(rmsg)}", complete_resp(rmsg, 200, b"OK", fields, body) if ok else "failed too_large")
    msg = request(b"POST", b"/b", [(b"Content-Length", b"65536")], body)
    add("request body 65536, one short", f"req {a} {hx(msg[:-1])}", "incomplete")
    add("request body 65536, one short, EOF", f"req-eof {a} {hx(msg[:-1])}", "truncated")
    # Partitions of the largest body (random cuts; every split of 65 KB is left to framing.py's sizes).
    for k in range(4):
        cuts = sorted(rng.randrange(len(msg) + 1) for _ in range(rng.randrange(1, 9)))
        s = sum_request("POST", b"/b", trimmed([(b"Content-Length", b"65536")]), body)
        add(f"request body 65536, cuts {cuts}", f"cuts server {a} {hx(DATE)} {hx(msg + b'Z')} {','.join(map(str, cuts))}",
            f"D:{len(msg)}:1:{s}")
    # Output capacity: encode with a reduced cap (NoCapacity is checked before sendability).
    health = request(b"GET", b"/health", [(b"Connection", b"close")])
    hf = fx(trimmed([(b"Connection", b"close")]))
    for cap, want in ((len(health), f"ok {hx(health)}"), (len(health) - 1, "err no_capacity"), (0, "err no_capacity")):
        add(f"enc-req cap {cap}", f"enc-req {a} GET {hx(b'/health')} {hf} - {cap}", want)
    add("enc-req unsendable, small cap", f"enc-req {a} GET {hx(b'/health')} {fx(trimmed([]))} - 1", "err no_capacity")
    add("enc-req unsendable, big cap", f"enc-req {a} GET {hx(b'/health')} {fx(trimmed([]))} - 73728", "err not_sendable")
    rf = [(b"Date", DATE), (b"Content-Length", b"65536"), (b"Connection", b"close")]
    big = response(fields=rf, body=body)
    for cap, want in ((len(big), f"ok {hx(big)}"), (len(big) - 1, "err no_capacity")):
        add(f"enc-resp cap {cap}", f"enc-resp GET 200 {hx(b'OK')} {fx(rf)} {hx(body)} {cap}", want)
    head_big = response(fields=rf)
    add("enc-resp HEAD, cap of the head", f"enc-resp HEAD 200 {hx(b'OK')} {fx(rf)} {hx(body)} {len(head_big)}", f"ok {hx(head_big)}")
    add("enc-resp HEAD, one below", f"enc-resp HEAD 200 {hx(b'OK')} {fx(rf)} {hx(body)} {len(head_big) - 1}", "err no_capacity")
    # The server's 500 fallback: a response it cannot encode (here, a head over 8,192 bytes, or
    # no Date) is replaced by E's 500, without content for HEAD.
    _, bigfields = filler_resp_head(8300)
    bad = [(b"Date", DATE), (b"Connection", b"close")] + bigfields[1:] + [(b"Content-Length", b"2")]
    get = request(b"GET", b"/", [(b"Connection", b"close")])
    head = request(b"HEAD", b"/", [(b"Connection", b"close")])
    d = hx(DATE)
    dispatch_get = f"{len(get)};dispatch.GET.2f.{fx(trimmed([(b'Connection', b'close')]))}.-"
    dispatch_head = f"{len(head)};dispatch.HEAD.2f.{fx(trimmed([(b'Connection', b'close')]))}.-"
    add("500 fallback, oversized head", f"server {a} {d} in={hx(get)} respond=200/{hx(b'OK')}/{fx(bad)}/{hx(b'ok')} out",
        f"{dispatch_get} 0;write.{len(error_response(500, 0))} {hx(error_response(500, 0))}")
    add("500 fallback, no Date", f"server {a} {d} in={hx(get)} respond=200/{hx(b'OK')}/{fx([(b'Content-Length', b'2'), (b'Connection', b'close')])}/{hx(b'ok')} out",
        f"{dispatch_get} 0;write.{len(error_response(500, 0))} {hx(error_response(500, 0))}")
    add("500 fallback for HEAD", f"server {a} {d} in={hx(head)} respond=200/{hx(b'OK')}/{fx([(b'Content-Length', b'2'), (b'Connection', b'close')])}/{hx(b'ok')} out",
        f"{dispatch_head} 0;write.{len(error_response(500, 1))} {hx(error_response(500, 1))}")
    add("largest response is queued whole", f"server {a} {d} in={hx(get)} respond=200/{hx(b'OK')}/{fx(rf)}/{hx(body)} w={len(big)} out",
        f"{dispatch_get} 0;write.{len(big)} 0;close -")

    # The production output boundary (conformance review S8): OUTPUT_MAX is 73,728 bytes, the
    # largest head (8,192) and the largest body (65,536). A valid response of exactly that size is
    # queued whole; one byte more (a head of 8,193) is NoCapacity for the encoder, checked before
    # sendability, and the server engine queues its 500 instead.
    OUT = 8192 + 65536
    rmax = fill_to(lambda fs: response(fields=fs), rf, 8192)
    resp_max = response(fields=rmax, body=body)
    assert len(resp_max) == OUT
    rover = fill_to(lambda fs: response(fields=fs), rf, 8193)
    resp_over = response(fields=rover, body=body)
    assert len(resp_over) == OUT + 1
    add("enc-resp 73728 bytes at OUTPUT_MAX", f"enc-resp GET 200 {hx(b'OK')} {fx(rmax)} {hx(body)} {OUT}", f"ok {hx(resp_max)}")
    add("enc-resp 73729 bytes at OUTPUT_MAX", f"enc-resp GET 200 {hx(b'OK')} {fx(rover)} {hx(body)} {OUT}", "err no_capacity")
    add("enc-resp 73729 bytes with room: its head is over 8,192", f"enc-resp GET 200 {hx(b'OK')} {fx(rover)} {hx(body)} {OUT + 1}", "err not_sendable")
    add("server queues a 73728-byte response whole", f"server {a} {d} in={hx(get)} respond=200/{hx(b'OK')}/{fx(rmax)}/{hx(body)} out w={OUT} out",
        f"{dispatch_get} 0;write.{OUT} {hx(resp_max)} 0;close -")
    add("server: a 73729-byte response is the 500", f"server {a} {d} in={hx(get)} respond=200/{hx(b'OK')}/{fx(rover)}/{hx(body)} out",
        f"{dispatch_get} 0;write.{len(error_response(500, 0))} {hx(error_response(500, 0))}")
    # The same for the client's request: Host, Connection: close, Content-Length, filler; the
    # body of 65,536 bytes.
    qbase = [(b"Connection", b"close"), (b"Content-Length", b"65536")]
    qmax = fill_to(lambda fs: request(b"POST", b"/b", fs), qbase, 8192)
    req_max = request(b"POST", b"/b", qmax, body)
    assert len(req_max) == OUT
    qover = fill_to(lambda fs: request(b"POST", b"/b", fs), qbase, 8193)
    assert len(request(b"POST", b"/b", qover, body)) == OUT + 1
    add("enc-req 73728 bytes at OUTPUT_MAX", f"enc-req {a} POST {hx(b'/b')} {fx(trimmed(qmax))} {hx(body)} {OUT}", f"ok {hx(req_max)}")
    add("enc-req 73729 bytes at OUTPUT_MAX", f"enc-req {a} POST {hx(b'/b')} {fx(trimmed(qover))} {hx(body)} {OUT}", "err no_capacity")
    add("enc-req 73729 bytes with room: its head is over 8,192", f"enc-req {a} POST {hx(b'/b')} {fx(trimmed(qover))} {hx(body)} {OUT + 1}", "err not_sendable")
    add("client queues a 73728-byte request whole", f"client {a} submit=POST/{hx(b'/b')}/{fx(trimmed(qmax))}/{hx(body)} out w={OUT} out",
        f"0;write.{OUT} {hx(req_max)} 0 -")
    add("client: a 73729-byte request is unencodable", f"client {a} submit=POST/{hx(b'/b')}/{fx(trimmed(qover))}/{hx(body)} out",
        "0;fail.unencodable;close -")
    # HEAD's GET representation (conformance review B1): at most BODY_MAX bytes, so that its
    # Content-Length is checked exactly although no body is sent.
    body1 = body + b"x"
    for n, cl, want in ((65536, b"65536", "true"), (65537, b"65537", "false"), (65537, b"90000", "false"), (65536, b"65537", "false")):
        hf2 = [(b"Date", DATE), (b"Content-Length", cl), (b"Connection", b"close")]
        add(f"send-resp HEAD, representation {n}, CL {cl.decode()}", f"send-resp HEAD 200 {hx(b'OK')} {fx(hf2)} {hx(body1[:n])}", want)
    hf3 = [(b"Date", DATE), (b"Content-Length", b"65536"), (b"Connection", b"close")]
    add("enc-resp HEAD, representation 65536", f"enc-resp HEAD 200 {hx(b'OK')} {fx(hf3)} {hx(body)} {OUT}", f"ok {hx(response(fields=hf3))}")
    hf4 = [(b"Date", DATE), (b"Content-Length", b"90000"), (b"Connection", b"close")]
    add("enc-resp HEAD, representation 65537, CL 90000", f"enc-resp HEAD 200 {hx(b'OK')} {fx(hf4)} {hx(body1)} {OUT}", "err not_sendable")
    head_req = request(b"HEAD", b"/", [(b"Connection", b"close")])
    add("server HEAD: representation 65537 is the 500", f"server {a} {d} in={hx(head_req)} respond=200/{hx(b'OK')}/{fx(hf4)}/{hx(body1)} out",
        f"{dispatch_head} 0;write.{len(error_response(500, 1))} {hx(error_response(500, 1))}")

    got = answers([line for _, line, _ in cases])
    for (label, line, want), g in zip(cases, got):
        if want != g and (len(want) > 400 or len(g) > 400):
            i = next((k for k, (x, y) in enumerate(zip(want, g)) if x != y), min(len(want), len(g)))
            t.check(label, want[max(0, i - 40):i + 80], g[max(0, i - 40):i + 80], f"first difference at character {i}")
        else:
            t.check(label, want, g, line[:160])
    t.note(f"seed {SEED} for the 65,536-byte body and its partitions")
    t.done()


if __name__ == "__main__":
    main()

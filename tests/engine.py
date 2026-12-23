"""The I3 engines' transition tables (PLAN §5), event by event: partial acknowledgements,
k > n (Misuse), repeated and out-of-phase events, terminal absorption, the 500 fallback, early
responses, client bytes before submit, EOF in each phase, and `open`'s refusals. Each wanted
answer is written here from the tables. Where PLAN §5's table is silent (an acknowledgement or
w=0 that leaves bytes queued), the wanted answer is the twin's (specs/Engine.antt `drained`,
`client_written`): the step re-announces `Write` of what is left.

Run: python3 -I tests/engine.py (from the repository root)."""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from driver import AUTH, DATE, Tally, answers, fx, hx, request, response, trimmed, unhx  # noqa: E402
from framing import error_response  # noqa: E402


def main():
    t = Tally("engine")
    a, d = hx(AUTH), hx(DATE)
    S = f"server {a} {d}"
    G = request(b"GET", b"/health", [(b"Connection", b"close")])
    HG = request(b"HEAD", b"/health", [(b"Connection", b"close")])
    disp = f"{len(G)};dispatch.GET.{hx(b'/health')}.{fx(trimmed([(b'Connection', b'close')]))}.-"
    hdisp = f"{len(HG)};dispatch.HEAD.{hx(b'/health')}.{fx(trimmed([(b'Connection', b'close')]))}.-"
    rf = [(b"Date", DATE), (b"Content-Length", b"2"), (b"Connection", b"close")]
    R = f"respond=200/{hx(b'OK')}/{fx(rf)}/{hx(b'ok')}"
    RB = response(fields=rf, body=b"ok")
    N = len(RB)
    E400, E400H = error_response(400, 0), error_response(400, 1)
    BAD = b"GET / HTTP/1.1\r\n\r\n"  # no Host: 400
    POST = request(b"POST", b"/p", [(b"Content-Length", b"4")], b"abcd")
    cases = [
        # Server, Read: w=0 ignored, w>0 misuse; then Failed absorbs.
        ("server Read: w=0, w=1, then absorbed", f"{S} w=0 w=1 eof in={hx(G)} {R} w=1 left",
         f"0 0;fail.misuse;close 0 0 0 0 {hx(G)}"),
        ("server Read []: eof closes; Closed absorbs", f"{S} eof in={hx(G)} {R} w=1 eof",
         "0;close 0 0 0 0"),
        ("server Read h: eof is truncated", f"{S} in=474554 eof w=1", "3;need 0;fail.broken-truncated;close 0"),
        ("server Read: respond out of phase is ignored", f"{S} in=474554 {R} w=1",
         "3;need 0 0;fail.misuse;close"),
        ("server empty chunks and a split head", f"{S} in=- in={hx(G[:5])} in=- in={hx(G[5:])}",
         f"0;need 5;need 0;need {disp.replace(str(len(G)), str(len(G) - 5), 1)}"),
        ("server Body: eof is truncated", f"{S} in={hx(POST[:-1])} eof", f"{len(POST) - 1};need 0;fail.broken-truncated;close"),
        ("server Body: w=1 is misuse", f"{S} in={hx(POST[:-1])} w=1 in=64", f"{len(POST) - 1};need 0;fail.misuse;close 0"),
        ("server Dispatched: w=1 is misuse", f"{S} in={hx(G)} w=1 out", f"{disp} 0;fail.misuse;close -"),
        # Server, the happy path with partial acknowledgements, then Closed absorbs.
        ("server partial acknowledgements", f"{S} in={hx(G)} {R} out w=10 out w={N - 10} out w=1 in=41 eof {R}",
         f"{disp} 0;write.{N} {hx(RB)} 0;write.{N - 10} {hx(RB[10:])} 0;close - 0 0 0 0"),
        ("server Responding: k > n is misuse, queue discarded", f"{S} in={hx(G)} {R} w={N + 1} out eof",
         f"{disp} 0;write.{N} 0;fail.misuse;close - 0"),
        ("server Responding: k = n closes at once", f"{S} in={hx(G)} {R} w={N}", f"{disp} 0;write.{N} 0;close"),
        ("server half-close: eof in Dispatched, the response is still sent", f"{S} in={hx(G)} eof {R} {R} in=41 eof w=0",
         f"{disp} 0 0;write.{N} 0 0 0 0;write.{N}"),
        ("server one response only", f"{S} in={hx(G)} {R} {R} out", f"{disp} 0;write.{N} 0 {hx(RB)}"),
        ("server HEAD: the GET response's head", f"{S} in={hx(HG)} {R} out",
         f"{hdisp} 0;write.{N - 2} {hx(RB[:-2])}"),
        # Server, a refusal: partial acknowledgements and k > |q| in Failed.
        ("server refusal, partial acks", f"{S} in={hx(BAD)} out w=5 out w={len(E400)} w=3 {R} eof in=41",
         f"{len(BAD)};fail.refusal-400;write.{len(E400)} {hx(E400)} 0;write.{len(E400) - 5} {hx(E400[5:])} 0;close 0 0 0 0"),
        ("server refusal of HEAD: no content", f"{S} in={hx(b'HEAD / HTTP/1.1' + bytes([13, 10, 13, 10]))} out",
         f"19;fail.refusal-400;write.{len(E400H)} {hx(E400H)}"),
        ("server refusal keeps the suffix", f"{S} in={hx(BAD + b'NEXT')} left",
         f"{len(BAD)};fail.refusal-400;write.{len(E400)} {hx(b'NEXT')}"),
        ("server refusal, w=0", f"{S} in={hx(BAD)} w=0 w={len(E400)}", f"{len(BAD)};fail.refusal-400;write.{len(E400)} 0;write.{len(E400)} 0;close"),
        # Server: the 500 fallback (also in limits.py).
        ("server 500 fallback", f"{S} in={hx(G)} respond=200/{hx(b'OK')}/-/- out",
         f"{disp} 0;write.{len(error_response(500, 0))} {hx(error_response(500, 0))}"),
        ("server 500 fallback for HEAD", f"{S} in={hx(HG)} respond=304/{hx(b'Not Modified')}/{fx(rf[:1] + rf[2:])}/- out",
         f"{hdisp} 0;write.{len(error_response(500, 1))} {hx(error_response(500, 1))}"),
        # Server open.
        ("server open: upper-case authority", f"server {hx(b'Example.test:8443')} {d} eof", "unopened"),
        ("server open: no port", f"server {hx(b'example.test')} {d} eof", "unopened"),
        ("server open: six port digits", f"server {hx(b'example.test:844300')} {d} eof", "unopened"),
        ("server open: date shape", f"server {a} {hx(b'yesterday')} eof", "unopened"),
        ("server open: day and month names", f"server {a} {hx(b'Foo, 20 Xxx 2026 16:00:00 GMT')} eof", "unopened"),
        ("server open: lower-case day", f"server {a} {hx(b'sun, 20 Dec 2026 16:00:00 GMT')} eof", "unopened"),
        ("server open: another valid date", f"server {a} {hx(b'Thu, 31 Dec 2026 23:59:59 GMT')} eof", "0;close"),
        ("server open: 253-byte host", f"server {hx(b'h' * 253 + b':1')} {d} eof", "0;close"),
        ("server open: 254-byte host", f"server {hx(b'h' * 254 + b':1')} {d} eof", "unopened"),
        ("server open: date one byte short", f"server {a} {hx(DATE[:-1])} eof", "unopened"),
        ("server open: shortest authority", f"server {hx(b'a:1')} {d} eof", "0;close"),
        # Server::phase, a projection of the state, in every phase.
        ("server phase through an exchange",
         f"{S} phase in={hx(G[:5])} phase in={hx(G[5:])} phase {R} phase w=10 phase w={N - 10} phase",
         f"read 5;need read {disp.replace(str(len(G)), str(len(G) - 5), 1)} dispatched 0;write.{N} responding "
         f"0;write.{N - 10} responding 0;close closed"),
        ("server phase: body, then failed", f"{S} in={hx(POST[:-1])} phase eof phase",
         f"{len(POST) - 1};need body 0;fail.broken-truncated;close failed"),
        ("server phase: refused", f"{S} in={hx(BAD)} phase", f"{len(BAD)};fail.refusal-400;write.{len(E400)} failed"),
        ("server phase: closed without a request", f"{S} eof phase", "0;close closed"),
    ]
    Q = request(b"GET", b"/", [(b"Connection", b"close")])
    QH = request(b"HEAD", b"/", [(b"Connection", b"close")])
    C = f"client {a}"
    SUB = f"submit=GET/2f/{fx(trimmed([(b'Connection', b'close')]))}/-"
    SUBH = f"submit=HEAD/2f/{fx(trimmed([(b'Connection', b'close')]))}/-"
    OK = response(fields=[(b"Content-Length", b"5")], body=b"hello")
    deliver = f"{len(OK)};deliver.200.4f4b.{fx([(b'Content-Length', b'5')])}.{hx(b'hello')};close"
    cases += [
        ("client Idle: empty input, w=0, eof, then Closed absorbs", f"{C} in=- w=0 eof {SUB} out", "0 0 0;close 0 -"),
        ("client bytes before submit", f"{C} raw={hx(OK)} {SUB} out", "0;fail.broken-malformed;close 0 -"),
        ("client Idle: w=1 is misuse", f"{C} w=1 {SUB}", "0;fail.misuse;close 0"),
        ("client submit queues exactly the request", f"{C} {SUB} out", f"0;write.{len(Q)} {hx(Q)}"),
        ("client partial acknowledgements, then k > |q|", f"{C} {SUB} w=5 out w={len(Q) - 5} out w=1 out",
         f"0;write.{len(Q)} 0;write.{len(Q) - 5} {hx(Q[5:])} 0 - 0;fail.misuse;close -"),
        ("client k > n at once", f"{C} {SUB} w={len(Q) + 1} out in={hx(OK)}", f"0;write.{len(Q)} 0;fail.misuse;close - 0"),
        ("client one outstanding request", f"{C} {SUB} {SUBH} out", f"0;write.{len(Q)} 0 {hx(Q)}"),
        ("client early response: before the request is written", f"{C} {SUB} in={hx(OK)} out w=1",
         f"0;write.{len(Q)} {deliver} - 0"),
        ("client response after the request is written", f"{C} {SUB} w={len(Q)} in={hx(OK)}", f"0;write.{len(Q)} 0 {deliver}"),
        ("client EOF in Read", f"{C} {SUB} eof out", f"0;write.{len(Q)} 0;fail.broken-truncated;close -"),
        ("client EOF in Read, some head", f"{C} {SUB} in={hx(OK[:7])} eof", f"0;write.{len(Q)} 7;need 0;fail.broken-truncated;close"),
        ("client EOF in Body", f"{C} {SUB} in={hx(OK[:-1])} eof", f"0;write.{len(Q)} {len(OK) - 1};need 0;fail.broken-truncated;close"),
        ("client Done absorbs", f"{C} {SUB} in={hx(OK)} eof in=41 w=1 {SUB} out",
         f"0;write.{len(Q)} {deliver} 0 0 0 0 -"),
        ("client failure discards the queue", f"{C} {SUB} in={hx(response(b'100', b'Continue'))} out eof w=1",
         f"0;write.{len(Q)} {len(response(b'100', b'Continue'))};fail.broken-unsupported;close - 0 0"),
        ("client unencodable: no Connection: close", f"{C} submit=GET/2f/{fx(trimmed([]))}/- out in={hx(OK)}",
         "0;fail.unencodable;close - 0"),
        ("client unencodable: Host not the authority", f"{C} submit=GET/2f/{fx([(b'Host', b'other.test:1'), (b'Connection', b'close')])}/-",
         "0;fail.unencodable;close"),
        ("client HEAD: complete at the head", f"{C} {SUBH} in={hx(OK)} left",
         f"0;write.{len(QH)} {len(OK) - 5};deliver.200.4f4b.{fx([(b'Content-Length', b'5')])}.-;close {hx(b'hello')}"),
        ("client Closed absorbs eof", f"{C} eof eof w=1 in=41", "0;close 0 0 0"),
        ("client open: upper case", f"client {hx(b'Example.test:8443')} eof", "unopened"),
        ("client open: no port", f"client {hx(b'example.test')} eof", "unopened"),
        ("client open: 253-byte host", f"client {hx(b'h' * 253 + b':443')} eof", "0;close"),
        ("client open: 254-byte host", f"client {hx(b'h' * 254 + b':443')} eof", "unopened"),
        # Client::phase, a projection of the state, in every phase.
        ("client phase through an exchange",
         f"{C} phase {SUB} phase in={hx(OK[:7])} phase in={hx(OK[7:-1])} phase in={hx(OK[-1:])} phase",
         f"idle 0;write.{len(Q)} read 7;need read {len(OK) - 8};need body "
         f"1;deliver.200.4f4b.{fx([(b'Content-Length', b'5')])}.{hx(b'hello')};close done"),
        ("client phase: failed", f"{C} {SUB} eof phase", f"0;write.{len(Q)} 0;fail.broken-truncated;close failed"),
        ("client phase: closed", f"{C} eof phase", "0;close closed"),
    ]
    # A full feed is the comparison run for an adapter that stops on the
    # decisive Input. Keep a piece of a second message in that chunk, then
    # offer the rest in separate chunks, with an empty chunk and EOF too.
    # "left" includes both parts, in order, even while the server writes.
    cases += [
        ("server dispatch keeps the split second request through response completion",
         f"{S} in={hx(G + HG[:5])} left in=- in={hx(HG[5:9])} eof {R} w=5 in={hx(HG[9:])} w={N - 5} left phase",
         f"{disp} {hx(HG[:5])} 0 0 0 0;write.{N} 0;write.{N - 5} 0 0;close {hx(HG)} closed"),
        ("server refusal keeps the split second request while draining its error",
         f"{S} in={hx(BAD + G[:2])} left in={hx(G[2:])} eof w={len(E400)} left phase",
         f"{len(BAD)};fail.refusal-400;write.{len(E400)} {hx(G[:2])} 0 0 0;close {hx(G)} failed"),
        ("server EOF decides before later input",
         f"{S} in={hx(G[:-1])} eof in={hx(G[-1:] + HG)} left phase",
         f"{len(G) - 1};need 0;fail.broken-truncated;close 0 {hx(G[-1:] + HG)} failed"),
        ("client delivery keeps the split second response after a drained request",
         f"{C} {SUB} w={len(Q)} in={hx(OK + RB[:3])} left in=- in={hx(RB[3:])} eof left phase",
         f"0;write.{len(Q)} 0 {deliver} {hx(RB[:3])} 0 0 0 {hx(RB)} done"),
        ("client early delivery discards only the request queue",
         f"{C} {SUB} w=5 in={hx(OK + RB[:3])} out in={hx(RB[3:])} left phase",
         f"0;write.{len(Q)} 0;write.{len(Q) - 5} {deliver} - 0 {hx(RB)} done"),
        ("client HEAD keeps the representation followed by later responses",
         f"{C} {SUBH} w={len(QH)} in={hx(OK)} in={hx(RB)} left phase",
         f"0;write.{len(QH)} 0 {len(OK) - 5};deliver.200.4f4b.{fx([(b'Content-Length', b'5')])}.-;close "
         f"0 {hx(b'hello' + RB)} done"),
        ("client failure keeps both parts of the unconsumed suffix",
         f"{C} {SUB} in={hx(response(b'100', b'Continue') + OK[:4])} left in={hx(OK[4:])} left phase",
         f"0;write.{len(Q)} {len(response(b'100', b'Continue'))};fail.broken-unsupported;close "
         f"{hx(OK[:4])} 0 {hx(OK)} failed"),
        ("client EOF decides before later input",
         f"{C} {SUB} in={hx(OK[:-1])} eof in={hx(OK[-1:] + RB)} left phase",
         f"0;write.{len(Q)} {len(OK) - 1};need 0;fail.broken-truncated;close 0 {hx(OK[-1:] + RB)} failed"),
    ]
    got = answers([line for _, line, _ in cases])
    for (label, line, want), g in zip(cases, got):
        t.check(label, want, g, line[:200])
    # Exercise both directions of stream-exchange. Pass the actual bytes
    # from each engine's output to the other, checking them independently.
    # The driver starts a fresh engine per line, so replay the client submit.
    for method, expected_request, dispatch, expected_reply, body in [
        ("GET", G, disp, RB, b"ok"),
        ("HEAD", HG, hdisp, RB[:-2], b""),
    ]:
        sub = f"submit={method}/{hx(b'/health')}/{fx(trimmed([(b'Connection', b'close')]))}/-"
        n, m = len(expected_request), len(expected_reply)
        start = f"{C} {sub}"
        sent = answers([f"{start} out"])[0]
        if not t.check(f"{method} submitted bytes", f"0;write.{n} {hx(expected_request)}", sent):
            continue
        req = unhx(sent.split()[1])
        line = f"{S} in={hx(req[:-1])} in={hx(req[-1:])} left {R} out w=5 out w={m - 5} phase"
        server = answers([line])[0]
        want = (f"{n - 1};need 1;{dispatch.split(';', 1)[1]} - 0;write.{m} {hx(expected_reply)} "
                f"0;write.{m - 5} {hx(expected_reply[5:])} 0;close closed")
        if not t.check(f"{method} dispatch and complete response", want, server):
            continue
        reply = unhx(server.split()[4])[:5] + unhx(server.split()[6])
        line = f"{start} w=5 in={hx(reply[:5])} w={n - 5} in={hx(reply[5:])} left phase"
        want = (f"0;write.{n} 0;write.{n - 5} 5;need 0 "
                f"{m - 5};deliver.200.4f4b.{fx(rf)}.{hx(body)};close - done")
        t.check(f"{method} associated delivery", want, answers([line])[0])
    t.done()


if __name__ == "__main__":
    main()

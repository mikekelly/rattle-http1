"""Framing against the fixture table: every two-way split of every fixture, every three-way
split of the small ones (a stride for the large ones), random partitions with empty fragments,
EOF at every position, concatenated messages with their untouched suffix, and a truncated body
at real EOF apart from concatenation.

Each run's summary (src/main.rt, "Partitions") is compared with the one wanted from the
fixture's hand-written expectation, so a split is checked against the one-Input result, and the
one-Input result against the expectation.

Run: python3 -I tests/framing.py (from the repository root)."""

import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from driver import (AUTH, DATE, Tally, answers, fx, hx, parse_fields, request, response,  # noqa: E402
                    sum_request, sum_response, trimmed, unhx)
from fixtures import REQUESTS, RESPONSES  # noqa: E402

SEED = 20261220  # public seed of the random partitions
PARTITIONS = 12  # random partitions per fixture
EVENT_PARTITIONS = 6  # random partitions per small fixture, through the full event answers
SMALL = 200  # every three-way split up to this length; above, a stride giving about 50 positions

REASONS = {400: b"Bad Request", 413: b"Content Too Large", 414: b"URI Too Long",
           431: b"Request Header Fields Too Large", 501: b"Not Implemented", 500: b"Internal Server Error"}
LETTER = {"malformed": "m", "too_large": "l", "unsupported": "u", "truncated": "t"}


def error_response(code, head):
    """E's own response (PLAN §4), written here from the plan."""
    body = REASONS[code] + b"\n"
    out = (b"HTTP/1.1 %d " % code + REASONS[code] + b"\r\nDate: " + DATE + b"\r\nContent-Type: text/plain\r\n"
           + b"Content-Length: %d\r\nConnection: close\r\n\r\n" % len(body))
    return out if head else out + body


def head_end(msg):
    """Where the head ends (the first CRLF CRLF, within 8,192 bytes), or 8,192 when there is none
    and the bytes reach it."""
    i = msg.find(b"\r\n\r\n")
    if 0 <= i and i + 4 <= 8192:
        return i + 4
    return 8192


def server_want(msg, exp, total):
    """The one-Input summary, and the decision point d (None if never decided)."""
    if exp[0] == "complete":
        _, m, t, fs, body = exp
        d = len(msg)
        return f"D:{d}:{total - d}:{sum_request(m, t, fs, body)}", d, f"c{d}/{sum_request(m, t, fs, body)}"
    if exp[0] == "refused":
        _, code, h = exp
        d = head_end(msg)
        return f"F{code}W{len(error_response(code, h))}:{d}:{total - d}:0", d, f"r{code}{h}"
    return f":{total}:0:0", None, None


def client_want(msg, exp, total):
    if exp[0] == "complete":
        _, s, r, fs, body = exp
        d = len(msg)
        return f"RC:{d}:{total - d}:{sum_response(s, r, fs, body)}", d, f"c{d}/{sum_response(s, r, fs, body)}"
    if exp[0] == "failed":
        d = head_end(msg)
        return f"F{LETTER[exp[1]]}C:{d}:{total - d}:0", d, f"f{LETTER[exp[1]]}"
    return f":{total}:0:0", None, None


def prefix_want(server, i, d, whole, outcome):
    """EOF after the prefix of length i: before the decision point, truncated; after it, the
    decided run unchanged (EOF is ignored once decided)."""
    if d is None or i < d:
        if server:
            return ("C:0:0:0|t" if i == 0 else f"FtC:{i}:0:0|t")
        return f"FtC:{i}:0:0|ft"
    kinds, consumed, _, s = whole.split(":")
    return f"{kinds}:{consumed}:{i - int(consumed)}:{s}|{outcome}"


CODE_LETTER = {"refusal": None, "broken-malformed": "m", "broken-too_large": "l", "broken-unsupported": "u",
               "broken-truncated": "t", "misuse": "x", "unencodable": "e"}


def summary_of_step(word, left):
    """The summary that a step's full answer (and the kept rest) gives: the driver's `server` and
    `client` answers, reduced in Python to check the driver's own summaries."""
    parts = word.split(";")
    kinds, s = "", 0
    for a in parts[1:]:
        f = a.split(".")
        if f[0] == "need":
            continue
        if f[0] == "write":
            kinds += "W" + f[1]
        elif f[0] == "dispatch":
            kinds += "D"
            s = sum_request(f[1], unhx(f[2]), parse_fields(f[3]), unhx(f[4]))
        elif f[0] == "deliver":
            kinds += "R"
            s = sum_response(int(f[1]), unhx(f[2]), parse_fields(f[3]), unhx(f[4]))
        elif f[0] == "close":
            kinds += "C"
        elif f[0] == "fail":
            kinds += "F" + (f[1].split("-")[1] if f[1].startswith("refusal-") else CODE_LETTER[f[1]])
    return f"{kinds}:{parts[0]}:{len(unhx(left))}:{s}"


def fixtures():
    """(label, server?, role words, message with suffix, its message length, expectation)."""
    out = []
    for name, msg, exp, suffix in REQUESTS:
        out.append((name, True, f"server {hx(AUTH)} {hx(DATE)}", msg, msg + suffix, exp))
    for name, method, msg, exp, suffix in RESPONSES:
        out.append((name, False, f"client {hx(AUTH)} {method}", msg, msg + suffix, exp))
    return out


def stride(n):
    return 1 if n <= SMALL else max(1, n // 50)


def positions(n, s):
    return [i for i in range(n + 1) if i % s == 0 or i == n]


def main():
    t = Tally("framing")
    rng = random.Random(SEED)
    lines, wants, labels = [], [], []
    counts = {"two-way": 0, "three-way": 0, "random": 0, "eof": 0, "events": 0}
    for name, server, role, msg, full, exp in fixtures():
        n = len(full)
        whole, d, outcome = (server_want if server else client_want)(msg, exp, n)
        # The one-Input run in full (`server`/`client`), reduced to its summary here.
        if server:
            lines.append(f"{role} in={hx(full)} left")
        else:
            m = role.split(" ")[2]
            lines.append(f"client {hx(AUTH)} submit={m}/2f/{fx(trimmed([(b'Connection', b'close')]))}/- in={hx(full)} left")
        wants.append(("one-Input", whole))
        labels.append(f"one-Input {name}")
        # Random partitions of the small ones through the full `server`/`client` answers: before
        # the decision each step consumes its whole chunk with one NeedInput (PLAN §5, input
        # ownership); one step decides; every later step consumes nothing and acts not at all.
        if n <= SMALL:
            for _ in range(EVENT_PARTITIONS):
                cuts = sorted(rng.randrange(n + 1) for _ in range(rng.randrange(1, 6)))
                chunks = [full[x:y] for x, y in zip([0] + cuts, cuts + [n])]
                ev = " ".join(f"in={hx(c)}" for c in chunks)
                if server:
                    lines.append(f"{role} {ev} left")
                else:
                    m = role.split(" ")[2]
                    lines.append(f"client {hx(AUTH)} submit={m}/2f/{fx(trimmed([(b'Connection', b'close')]))}/- {ev} left")
                wants.append(("events", whole, [len(c) for c in chunks], server))
                labels.append(f"events {name} {cuts}")
                counts["events"] += 1
        # Every two-way split.
        lines.append(f"splits {role} {hx(full)}")
        wants.append(" ".join([whole] * (n + 1)))
        labels.append(f"splits {name}")
        counts["two-way"] += n + 1
        # Three-way splits.
        s = stride(n)
        pos = positions(n, s)
        k = sum(1 for i in pos for j in pos if i <= j)
        lines.append(f"splits3 {role} {s} {hx(full)}")
        wants.append(" ".join([whole] * k))
        labels.append(f"splits3 {name} (stride {s})")
        counts["three-way"] += k
        # Random partitions, empty fragments allowed.
        for _ in range(PARTITIONS):
            cuts = sorted(rng.randrange(n + 1) for _ in range(rng.randrange(1, 9)))
            lines.append(f"cuts {role} {hx(full)} {','.join(map(str, cuts))}")
            wants.append(whole)
            labels.append(f"cuts {name} {cuts}")
            counts["random"] += 1
        # EOF at every position.
        lines.append(f"prefixes {role} {hx(full)}")
        wants.append(" ".join(prefix_want(server, i, d, whole, outcome) for i in range(n + 1)))
        labels.append(f"prefixes {name}")
        counts["eof"] += n + 1
    got = answers(lines)
    for label, line, want, g in zip(labels, lines, wants, got):
        if isinstance(want, tuple) and want[0] == "events":
            _, whole, sizes, server = want
            w = g.split(" ")
            steps, left = (w[:-1] if server else w[1:-1]), w[-1]
            acts, total, decided, ok = [], 0, False, len(steps) == len(sizes)
            for step, size in zip(steps, sizes):
                p = step.split(";")
                total += int(p[0])
                if decided:
                    ok = ok and p == ["0"]
                elif p[1:] == ["need"]:
                    ok = ok and int(p[0]) == size
                else:
                    decided = True
                    acts += [a for a in p[1:] if a != "need"]
            got_summary = summary_of_step(";".join([str(total)] + acts), left)
            t.check(label, (True, whole), (ok, got_summary), f"{line[:120]} -> {g[:200]}")
            continue
        if isinstance(want, tuple):
            w = g.split(" ")
            t.check(label, want[1], summary_of_step(w[-2], w[-1]), "the full answer reduced to a summary")
            continue
        if want != g:
            ws, gs = want.split(" "), g.split(" ")
            first = next((i for i, (a, b) in enumerate(zip(ws, gs)) if a != b), min(len(ws), len(gs)))
            t.check(label, " ".join(ws[first:first + 3]), " ".join(gs[first:first + 3]),
                    f"first difference at word {first} of {len(ws)} wanted, {len(gs)} given")
        else:
            t.check(label, want, g)
    t.note(f"two-way splits {counts['two-way']}, three-way splits {counts['three-way']} (stride 1 up to "
           f"{SMALL} bytes, else about 50 positions), random partitions {counts['random']} (seed {SEED}, "
           f"1-8 cuts, empty fragments allowed), EOF positions {counts['eof']}, random partitions through the "
           f"full event answers {counts['events']} (same seed, 1-5 cuts)")
    concatenation(t)
    t.done()


def concatenation(t):
    """Concatenated messages, with the consumed length and the untouched suffix stated here; and
    a truncated body at real EOF apart from a body completed by the next message's bytes."""
    a, d = hx(AUTH), hx(DATE)
    get = request(b"GET", b"/health", [(b"Connection", b"close")])
    post = request(b"POST", b"/p", [(b"Content-Length", b"4")], b"abcd")
    ok = response(fields=[(b"Content-Length", b"5")], body=b"hello")
    n204 = response(b"204", b"No Content")
    n304 = response(b"304", b"Not Modified", [(b"Content-Length", b"7")])
    hd = response(fields=[(b"Content-Length", b"5")])
    sub = lambda m: f"submit={m}/2f/{fx([(b'Host', AUTH), (b'Connection', b'close')])}/-"  # noqa: E731
    cases = [
        # (label, line, wanted answer)
        ("get+get", f"server {a} {d} in={hx(get + get)} left",
         f"{len(get)};dispatch.GET.{hx(b'/health')}.{fx(trimmed([(b'Connection', b'close')]))}.- {hx(get)}"),
        ("post+get", f"server {a} {d} in={hx(post + get)} left",
         f"{len(post)};dispatch.POST.2f70.{fx(trimmed([(b'Content-Length', b'4')]))}.{hx(b'abcd')} {hx(get)}"),
        ("post+garbage", f"server {a} {d} in={hx(post + b'\x00\xff')} left",
         f"{len(post)};dispatch.POST.2f70.{fx(trimmed([(b'Content-Length', b'4')]))}.{hx(b'abcd')} 00ff"),
        ("get+get, then more input ignored", f"server {a} {d} in={hx(get + get)} in=41 left",
         f"{len(get)};dispatch.GET.{hx(b'/health')}.{fx(trimmed([(b'Connection', b'close')]))}.- 0 {hx(get + b'A')}"),
        ("200+200", f"client {a} {sub('GET')} in={hx(ok + ok)} left",
         f"0;write.{len(request(b'GET', b'/', [(b'Connection', b'close')]))} {len(ok)};deliver.200.4f4b.{fx([(b'Content-Length', b'5')])}.{hx(b'hello')};close {hx(ok)}"),
        ("204+200", f"client {a} {sub('GET')} in={hx(n204 + ok)} left",
         f"0;write.{len(request(b'GET', b'/', [(b'Connection', b'close')]))} {len(n204)};deliver.204.{hx(b'No Content')}.-.-;close {hx(ok)}"),
        ("304+garbage", f"client {a} {sub('GET')} in={hx(n304 + b'junk')} left",
         f"0;write.{len(request(b'GET', b'/', [(b'Connection', b'close')]))} {len(n304)};deliver.304.{hx(b'Not Modified')}.{fx([(b'Content-Length', b'7')])}.-;close {hx(b'junk')}"),
        ("HEAD 200 (CL 5) + 200", f"client {a} {sub('HEAD')} in={hx(hd + ok)} left",
         f"0;write.{len(request(b'HEAD', b'/', [(b'Connection', b'close')]))} {len(hd)};deliver.200.4f4b.{fx([(b'Content-Length', b'5')])}.-;close {hx(ok)}"),
        ("HEAD 200 + garbage", f"client {a} {sub('HEAD')} in={hx(hd + b'hello')} left",
         f"0;write.{len(request(b'HEAD', b'/', [(b'Connection', b'close')]))} {len(hd)};deliver.200.4f4b.{fx([(b'Content-Length', b'5')])}.-;close {hx(b'hello')}"),
        # A declared body completed by the bytes that follow it is complete (PLAN §3, Astra §9).
        ("body completed by the next message", f"resp GET {hx(ok[:-2] + ok)}",
         f"complete {len(ok)} 200 4f4b {fx([(b'Content-Length', b'5')])} {hx(b'hel' + ok[:2])}"),
        # A truncated body at real EOF.
        ("truncated body at EOF (parse)", f"resp-eof GET {hx(ok[:-2])}", "failed truncated"),
        ("truncated body at EOF (client)", f"client {a} {sub('GET')} in={hx(ok[:-2])} eof",
         f"0;write.{len(request(b'GET', b'/', [(b'Connection', b'close')]))} {len(ok) - 2};need 0;fail.broken-truncated;close"),
        ("truncated body at EOF (request)", f"req-eof {a} {hx(post[:-1])}", "truncated"),
        ("truncated body at EOF (server)", f"server {a} {d} in={hx(post[:-1])} eof",
         f"{len(post) - 1};need 0;fail.broken-truncated;close"),
    ]
    got = answers([line for _, line, _ in cases])
    for (label, line, want), g in zip(cases, got):
        t.check(f"concatenation {label}", want, g, line[:160])


if __name__ == "__main__":
    main()

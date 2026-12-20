"""RFC 9110 §7.6.1: the connection-specific fields of a message kept apart from its end-to-end
ones (`http1_fields`, through `split-fields` and `conn-specific`). Each case has a hand-written
answer; then seeded random lists of token names are checked against a small model written from
§7.6.1 and §5.6.1 here (not from the twin).

Run: python3 -I tests/connection.py (from the repository root)."""

import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from driver import Tally, answers, fx, hx  # noqa: E402


def ox(options):
    """Options as the driver's OPTIONS."""
    return ",".join(hx(o) for o in options) if options else "-"


# (label, fields, end-to-end, connection-specific, options), every answer by hand.
CASES = [
    ("no Connection: everything end-to-end",
     [(b"Host", b"a.test"), (b"Content-Type", b"text/plain"), (b"Accept", b"*/*")],
     [(b"Host", b"a.test"), (b"Content-Type", b"text/plain"), (b"Accept", b"*/*")],
     [],
     []),
    ("no fields", [], [], [], []),
    ("the twin's known answers kat-end-to-end and kat-connection-fields",
     [(b"Connection", b"close, X-Foo"), (b"TE", b"trailers"), (b"x-foo", b"1"), (b"Keep-Alive", b"5"),
      (b"Accept", b"*/*")],
     [(b"Accept", b"*/*")],
     [(b"Connection", b"close, X-Foo"), (b"TE", b"trailers"), (b"x-foo", b"1"), (b"Keep-Alive", b"5")],
     [b"close", b"X-Foo"]),
    ("the fixed names, as received",
     [(b"Connection", b"close"), (b"Keep-Alive", b"timeout=5"), (b"Proxy-Connection", b"keep-alive"),
      (b"TE", b"trailers"), (b"Transfer-Encoding", b"chunked"), (b"Upgrade", b"websocket"),
      (b"Accept", b"*/*")],
     [(b"Accept", b"*/*")],
     [(b"Connection", b"close"), (b"Keep-Alive", b"timeout=5"), (b"Proxy-Connection", b"keep-alive"),
      (b"TE", b"trailers"), (b"Transfer-Encoding", b"chunked"), (b"Upgrade", b"websocket")],
     [b"close"]),
    ("the fixed names in other cases",
     [(b"KEEP-ALIVE", b"1"), (b"te", b"2"), (b"Te", b"3"), (b"transfer-ENCODING", b"4"), (b"uPgRaDe", b"5"),
      (b"PROXY-connection", b"6"), (b"cOnNeCtIoN", b"-")],
     [],
     [(b"KEEP-ALIVE", b"1"), (b"te", b"2"), (b"Te", b"3"), (b"transfer-ENCODING", b"4"), (b"uPgRaDe", b"5"),
      (b"PROXY-connection", b"6"), (b"cOnNeCtIoN", b"-")],
     [b"-"]),
    ("names near the fixed ones are end-to-end",
     [(b"T", b"1"), (b"Tex", b"2"), (b"Upgrade-Insecure-Requests", b"1"), (b"Keep-Alive2", b"3"),
      (b"Connections", b"4"), (b"X-Connection", b"5"), (b"Transfer", b"6"), (b"Proxy-Authorization", b"7")],
     [(b"T", b"1"), (b"Tex", b"2"), (b"Upgrade-Insecure-Requests", b"1"), (b"Keep-Alive2", b"3"),
      (b"Connections", b"4"), (b"X-Connection", b"5"), (b"Transfer", b"6"), (b"Proxy-Authorization", b"7")],
     [],
     []),
    ("options nominate fields, any case either side",
     [(b"Connection", b"X-Foo, close, x-BAR"), (b"x-foo", b"1"), (b"X-FOO", b"2"), (b"X-Foo-Bar", b"3"),
      (b"X-Bar", b"4"), (b"CLOSE", b"5"), (b"Closed", b"6")],
     [(b"X-Foo-Bar", b"3"), (b"Closed", b"6")],
     [(b"Connection", b"X-Foo, close, x-BAR"), (b"x-foo", b"1"), (b"X-FOO", b"2"), (b"X-Bar", b"4"),
      (b"CLOSE", b"5")],
     [b"X-Foo", b"close", b"x-BAR"]),
    ("a nominated field before the Connection line",
     [(b"X-Early", b"1"), (b"Accept", b"*/*"), (b"Connection", b"x-early")],
     [(b"Accept", b"*/*")],
     [(b"X-Early", b"1"), (b"Connection", b"x-early")],
     [b"x-early"]),
    ("several Connection lines combine, in order",
     [(b"Connection", b"x-a"), (b"X-A", b"1"), (b"x-b", b"2"), (b"connection", b"X-B, x-c"), (b"X-D", b"3"),
      (b"X-C", b"4")],
     [(b"X-D", b"3")],
     [(b"Connection", b"x-a"), (b"X-A", b"1"), (b"x-b", b"2"), (b"connection", b"X-B, x-c"), (b"X-C", b"4")],
     [b"x-a", b"X-B", b"x-c"]),
    ("empty list elements and OWS are dropped",
     [(b"Connection", b", ,x-a,,\t, x-b \t,"), (b"X-A", b"1"), (b"X-B", b"2"), (b"X-C", b"3")],
     [(b"X-C", b"3")],
     [(b"Connection", b", ,x-a,,\t, x-b \t,"), (b"X-A", b"1"), (b"X-B", b"2")],
     [b"x-a", b"x-b"]),
    ("an empty Connection value nominates nothing",
     [(b"Connection", b""), (b"X-A", b"1")],
     [(b"X-A", b"1")],
     [(b"Connection", b"")],
     []),
    ("only commas nominate nothing",
     [(b"Connection", b",,, ,"), (b"X-A", b"1")],
     [(b"X-A", b"1")],
     [(b"Connection", b",,, ,")],
     []),
    ("an option nominating a fixed name changes nothing",
     [(b"Connection", b"TE, Upgrade"), (b"te", b"trailers"), (b"Upgrade", b"h2c"), (b"Accept", b"*/*")],
     [(b"Accept", b"*/*")],
     [(b"Connection", b"TE, Upgrade"), (b"te", b"trailers"), (b"Upgrade", b"h2c")],
     [b"TE", b"Upgrade"]),
    ("repeated options are all listed",
     [(b"Connection", b"x-a, X-A"), (b"x-a", b"1")],
     [],
     [(b"Connection", b"x-a, X-A"), (b"x-a", b"1")],
     [b"x-a", b"X-A"]),
    ("other list fields give no options",
     [(b"Keep-Alive", b"x-a"), (b"Vary", b"x-b"), (b"X-A", b"1"), (b"X-B", b"2")],
     [(b"Vary", b"x-b"), (b"X-A", b"1"), (b"X-B", b"2")],
     [(b"Keep-Alive", b"x-a")],
     []),
    ("only ASCII letters fold: '-' and '_' differ",
     [(b"Connection", b"x_a"), (b"x-a", b"1"), (b"X_A", b"2")],
     [(b"x-a", b"1")],
     [(b"Connection", b"x_a"), (b"X_A", b"2")],
     [b"x_a"]),
    ("order kept on both sides, duplicates included",
     [(b"A", b"1"), (b"Connection", b"b"), (b"B", b"2"), (b"A", b"3"), (b"TE", b"4"), (b"C", b"5"), (b"b", b"6"),
      (b"A", b"7")],
     [(b"A", b"1"), (b"A", b"3"), (b"C", b"5"), (b"A", b"7")],
     [(b"Connection", b"b"), (b"B", b"2"), (b"TE", b"4"), (b"b", b"6")],
     [b"b"]),
]

# (label, options, name, answer)
SPECIFIC = [
    ("te, no options", [], b"TE", True),
    ("tee, no options", [], b"tee", False),
    ("empty name, no options", [], b"", False),
    ("connection", [], b"Connection", True),
    ("keep-alive", [], b"keep-alive", True),
    ("proxy-connection", [], b"Proxy-Connection", True),
    ("transfer-encoding", [], b"TRANSFER-ENCODING", True),
    ("upgrade", [], b"upgrade", True),
    ("an option, other case", [b"X-y"], b"x-Y", True),
    ("an option, trailing space", [b"X-y"], b"x-y ", False),
    ("an option, prefix", [b"X-y"], b"x-", False),
    ("the second option", [b"a", b"b"], b"B", True),
    ("no option matches", [b"a", b"b"], b"c", False),
]


TOKENS = [b"a", b"A", b"b", b"B", b"x-y", b"X-Y", b"te", b"TE", b"Upgrade", b"keep-alive", b"Connection",
          b"connection", b"close", b"Close", b"tea", b"host"]
FIXED = {b"connection", b"keep-alive", b"proxy-connection", b"te", b"transfer-encoding", b"upgrade"}


def model(fields):
    """RFC 9110 §7.6.1 from the text: the options are the non-empty elements of every Connection
    line (§5.6.1: comma-separated, OWS around each element); a field is connection-specific if
    its name, ignoring ASCII case (§5.1), is a fixed one or an option."""
    options = []
    for name, value in fields:
        if name.lower() == b"connection":
            for element in value.split(b","):
                element = element.strip(b" \t")
                if element:
                    options.append(element)
    named = {o.lower() for o in options}

    def specific(name):
        return name.lower() in FIXED or name.lower() in named
    return ([f for f in fields if not specific(f[0])], [f for f in fields if specific(f[0])], options)


def random_case(rng):
    fields = []
    for _ in range(rng.randrange(0, 7)):
        if rng.random() < 0.3:
            parts = [rng.choice(TOKENS + [b"", b" "]) for _ in range(rng.randrange(0, 4))]
            value = b",".join(rng.choice([b"", b" ", b"\t"]) + p + rng.choice([b"", b" "]) for p in parts)
            fields.append((rng.choice([b"Connection", b"connection", b"CONNECTION"]), value))
        else:
            fields.append((rng.choice(TOKENS), rng.choice([b"1", b"v", b"x y"])))
    return fields


def main():
    t = Tally("connection")
    lines, wants, labels = [], [], []
    for label, fields, e2e, conn, options in CASES:
        lines.append(f"split-fields {fx(fields)}")
        wants.append(f"{fx(e2e)} {fx(conn)} {ox(options)}")
        labels.append(label)
    for label, options, name, answer in SPECIFIC:
        lines.append(f"conn-specific {ox(options)} {hx(name)}")
        wants.append("true" if answer else "false")
        labels.append(f"conn-specific: {label}")
    hand = len(lines)
    rng = random.Random(97110)
    for i in range(400):
        fields = random_case(rng)
        e2e, conn, options = model(fields)
        lines.append(f"split-fields {fx(fields)}")
        wants.append(f"{fx(e2e)} {fx(conn)} {ox(options)}")
        labels.append(f"random {i}")
    got = answers(lines)
    for label, line, want, g in zip(labels, lines, wants, got):
        t.check(label, want, g, line)
    t.note(f"{hand} hand-written cases, {len(lines) - hand} seeded random lists against the §7.6.1 model")
    t.done()


if __name__ == "__main__":
    main()

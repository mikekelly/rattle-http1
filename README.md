# rattle-http1

A bounded HTTP/1.1 for one profile, in [Rattle](https://github.com/anthropics/rattle), a Rust
dialect whose programs carry machine-checked proofs, checked by its proof assistant AnTT. It
covers request and response parsing, serialization, and sans-IO client and server engines for a
small subset of RFC 9110 and RFC 9112: origin-form GET, HEAD and POST, Content-Length or no
body, one request per connection. Every public function is proved equal to a function of an
independent AnTT model of the RFCs (the "twin"), and theorems about that twin give the
properties a caller relies on. No socket, TLS, clock or entropy is in any crate here.

No code is ported: the twin was written from RFC 9110, RFC 9112 and the programme's
[`PROFILE.md`](https://github.com/mikekelly/rattle-http/blob/main/docs/PROFILE.md) (written
from revision 5, "HTTP/1.1 profile"; the claims are checked against revision 7), and every implementation was written against the twin
([docs/PORTING.md](docs/PORTING.md)). This is workstream E of the rattle-cat / rattle-http
programme: the HTTP engines that its ACME and health traffic run through, between proved
processes, over TLS and sockets that other repositories supply.

**Status.** Research code on a research-preview toolchain. It has had no security audit; timing,
memory use and side channels are not claimed. It is a test subset of HTTP/1.1, not a general
implementation (declared deviations D-H1–D-H5). Read [the claims](docs/CLAIMS.md) before relying
on it.

## At a glance

The status words are those of the [claims table](docs/CLAIMS.md#claims-table).

- **Proved**, for every input: each public parser, scan, encoder, send predicate and engine
  event equals its RFC 9112 twin. Every library crate passes Rattle's proof check with no
  axioms, no `unproved` declarations, no `proved = False` and no raised limits, and the proved
  test driver `cli/http1cli` links them. The claims rest on no cryptographic or functional
  hypothesis, only on Rattle's trusted base.
- **Proved** about the twin: stability under extension, suffix preservation, the partition
  theorem for both roles, round trips of every successful encoding, and bounded retained state
  (T-BOUND) for every state reachable from an opened engine. The [loop lemmas](docs/CLAIMS.md#the-paper-step)
  carry the partition theorem across calls for an adapter preserving the read invariants.
- **Proved** (errors never dispatch): no event other than an Input that completes a request
  dispatches; there is no subsequent dispatch or delivery after a `Fail` (a failed server may
  still emit `Write` and `Close` while it drains its error response); any event trace has **at
  most one** dispatch, of the request that the consumed bytes parse to.
- **Proved** (client delivery, I-2): on any event list from a new client there is **at most
  one** delivery, of the response that the bytes consumed after the submit parse to. **Exactly
  one** delivery is proved only under its conditions: the request encodes, the acknowledgements
  stay within the queue, and the Input chunks complete a response.
- **Proved** (server response completion): `Respond r` after a dispatch queues exactly r's
  encoding when r fits and passes the send predicate, and E's 500 exactly otherwise;
  acknowledgements drop exactly what was sent; `Close` comes exactly when the queue empties.
- **Proved** (sendability, syntactically): predicates on a message's parts (byte classes,
  counts, head size, its field summary) that imply the send predicates, so that a caller can
  show its response is sent as itself and never as the 500. They are sufficient conditions,
  not a characterisation.
- **Proved** (for integrators): the adapter's loop invariants with one lemma per engine call,
  what a dispatch, a delivery and the engines' phase mean under them, and I-2 when the request
  was fully acknowledged before the response was decided. After an input decision, the
  unconsumed suffix is exactly the rest of the final chunk and every later byte. Under
  the loop invariants and prefix delivery of acknowledged, successfully encoded messages,
  [both directions of an exchange](docs/HANDOFF.md#stopping-after-one-message) agree on the
  request and its response.
- **Proved** by kernel evaluation: 171 known answers for the twin, written by hand from the plan
  and the RFCs. That the twin states the RFCs' subset is **Reviewed**, not proved.
- **Tested only**, on the executable: each limit on both sides of its boundary; every split and
  EOF position of every fixture; and compatibility with Python's `http.client` and
  `http.server`, as compatibility evidence.

[What is not claimed](docs/CLAIMS.md#what-is-not-claimed) lists the rest, including HTTP/1.1
conformance beyond the profile and exactly-once behaviour over arbitrary traces.

## Quick start

You need x86-64 Linux, Bazel, Python 3, and a checkout of Rattle next to this one, at commit
`3237c1496bb7566637d2bacf51c67d8c984d4e56`, with its compiler built
([instructions](https://github.com/anthropics/rattle/blob/3237c1496bb7566637d2bacf51c67d8c984d4e56/rattle/README.md#building-from-source)):

```sh
git clone https://github.com/anthropics/rattle        # then check out 3237c149 and build the compiler
git clone https://github.com/mikekelly/rattle-http1
cd rattle-http1
sha256sum ../rattle/rattle/build/rattle   # f33002fbf311d44a0c1d4df229dbcbed5bdb06e401a992fb12f615fdc35747e0
bazel build //...                         # checks every proof and builds the test driver
python3 -I tests/run_all.py               # runs the tests on bazel-bin/cli/http1cli
```

The verdict is the build's exit status: `bazel build //...` exits 0 only if every proof,
known answer and theorem checks. The tests then print one line per file and end with

```
summary: 7 of 7 test files pass
```

[docs/REPRODUCING.md](docs/REPRODUCING.md) has the full steps, the driver's expected SHA-256 and
the test counts.

## Using it

The crates are Bazel targets of the module `rattle_http1`:

| Target | What it gives |
|---|---|
| `//types:http1_types` | `Request`, `Response`, `Field`, `Method` and the outcome types |
| `//wire:http1_wire` | `parse_request`, `parse_response` and their EOF forms, the scans |
| `//encode:http1_encode` | `encode_request`, `encode_response`, `error_response`, the send predicates |
| `//engine:http1_engine` | the sans-IO `Server` and `Client` |
| `//fields:http1_fields` | RFC 9110 §7.6.1: `end_to_end`, `connection_fields`, `options` |
| `//rfc9112/theorems:rfc9112theorems` | the theorems, imported as `Rattle.rfc9112theorems.specs.Lemmas.<File>` |

The engines do no I/O. The caller feeds bytes and events and acts on the returned `Step` (bytes
consumed, and actions such as `NeedInput`, `Write`, `Dispatch`, `Deliver`, `Close`, `Fail`):

```rust
Server::open(auth: &[u8], date: &[u8]) -> Option<Server>   // auth is host ":" port; date an IMF-fixdate
server.input(buf) / server.eof() / server.respond(&response) / server.written(k) -> Step
Client::open(auth: &[u8]) -> Option<Client>
client.submit(&request) / client.input(buf) / client.eof() / client.written(k) -> Step
server.output(), client.output() -> &[u8]                  // the bytes queued to send
server.phase() -> &SPhase, client.phase() -> &CPhase       // the engine's phase, read only
```

[docs/HANDOFF.md](docs/HANDOFF.md#for-integrators) says what a caller must do around these
calls. The test driver speaks a line protocol (bytes in hex), described in the doc comment of
[`cli/src/main.rt`](cli/src/main.rt):

```sh
hex() { printf "$1" | od -An -v -tx1 | tr -d ' \n'; }
echo "req $(hex 'example.test:8443') $(hex 'GET /health HTTP/1.1\r\nHost: example.test:8443\r\nConnection: close\r\n\r\n')" \
  | bazel-bin/cli/http1cli
# complete 68 GET 2f6865616c7468 486f7374:6578616d706c652e746573743a38343433,436f6e6e656374696f6e:636c6f7365 -
# (68 bytes consumed; the method, then target, fields and body in hex, `-` for an empty body)
```

## Documentation

| Document | What is in it |
|---|---|
| [docs/CLAIMS.md](docs/CLAIMS.md) | The crates, [the contracts as built](docs/CLAIMS.md#the-contracts-as-built), [the theorems](docs/CLAIMS.md#the-theorems), the full [claims table](docs/CLAIMS.md#claims-table), [mutation evidence](docs/CLAIMS.md#mutation-evidence), and [what is not claimed](docs/CLAIMS.md#what-is-not-claimed) |
| [docs/REPRODUCING.md](docs/REPRODUCING.md) | Prerequisites, build and test commands, the [driver executable hashes](docs/REPRODUCING.md#driver-executable-hashes) and the [test counts](docs/REPRODUCING.md#test-counts) |
| [docs/SPEC-REVIEW.md](docs/SPEC-REVIEW.md) | The twin against RFC 9110 and RFC 9112, requirement by requirement, with each strict choice and deviation |
| [docs/PROOFS.md](docs/PROOFS.md) | The planted-bug campaigns: each patch, and the proof or known answer that refused it |
| [docs/REVIEWS.md](docs/REVIEWS.md) | The independent reviews by Astra 6.3 (plan, conformance, re-review, final libraries) and the disposition of each finding |
| [docs/PLAN.md](docs/PLAN.md) | The design: the message model, the frozen check order, the engines' transition tables, tests and milestones |
| [docs/PORTING.md](docs/PORTING.md) | What was read as design reference; no code is ported |
| [docs/HANDOFF.md](docs/HANDOFF.md) | Open proof obligations, the next useful claim, and notes for integrators |

## Related projects

- [rattle-http](https://github.com/mikekelly/rattle-http): the programme hub, with the frozen
  profile, interfaces (I3 is the engine interface built here) and theorem ledger.
- [rattle-cat](https://github.com/mikekelly/rattle-cat): the integration that runs these engines
  over TLS and sockets, with [rattle-tls](https://github.com/mikekelly/rattle-tls),
  [rattle-pki](https://github.com/mikekelly/rattle-pki) and
  [rattle-jose](https://github.com/mikekelly/rattle-jose).
- [rattle-crypto](https://github.com/mikekelly/rattle-crypto): the index of the verified
  cryptography repositories and the method they share.

## License

MIT, Copyright (c) 2026 Mike Kelly ([LICENSE](LICENSE)), except the material that
[NOTICE](NOTICE) lists: Rattle's build settings (Apache-2.0,
[third_party/rattle](third_party/rattle/LICENSE.txt)) and code adapted from rattle-tls and
rattle-sha2 (MIT). No donor code is ported ([docs/PORTING.md](docs/PORTING.md)).

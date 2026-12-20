# Handoff (workstream E, HTTP/1.1)

**Reproduce the last result** (from this repository's root, on the shared host):

```sh
tools/b build //...                    # exit 0: every crate, 166 known answers, the theorems, the driver verdict
sha256sum bazel-bin/cli/http1cli       # fa092195c4c65910d6105080df20e148584ed5af82e18cb33cff3f5b6ca1cd30
python3 -I tests/run_all.py            # 7 of 7 test files pass
```

**First open proof obligations** (none blocks F's integration; Astra's conformance review E-R2
is dispositioned in `docs/REVIEWS.md`, all four blocking items fixed and proved):

1. Which messages are sendable, characterised syntactically (PLAN M7, request and response): a
   predicate on the fields and encoded size implying `request_send_ok` / `response_send_ok`, in a
   new `rfc9112/theorems/lemmas/Sendable.antt`.
2. Client traces with events before the submit: an empty Input and `Written 0` are ignored in
   `CIdle`, other events fail or close (`Engine.antt`); the trace theorems start at a successful
   submit (WB is extending this; see `docs/REVIEWS.md`, E-R2 re-review).

**Profile change requests.** E-CR1–E-CR3 approved as built in CR-1 (D-H3 extended, D-H4, D-H5;
I3's `error_response e head date`). **E-CR4 open** (rattle-http `a70bb7c`): PROFILE's generated
maximum for the status line is "< 40", but E's 431 status line is 44 bytes; "< 48" proposed.

**Next smallest useful claim.** F's adapter loop with a contract that its sequence of `input`
calls is the twin's `feed` (`feed_mixed` on the client), which mechanises the one paper step in
the README's partition row; the `*-step-agree` lemmas are its loop invariant.

**For F.** Import the theorems as `Rattle.rfc9112theorems.specs.Lemmas.<File>` (Bazel target
`@rattle_http1//rfc9112/theorems:rfc9112theorems`, public). Open a server with
`Server::open(auth, date)`: `auth` is `host ":" port` built from the `DnsName` (≤ 253) and port, `date` the IMF-fixdate at connection start. While reading, the engine consumes
every presented byte up to the end of the message; after `Dispatch`/`Deliver` the unconsumed
bytes are the next message's (the engine never reads them). For a HEAD request, `respond` with
the GET representation (the engine writes the head only). Outgoing requests need
at least one `Connection: close` line and no Connection line other than `close` (repeats in any case
are allowed), and no TE or Trailer; responses need one Date, the same Connection rule and Allow on
405, and a representation of at most 65,536 bytes with its exact
Content-Length (except 204: no Content-Length, no content; 205: `Content-Length: 0`, no content).
**Before interpreting application fields** (`Content-Type`, `Location`, `Replay-Nonce`, …) use
`http1_fields::end_to_end` (proved equal to the twin); keep the original ordered list for
framing and evidence. Do not send content in a GET or HEAD. Call `error_response` only with a
date that `Server::open` accepted (or leave it to the engine). Drain the request (acknowledge all of it) before relying on a delivery as proof
that it was sent: an early response discards unsent request bytes (`Mixed.antt`).

**Output bases.** One: this checkout's (`~/.cache/bazel/_bazel_ubuntu/e905c7e853cbc196c16c61d9e41293e7`,
about 7.6 GB). The workers' worktrees (`../rattle-http1-w1`, `../rattle-http1-w7`) were expunged
and removed. Expunge this
base (`bazel clean --expunge`) when E's work is handed over.

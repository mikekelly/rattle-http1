# Handoff (workstream E, HTTP/1.1)

**Reproduce the last result** (from this repository's root, on the shared host; the sibling
checkouts and `user.bazelrc` that this needs are in the README's "Building and testing"):

```sh
tools/b build //...                    # exit 0: every crate, 166 known answers, the theorems, the driver verdict
sha256sum bazel-bin/cli/http1cli       # fa092195c4c65910d6105080df20e148584ed5af82e18cb33cff3f5b6ca1cd30 (the final pin; README lists the historical hashes)
python3 -I tests/run_all.py            # 7 of 7 test files pass
```

**First open proof obligations** (none blocks F's integration; Astra's conformance review E-R2
is dispositioned in `docs/REVIEWS.md`, all four blocking items fixed and proved; its focused
re-review at `3c13fa5` found no blocking item, and findings 1–4 and 6 are fixed since):

1. Which messages are sendable, characterised syntactically (PLAN M7, request and response): a
   predicate on the fields and encoded size implying `request_send_ok` / `response_send_ok`, in a
   new `rfc9112/theorems/lemmas/Sendable.antt`.
2. A mechanised cost model (each byte appended once, the head parsed once), if wanted.

**Profile change requests.** None open. E-CR1–E-CR3 were approved as built in CR-1 (D-H3
extended, D-H4, D-H5; I3's `error_response e head date`). E-CR4 was approved as CR-4 (rattle-http
`cd78255`): PROFILE's generated maximum for the status line is now "< 48", and E's 431 keeps the
standard reason phrase (44 bytes without CRLF).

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
about 7.6 GB), kept until the orchestrator confirms verification. Every worker worktree
(`../rattle-http1-w1`, `-w7`, `-w8`, `-plants`) was expunged and removed. Expunge this base
(`bazel clean --expunge`) when E is handed over.

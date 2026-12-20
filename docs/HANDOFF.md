# Handoff (workstream E, HTTP/1.1)

**Reproduce the last result** (from this repository's root, on the shared host):

```sh
tools/b build //...                    # exit 0: every crate, 119 known answers, the theorems, the driver verdict
sha256sum bazel-bin/cli/http1cli       # 5f72893262e7bb5d1e3e653e63e45d4cfb32d2ef2a99b1be776dd170173e5e5a
python3 -I tests/run_all.py            # 6 of 6 test files pass
```

**First open proof obligations** (none blocks F's integration):

1. T-BOUND as a theorem: state and prove that every reachable engine state's head, body and
   queue are within HEAD_MAX, BODY_MAX and OUTPUT_MAX (`rfc9112/theorems/lemmas/`, a new
   `Bound.antt`; it holds by construction of `absorb`, `body_take` and the encoders' capacity).
2. `connection_specific`, `end_to_end` and `connection_fields` have no Rattle implementation
   (PLAN M7; twin `rfc9112/specs/Message.antt`, two known answers). F or the phase-2 proxy
   needs one before forwarding.
3. Which messages are sendable, characterised syntactically (PLAN M7, request and response).

**Profile change requests.** None open: E-CR1–E-CR3 were approved as built in CR-1 (D-H3 extended,
D-H4, D-H5; I3's `error_response e head date`).

**Next smallest useful claim.** T-BOUND (item 1), then a Rattle-level adapter loop (F's) whose
contract states that its sequence of `input` calls is the twin's `feed`, which would mechanise
the one paper step in the README's partition row.

**For F.** Open a server with `Server::open(auth, date)`: `auth` is `host ":" port` built from the
`DnsName` and port, `date` the IMF-fixdate at connection start. While reading, the engine consumes
every presented byte up to the end of the message; after `Dispatch`/`Deliver` the unconsumed
bytes are the next message's (the engine never reads them). For a HEAD request, `respond` with
the GET representation (the engine writes the head only). Outgoing requests need
`Connection: close`; responses need one Date, `Connection: close` and Allow on 405.

**Output bases.** One: this checkout's (`~/.cache/bazel/_bazel_ubuntu/e905c7e853cbc196c16c61d9e41293e7`,
about 7.6 GB). The workers' worktree `../rattle-http1-w1` was expunged and removed. Expunge this
base (`bazel clean --expunge`) when E's work is handed over.

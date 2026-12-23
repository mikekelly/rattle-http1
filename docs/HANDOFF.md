# Handoff (workstream E, HTTP/1.1)

**Reproduce the last result** (from this repository's root; what a checkout needs is in
[REPRODUCING.md](REPRODUCING.md)):

```sh
bazel build //...                      # exit 0: every crate, 171 known answers, the theorems, the driver verdict
sha256sum bazel-bin/cli/http1cli       # adf434a4c4cbbc18aaa14fbae690b290bcf1ad2b3e8ae334c1074af6947af837 (roadmap branch; REPRODUCING.md lists the earlier hashes)
python3 -I tests/run_all.py            # 7 of 7 test files pass
```

**First open proof obligations** (none blocks F's integration; Astra's conformance review E-R2
is dispositioned in `docs/REVIEWS.md`, all four blocking items fixed and proved; its focused
re-review at `3c13fa5` found no blocking item, and findings 1–4 and 6 are fixed since):

1. **Sendability, the other direction.** `Sendable.antt` proves sufficient syntactic conditions
   (`response_sendable`, `request_sendable` imply the send predicates). Not proved: that they are
   necessary, and sendability of targets with percent triplets (outside `request_sendable`).
2. **`error_response`'s date as a contract.** It is still a documented precondition (call it with
   a date that `Server::open` accepted). The route: `response_sendable (error_message c d) ≡ true`
   for every d with `imf_shape d ≡ true`, which needs d taken apart into its 29 bytes (every other
   part of the error message is concrete), then an `ensures` on `error_response` from
   `response_sendable-ok`. Not done in roadmap item 7: not cheap.
3. A mechanised cost model (each byte appended once, the head parsed once), if wanted.

**Profile change requests.** None open. E-CR1–E-CR3 were approved as built in CR-1 (D-H3
extended, D-H4, D-H5; I3's `error_response e head date`). E-CR4 was approved as CR-4 (rattle-http
`cd78255`): PROFILE's generated maximum for the status line is now "< 48", and E's 431 keeps the
standard reason phrase (44 bytes without CRLF).

**Next integration step.** R-APP needs the adapter to connect its TLS actions and
accepted sends to the HTTP streams on the same connection. The `Stream.antt` lemmas
below supply the HTTP side. The connection loop and application association stay
open in F.

## For integrators

**For F** (the integration, in rattle-cat). Import the theorems as `Rattle.rfc9112theorems.specs.Lemmas.<File>` (Bazel target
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
date that `Server::open` accepted (or leave it to the engine). A delivery shows that the request
was sent only when every byte of it was acknowledged first: then `client-reads-drained` (per step)
and `client-i2-drained` (per run) say that the acknowledged bytes are exactly
`serialize_request r` and nothing was discarded; an earlier delivery discards exactly the
unacknowledged rest (`client-reads-deliver`).

**For F: how the adapter uses roadmap item 7's lemmas** (`Rattle.rfc9112theorems.specs.Lemmas.*`).

- *Read loop (both roles).* Keep `server_reads auth date h x p` (`Loop.antt`) as the read
  invariant: `server-reads-open` starts it; after each `h.input(&(p ++ c))`, apply
  `server-reads-input` to the method's `ensures` equation and keep `drop consumed (p ++ c)`. The
  client keeps `client_reads auth m b a h x p`: `client-reads-submit` (or `-open-submit`) after the
  submit, `client-reads-input` per Input, `client-reads-ack` per acknowledgement of k with
  a + k ≤ |b|. rattle-cat's `SAgree` / `CAgree` are these with its `ADMIT_MAX` bound added.
- *Observations.* A step whose actions dispatch q: `server-reads-dispatch` (q only, completed by
  the admitted stream, the server `Dispatched q.method` with nothing queued). A step that delivers
  q: `client-reads-deliver` (q only, completed by the stream; what was discarded is exactly the
  unacknowledged request rest), and with a = |b| `client-reads-drained`. Or read the phase:
  `Server::phase()` / `Client::phase()` (proved projections) with `server-reads-dispatched`,
  `client-reads-done`.
- *Write loop (server).* From `Dispatched m`, `server-writes-respond` gives
  `server_writes auth date m r h 0` after `respond(r)`; each accepted send of k bytes with
  t + k ≤ |q| applies `server-writes-ack` (the step's actions are `ack_acts |q| t k`, so `Close`
  exactly when t < |q| = t + k). A zero acknowledgement after closure emits nothing.
  Keep the sent witness as `take t q` with `sent-grow`. At `Closed`
  (`server-writes-closed`) t = |q| and `sent-all` gives sent ≡ q. q is `respond_queue m r date`:
  `respond_queue-is` says when it is r's serialization and when E's 500.
- *Never the 500.* If the response the adapter builds satisfies `response_sendable r`
  (`Sendable.antt`; evaluable on the parts it builds), `response_sendable-queue` gives
  `respond_queue m r date ≡ serialize_response m r`; likewise `request_sendable-encodes` for
  the client's request (the submit never fails as Unencodable).

### Stopping after one message

Import `Rattle.rfc9112theorems.specs.Lemmas.Stream`. Keep the admitted bytes `x`,
their pending suffix `p` and the concatenation `y` of ignored chunks separate.
The stream on the client starts when it submits its request. Track any earlier
application data separately.

- With `server_reads` or `client_reads` and a live read phase, `server-stream-reading`
  or `client-stream-reading` gives `p ≡ []` and `length x < 73728`. A further chunk of
  at most 16,384 bytes thus fits a 98,304-byte admission buffer. EOF at this point
  means truncation, except that an empty server closes quietly. In both cases EOF
  ends this input stream. Keep any later bytes outside that parse.
- At the Input that dispatches or delivers, use `server-stream-dispatch` or
  `client-stream-deliver`. If it consumes k bytes of chunk c, the unconsumed suffix
  of the full stream is `drop k c ++ y`. Even an early delivery has this property.
- At a read decision, including refusal, `server-stream` or `client-stream` extends
  the invariant to `x ++ y` with `p ++ y` unconsumed. Apply the feed lemmas above for
  any partition. This is a comparison with feeding all bytes. The adapter can
  retain just x and account separately for y. With n consumed, `Split` gives the
  full length as `n + length p + length y`.
- For `stream-exchange`, supply the two read invariants, the server's dispatched
  phase and write invariant for that method, the client's decision and successful
  encodings. Each direction needs a byte equality `(x ++ y) ++ missing ≡ take k wire`
  where k is the peer's acknowledged count. The theorem forces k to cover all of
  wire, x to equal wire and p, y and missing to be empty. It gives the submitted
  request and the corresponding `head_view` response for every matching partition.
  Use `server-stream-request` or `client-stream-response` for one direction alone.

## Worktrees and build outputs

Every worker worktree used while E was built was expunged and removed. Nothing outside this
repository and its sibling Rattle checkout is needed to resume; `bazel clean --expunge` removes
this checkout's output base.

# Porting notes

**No code is ported.** Every twin definition was written from RFC 9110 and RFC 9112 and
rattle-http's PROFILE.md; every implementation was written against the twin. MANIFEST.md lists
Verilith's `crates/http/src/{spec,rfc,parse,framing,stream,stream_proof}.rs` and
`crates/server/src/conn.rs` (MIT OR Apache-2.0, pin `8dd0ab8`) as portable for E; none was
ported.

**What was read, and what it shaped** (design reference only; no text, definitions or tests
copied):

- Verilith `crates/http/src/spec.rs`: its position-based style (scans over a byte sequence by
  index, with a result position) is the twin's style too (`Bytes.antt`'s `*_n` scans), chosen
  because each such scan is one loop in Rattle with an invariant "the twin of the whole ≡ the
  twin of what is left".
- Verilith `crates/http/src/stream.rs` (header): a byte-at-a-time head machine for callers that
  cannot keep earlier pieces. E's engines take a different route that I3 allows: they keep the
  head bytes themselves (bounded by HEAD_MAX) and test only the last four bytes as each is
  appended (`absorb` in `Engine.antt`).

**Adapted from programme repositories (MIT, Copyright (c) 2026 Mike Kelly; recorded in NOTICE):**

- `cli/src/main.rt`: the `text` module and the serving loop from rattle-tls's `cli/src/main.rt`
  (itself from rattle-sha2's and rattle-x25519mlkem768's); `cli/proofs/Invariants.antt`: the
  invariants of `unhex` and `push_number` from the same.
- `tests/driver.py`: adapted from rattle-tls's `tests/driver.py` (from rattle-sha2's).
- `MODULE.bazel` (the Rust toolchain block) and `.bazelrc`: Rattle's settings (Apache-2.0), as
  rattle-tls has them.

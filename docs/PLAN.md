# Workstream E: plan

20 December 2026. Workstream E of the rattle-cat / rattle-http programme: the bounded HTTP/1.1
request and response profile of `rattle-http/docs/PROFILE.md` (revision 4), as an AnTT twin,
proved Rattle parsers and serializers, and the client and server I3 engines
(`rattle-http/docs/INTERFACES.md` I3). Repository `~/code/rattle-http1`, Bazel module
`rattle_http1`, MIT (Mike Kelly 2026), layout and house style of `rattle-tls`.

Inputs: `rattle-http-plan.md` ("HTTP implementation notes", "Freeze a small profile before
coding", "Proof order and source map" steps 1–3, the HTTP library map); Astra's programme review
(`rattle/logs/astra-http-plan/verdict.md` §9, §10, §3 I3); the frozen Wave 0 package
(PROFILE rev. 4, INTERFACES rev. 3 + W0-D2-1, THEOREM, CONVENTIONS, MANIFEST, WORKSTREAMS "E",
DECISIONS); RFC 9110 and RFC 9112. Nothing in this plan is claimed as built: the README's claims
table is the record of what is.

**Scope cuts (frozen by PROFILE, restated).** Origin-form only; GET, HEAD, POST; no chunked
coding, trailers, `Expect`, `Upgrade`, persistence or pipelining; one request per connection and
one outstanding request; the client refuses 1xx and close-delimited bodies. No sockets, TLS,
clocks or entropy in any crate here (the adapter is F's). No layer algebra (Astra §10).

## 1. Repository and build

| Crate (Bazel target) | Kind | Contents |
|---|---|---|
| `rfc9112` (`//rfc9112`) | twin, AnTT only | `specs/`: bytes and classes, the message model, the head grammar, `parse_request`, `parse_response`, serializers, error responses, the engine step functions. `lemmas/`: facts that cite no goal (stability under extension, the resumption lemma, the partition theorem, bounds). |
| `rfc9112kats` (`//rfc9112/kats`) | AnTT only | known answers by kernel evaluation (`refl`), kept apart so that checking implementations does not rerun them |
| `http1_wire` (`//wire`) | Rattle | scanning primitives, head and field parsing, `parse_request`, `parse_response`, the resumable decisions, `serialize_request`, `serialize_response`, `error_response` |
| `http1_engine` (`//engine`) | Rattle | `Server` and `Client` I3 engines over `http1_wire` |
| `http1cli` (`//cli`) | proved whole program | the test driver: calls every public function; its verdict links the libraries |

Rattle 3237c1496 by `local_path_override(path = "../rattle/rattle")` (compiler SHA-256
`f33002fb…`); no other module dependency (only `@rattle//library/std`). The authority that
`Host` must equal is configuration bytes: F builds it from its `DnsName` and the port, so E does
not depend on `rattle_http_shared` (no I0 change). Every Bazel command runs as
`rattle-http/tools/slice-lock 16-23 -- bazel … ` (nice 19, taskset 16-23, `--jobs=8` from
`user.bazelrc`); one output base for the main checkout, at most one more for a worker worktree,
expunged at handoff.

## 2. The message model (twin `specs/Message.antt`)

Bytes are `List ℕ`, each below 256. A field is `(name, value)`: the name exactly as received
(case kept), the value with its leading and trailing OWS removed (RFC 9112 §5.1). Fields are kept
**all, in received order, repeated ones included** (RFC 9110 §5.3); `Host` and `Content-Length`
stay in the list.

```
data Method   = GET | HEAD | POST
record Request  { method : Method; target : List ℕ; fields : List Field; body : List ℕ }
record Response { status : ℕ; reason : List ℕ; fields : List Field; body : List ℕ }
data Code     = BadRequest(400) | ContentTooLarge(413) | UriTooLong(414)
              | FieldsTooLarge(431) | NotImplemented(501)
data ReqOutcome  = ReqIncomplete | ReqComplete Request ℕ | Refused Code Bool   -- Bool: method was HEAD
data Failure     = Malformed | TooLarge | Unsupported | Truncated
data RespOutcome = RespIncomplete | RespComplete Response ℕ | RespFailed Failure
```

**Connection-specific fields** (RFC 9110 §7.6.1) are classified, not removed: `hop_by_hop name`
holds for `connection`, `keep-alive`, `proxy-connection`, `te`, `transfer-encoding` and
`upgrade` (case-insensitive); `end_to_end r` and `connection_fields r` are the two filters, each
in order. Fields that a `Connection` option names are **not** separated in phase 1 (forwarding
is phase 2); recorded as an omission.

## 3. The framing algorithm and dispositions (frozen here; Astra-reviewed)

Limits (PROFILE "Size limits"): target 2,048; request line 2,100 (method SP target SP version,
CRLF excluded); status line 512; field line 4,096 (CRLF excluded); 32 field lines; head 8,192
(start line through the final CRLF CRLF inclusive); body 65,536; server output queue 73,728.
Each applies to the current message only.

**Head end.** `head_end buf` is the least `e ≥ 4` with `buf[e-4..e] = CR LF CR LF` and
`e ≤ 8192`. If there is none: `|buf| ≥ 8192` decides `431` (client: `TooLarge`); otherwise the
outcome is *incomplete*. Only CRLF ends a line (RFC 9112 §2.2's MAY to accept a bare LF is not
taken); leading empty lines before the request line are not skipped (§2.2 SHOULD not taken: the
empty request line is `400`). A bare CR or LF inside a line is refused by the class checks below,
so no separate rule is needed. Bytes after `e` + body never influence the outcome.

**Lines.** The head `[0, e)` is cut at each CRLF into the start line `[0, l₀)` and field lines;
the final empty line ends it. Lines are processed **in order**; the first offending check
decides.

**Server, `parse_request auth buf`** (auth = configured authority bytes). Checks in this order:

| # | Check | Outcome |
|---|---|---|
| 1 | no head end within 8,192 and `|buf| ≥ 8192` | `431` |
| 2 | request line is not `method SP target SP version` with exactly two SP, `method` a non-empty token (RFC 9110 §5.6.2), `target` non-empty, `version` exactly `HTTP/` DIGIT `.` DIGIT (RFC 9112 §2.3, §3) | `400` |
| 3 | `|target| > 2048` | `414` |
| 4 | `|request line| > 2100` | `400` |
| 5 | version ≠ `HTTP/1.1` | `501` (RFC 9110 §15.6.6 would use 505, which is outside I3's set; recorded) |
| 6 | for each field line `i` (0-based) in order: `i ≥ 32` → `431`; length > 4,096 → `431`; first byte SP or HTAB (obs-fold, or whitespace after the start line, RFC 9112 §2.2, §5.2) → `400`; no `:` → `400`; name empty or not all tchar (covers whitespace before the colon, §5.1) → `400`; trimmed value has a byte outside HTAB, SP, 0x21–0x7E, 0x80–0xFF (RFC 9110 §5.5) → `400` | as stated |
| 7 | target not origin-form-valid: if it starts with `/`, every byte must be in RFC 3986's `pchar ∪ {"/", "?"}` set (unreserved, sub-delims, `:`, `@`, `%`); a `%` is **not** checked for two hex digits (omission: raw bytes are preserved); a target `*`, or one starting with a scheme (`ALPHA *(ALPHA / DIGIT / "+" / "-" / ".") ":"`), passes to row 11; anything else → `400` | `400` |
| 8 | number of `Host` lines ≠ 1, or its value ≠ `auth` byte for byte (RFC 9112 §3.2 MUST for the count; equality is PROFILE's) | `400` |
| 9 | `Content-Length` and `Transfer-Encoding` both present (RFC 9112 §6.1 allows 400) | `400` |
| 10 | more than one `Content-Length` line, or its value not `1*DIGIT` (repeated identical values and lists are refused: strict) | `400` |
| 11 | method not GET/HEAD/POST; target `*` or absolute-form (D-H1); `Transfer-Encoding`, `Expect` or `Upgrade` present | `501` (in that order) |
| 12 | `Content-Length` value > 65,536 | `413` |
| 13 | `|buf| < e + cl` | incomplete |
| — | otherwise | `ReqComplete {method, target, fields, body = buf[e, e+cl)} (e + cl)` |

The `Bool` of `Refused` is true exactly when row 2 passed and the method is `HEAD`, so that the
error response carries no content (RFC 9110 §9.3.2). A request without `Content-Length` has an
empty body (RFC 9112 §6.3 rule 7); a GET or HEAD with a body is accepted and framed.

**Client, `parse_response m buf`** (m = the outstanding request's method; RFC 9112 §6.3):

| # | Check | Outcome |
|---|---|---|
| 1 | no head end within 8,192 and `|buf| ≥ 8192` | `TooLarge` |
| 2 | status line not `HTTP/` DIGIT `.` DIGIT SP 3DIGIT SP reason, reason bytes in HTAB, SP, 0x21–0x7E, 0x80–0xFF (the second SP is required, as in RFC 9112 §4's grammar) | `Malformed` |
| 3 | status line > 512 | `TooLarge` |
| 4 | version ≠ `HTTP/1.1` (strict) | `Unsupported` |
| 5 | code < 100 or > 599 | `Malformed`; 1xx → `Unsupported` (D-H3) |
| 6 | field lines as server row 6, with `TooLarge` for 431 and `Malformed` for 400 | as stated |
| 7 | `Content-Length` with `Transfer-Encoding`; more than one `Content-Length`, or not `1*DIGIT`; `204` with `Content-Length` (RFC 9110 §8.6) | `Malformed` |
| 8 | `Transfer-Encoding` present | `Unsupported` |
| 9 | m = HEAD, or status 204 or 304 | complete at `e`, empty body (§6.3 rules 1–2) |
| 10 | no `Content-Length` (close-delimited, D-H3) | `Unsupported` |
| 11 | `Content-Length` > 65,536 | `TooLarge` |
| 12 | `|buf| < e + cl` | incomplete; otherwise `RespComplete {…, body = buf[e, e+cl)} (e + cl)` |

**EOF.** `parse_request_eof` and `parse_response_eof`: a decided outcome is unchanged; an
incomplete one becomes `Truncated` (never a completed message, PROFILE "EOF"). For the server an
EOF on **no** bytes is an orderly close; on a partial request it is `Truncated`, with no response
queued (RFC 9112 §9.6 permits sending none) and no dispatch.

**Responses that E generates.** `error_response code head date`: `HTTP/1.1 <code> <reason>`,
then `Date: <date>` when `date` is non-empty, `Content-Type: text/plain`, `Content-Length: n`,
`Connection: close`, CRLF, and a fixed body (the reason and LF, at most 32 bytes) unless `head`.
`refusal_500 head date` likewise, for a response the server cannot serialize or queue (PROFILE:
output queue limit → 500). See change request E-1 for `date`.

## 4. Serializers

`serialize_request req` = method SP target SP `HTTP/1.1` CRLF, then each field `name: value`
CRLF in order, CRLF, body. `serialize_response resp` = `HTTP/1.1` SP 3DIGIT SP reason CRLF,
fields likewise, CRLF, body. Both are total twin functions. The implementations return
`Ok(bytes)` **exactly when** the twin's bytes parse back to the same message and fit the
capacity, else `Err` with nothing queued:

```
serialize_request(auth, req, cap)  ensures { result ≡ spec.encode_request auth req cap }
  where encode_request auth req cap =
        cond (fits cap s && parse_request auth s == ReqComplete req |s|) (Ok s) (Err …),  s = serialize_request req
```

so the I3 round trip `parse_request auth (serialize_request req) ≡ ReqComplete(req, |bytes|)`
holds for every `Ok`, and the bytes are the twin's own wire form. Agreement with an independent
model comes from `parse_request` being the RFC twin, plus known answers and Python's `http.client`
on the same bytes. **Twin theorem (stretch, M7):** a syntactic predicate `request_ok auth req`
(methods, target class, token names, value classes, one Host = auth, Content-Length = |body| or
absent with an empty body, no TE/Expect/Upgrade, limits) implies the round trip — this says
*which* requests serialize, independently of the check.

## 5. Engines (I3) and the step twin

Spellings are per event (not frozen by I3): `input(&mut self, buf: &[u8])`, `eof`,
`write_completed(k)`, `respond(&Response)` (server), `submit(&Request)` (client), each returning
`Step { consumed, actions }`, with `output(&self) -> &[u8]` exposing the queue. Each contract is
an **exact equation with the twin's step**: `(self.new, result) ≡ spec.server_step self.old ev`.

**Server phases.** `Head k` (k bytes of the presented input already searched for the head end),
`Body e cl head` (head parsed once; waiting for `e + cl` bytes), `Dispatched m`, `Responding`,
`Failed code`, `Closed`. Input in `Head k`: search candidate ends `max(4, k+1) … min(|buf|, 8192)`
only; on finding `e`, parse the head once. In `Body`: only compare `|buf|` with `e + cl`; copy the
body once at completion. `Request(0, r)` with `consumed = e + cl` (never more: the suffix stays
with the adapter); on a refusal, queue the error response, `consumed = 0`, actions
`[Fail code, Write n]`, phase `Failed`. Input after a decision is ignored (`consumed 0`, no
action). `respond`: encode under the remaining capacity (73,728) for method `m`; on `Err`, queue
`refusal_500` instead. `write_completed k` with `k ≤ |out|` drops k bytes; an empty queue in
`Responding`/`Failed` gives `Close` and `Closed`; `k > |out|` is an adapter error (`Failed`,
queue discarded). Terminal states absorb.

**Client phases.** `Idle`, `Head m k`, `Body m e cl head`, `Done`, `Failed f`, `Closed`.
`submit` in `Idle` encodes the request (Host must equal the configured authority) or fails
without queuing anything (capacity reported, no partial message); one outstanding request.
`input`/`eof` mirror the server with `parse_response m`. Output (the request) is discarded on
failure.

**Theorems over the step twin (AnTT, `lemmas/`).** `feed s cs` runs `Input` events whose buffer
is the previous unconsumed suffix followed by the next chunk (the I3 adapter precondition, built
into `feed`).

- **T-STAB (stability).** If `parse_request auth p` is decided, `parse_request auth (p ++ s)`
  is the same; likewise `parse_response m`. Errors and completions never change under extension;
  `ReqComplete r n` has `n ≤ |p|`.
- **T-RESUME.** If `parse_request auth p` is incomplete, then the step from the state reached on
  `p` applied to `p ++ s` equals the fresh step on `p ++ s`.
- **T-PART (I3 partition).** For every list of chunks `cs` (empty chunks allowed), the
  non-`NeedInput` actions, the total consumption and the **whole** final state of
  `feed fresh cs` equal those of `feed fresh [concat cs]`; hence EOF outcomes agree too.
  Server and client.
- **T-SUFFIX.** On `ReqComplete r n` (or `RespComplete`), `drop n buf` is exactly the bytes after
  the message; consumption never exceeds `e + cl`.
- **T-NODISPATCH.** A `Request` action is emitted only with `parse_request auth buf ≡ ReqComplete r n`
  for the presented `buf`; a refusal or EOF never emits `Request`; the client emits `Response`
  only with `parse_response m buf ≡ RespComplete resp n`.
- **T-BOUND.** In every reachable phase the retained message state is bounded: target ≤ 2,048,
  ≤ 32 fields each ≤ 4,096 bytes, output ≤ 73,728; no input copy is kept before completion.
- **Cost model (M7, else tested only).** Unit = one candidate end position tested by the head
  search. Each `Head k` step tests at most `min(|buf|, 8192) − k` positions (telescoping to
  ≤ 8,192 per message for any partition); the head is parsed once and the body copied once.
  Proved only if `find_head` returns its iteration count with a contract; otherwise recorded as
  "tested only" with the driver's counter.

## 6. Milestones (each committed when proved)

| M | Deliverable | Proof target |
|---|---|---|
| M0 | this plan, Astra plan review, REVIEWS.md entry | — |
| M1 | `rfc9112` twin + `rfc9112kats` | known answers by `refl`: one GET, HEAD, POST with binary body, every disposition row, each limit on both sides (by small instances where 8 KB values are too slow), status lines, 204/304/HEAD responses, the error responses, serializer outputs |
| M2 | `http1_wire`: primitives, head and fields, `parse_request`, resumable request decision | exact equations with the twin; first milestone with M3 |
| M3 | `http1_wire`: `parse_response`, resumable response decision | exact equations |
| M4 | serializers, `error_response`, `refusal_500` | exact equations (round trip for every `Ok`) |
| M5 | `http1_engine`: Server, Client | exact step equations |
| M6 | lemmas: T-STAB, T-RESUME, T-PART, T-SUFFIX, T-NODISPATCH, T-BOUND | AnTT theorems over the step twin |
| M7 | stretch: `request_ok → round trip`; cost-model theorem | as stated |
| M8 | `http1cli` driver verdict; tests; differential; planted bugs; README claims table; docs | build `//...` exit 0 |

Order of work: M1 → (M2, M3, M4 in parallel with M6's twin lemmas) → M5 → M8. M7 only after M8.

## 7. Tests (Python, `python3 -I`, stdlib only, on the driver executable)

- **Fixtures**: GET `/health`, HEAD, POST with a binary body (all 256 byte values), the ACME
  shapes (POST with `application/jose+json` and a ~14,800-byte body; a 22,298-byte PEM 200
  response), every disposition row, 204, 304, HEAD responses with Content-Length.
- **Every split** of each small fixture into two and three fragments; **random partitions**
  (fixed public seeds) including **empty fragments**; **EOF at each position** of each fixture.
- **Limits on both sides**: target 2,048/2,049; request line 2,100/2,101; status line 512/513;
  field line 4,096/4,097; 32/33 fields; head 8,192/8,193; body 65,536/65,537; output
  73,728/73,729.
- **Concatenated messages**: a complete request followed by a second (and garbage), checking
  `consumed` and that the suffix is untouched; **a truncated body at real EOF** tested apart
  from concatenation (Astra §9: a CL parser cannot see the sender's intended boundary).
- **Differential** (no install; h11 is absent on this host): `http.client.HTTPResponse` over a
  socket stand-in for responses; `http.server.BaseHTTPRequestHandler.parse_request` and
  `email.parser` for request heads, on their shared domain, with deliberate differences listed;
  a loopback compatibility run (127.0.0.1, ephemeral ports) of `http.client` ↔ our bytes and
  `http.server` ↔ our client bytes, recorded as compatibility evidence only.
- The driver's protocol: one request per line, hex fields, as rattle-tls's `tlscli`.

## 8. Planted bugs (disposable worktree; `docs/PROOFS.md` records bug | where | caught by)

Mandatory (CONVENTIONS): consumed length off by one; a duplicate field dropped; premature
completion (body one byte short); a HEAD response body parsed; 204 with Content-Length accepted.
Added: Host count check skipped; whitespace before colon accepted; head limit off by one;
resumption from `k` instead of `k − 3` positions (a CRLFCRLF split across fragments missed);
error response with content for HEAD. Each is planted in the implementation (expect a proof
failure) and, separately, in the twin (expect a KAT or differential test failure).

## 9. Risks

- **Proof effort for byte parsers.** Mitigation: a position-based twin (like Verilith's
  `spec.rs`, structure only) whose loops are few generic primitives (`all_in class`,
  `find_byte`, `find_crlf`, `find_head`, `eq_lower`, `decimal`, OWS trims), each proved once;
  the parsers are straight-line code over them.
- **Kernel evaluation cost** for KATs at 8 KB limits: boundary KATs use the twin's limits as
  parameters where needed; full-size boundaries are tested on the executable.
- **Time box (21:00 UTC).** Milestones are committed as they are proved; what remains is
  reported precisely.

## 10. Delegation

Senior workers (Opus 5.5, high effort), briefed with role (Implementing), intent, invariants
and stop lines, reporting to this lead; builds through the same slice lock. W1: `http1_wire`
M2–M4 against the frozen twin, in a worktree (second output base). W2: the Python tests and
differential harness (no Bazel until the driver exists). The lead keeps the twin, the step
lemmas, the engines, the driver and the plants.

## 11. Change requests (WORKSTREAMS "Changes affecting running workstreams")

- **E-1 (I3, PROFILE "Origin responses").** I3 fixes the error response as
  `error_response e`, but RFC 9110 §6.6.1 requires `Date` on 4xx from an origin with a clock,
  and the engine has none. Proposal: `error_response e head date`, `date` an IMF-fixdate given by
  F at connection start (empty = omitted); `head` drops content for a HEAD request (RFC 9110
  §9.3.2 MUST NOT). F supplies the date. Implemented with the parameter; reversible.
- **E-2 (PROFILE deviations).** Declare under D-H3: the client refuses obs-fold in responses
  (RFC 9112 §5.2 asks a user agent to replace it with SP) and requires `HTTP/1.1` status lines;
  the server answers another HTTP version with 501 rather than 505.

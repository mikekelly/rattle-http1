# Workstream E: plan

20 December 2026, **revision 2** (after Astra's plan review of revision 1, `9eef202`;
docs/REVIEWS.md E-R1), **with the amendments of the conformance review E-R2** (marked "E-R2"):
the client's Transfer-Encoding classification, 205, the outgoing field rules, date names and the
authority bound. Workstream E of the rattle-cat / rattle-http programme: the bounded
HTTP/1.1 request and response profile of `rattle-http/docs/PROFILE.md` (revision 4), as an AnTT
twin, proved Rattle parsers and serializers, and the client and server I3 engines
(`rattle-http/docs/INTERFACES.md` I3). Repository `rattle-http1`, Bazel module
`rattle_http1`, MIT (Mike Kelly 2026), layout and house style of `rattle-tls`.

Inputs: the programme's planning notes ("HTTP implementation notes", "Freeze a small profile before
coding", "Proof order and source map" steps 1–3, the HTTP library map); Astra's programme review
(its verdict, §9, §10, §3 I3); the frozen Wave 0 package
(PROFILE rev. 4, INTERFACES rev. 3 + W0-D2-1, THEOREM, CONVENTIONS, MANIFEST, WORKSTREAMS "E",
DECISIONS); RFC 9110 and RFC 9112. Nothing in this plan is claimed as built: the claims
table (`docs/CLAIMS.md`) is the record of what is.

**Names as built** (amended 21 December 2026, roadmap item 7). The plan's working names differ
from the built API in four places, now marked in the text: `Server::new` / `Client::new` are
built as `Server::open` / `Client::open`; `write_completed(k)` as `written(k)`; the actions
`Request r` and `Response resp` as `Dispatch r` and `Deliver resp` (`engine/src/lib.rt`,
`rfc9112/specs/Engine.antt`).

**Scope cuts (frozen by PROFILE, restated).** Origin-form only; GET, HEAD, POST; no chunked
coding, trailers, `Expect`, `Upgrade`, persistence or pipelining; one request per connection and
one outstanding request; the client refuses 1xx and close-delimited bodies. No sockets, TLS,
clocks or entropy in any crate here (the adapter is F's). No layer algebra (Astra §10).

## 1. Repository and build

| Crate (Bazel target) | Kind | Contents |
|---|---|---|
| `rfc9112` (`//rfc9112`) | twin, AnTT only | `specs/Bytes.antt` (limits, classes, scans), `specs/Message.antt` (model, head grammar, `parse_request`, `parse_response`, EOF), `specs/Encode.antt` (serializers, send predicates, E's own responses), `specs/Engine.antt` (the step functions). `lemmas/`: facts that cite no goal. |
| `rfc9112kats` (`//rfc9112/kats`) | AnTT only | known answers by kernel evaluation (`refl`) |
| `http1_wire` (`//wire`) | Rattle | scans, head and fields, `parse_request`, `parse_response`, `encode_request`, `encode_response`, `error_response` |
| `http1_engine` (`//engine`) | Rattle | `Server` and `Client` I3 engines |
| `http1cli` (`//cli`) | proved whole program | the test driver; its verdict links the libraries |

Rattle 3237c1496 by `local_path_override(path = "../rattle/rattle")` (compiler SHA-256
`f33002fb…`); no other module dependency. Every Bazel command runs through
rattle-http's `tools/slice-lock` (one build at a time on a fixed set of CPUs); one output base for the main checkout, at most
one more for a worker worktree, expunged at handoff.

**Configuration.** `Server::new(auth, date)` and `Client::new(auth)` (built as `Server::open` and
`Client::open`) take the authority bytes
that `Host` must equal and (server) the connection's IMF-fixdate. F builds `auth` from its
`DnsName` and port, so E needs no `rattle_http_shared` dependency (no I0 change). `new` refuses
(returns `None`) unless `auth` is `host ":" port` over lower-case letters, digits, `-` and `.`,
the host at most 253 bytes (E-R2 S5), with 1–5 port digits, and `date` has the IMF-fixdate shape
(29 bytes, RFC 9110 §5.6.7: day-name `Mon`…`Sun` (E-R2 S1) `, ` 2DIGIT SP month `Jan`…`Dec` SP
4DIGIT SP 2DIGIT `:` 2DIGIT `:` 2DIGIT ` GMT`). The value of the date is
F's (A-CLK).

## 2. The message model (twin `specs/Message.antt`)

Bytes are `List ℕ`, each below 256. A field is `(name, value)`: the name exactly as received
(case kept), the value without its leading and trailing OWS (RFC 9112 §5.1). Fields are kept
**all, in received order, repeated ones included** (RFC 9110 §5.3); `Host`, `Content-Length` and
`Connection` stay in the list.

```
data Method   = GET | HEAD | POST
record Request  { method; target : List ℕ; fields : List Field; body : List ℕ }
record Response { status : ℕ; reason : List ℕ; fields : List Field; body : List ℕ }
data Code     = BadRequest | ContentTooLarge | UriTooLong | FieldsTooLarge | NotImplemented | ServerError
data ReqOutcome  = ReqIncomplete | ReqComplete Request ℕ | Refused Code Bool | ReqTruncated
data Failure     = Malformed | TooLarge | Unsupported | Truncated
data RespOutcome = RespIncomplete | RespComplete Response ℕ | RespFailed Failure
```

`Refused c h`: `h` is true exactly when the received bytes begin with `HEAD SP` (an unambiguous
HEAD, recognised before any other check), so that E's error response carries no content (RFC
9110 §9.3.2) while keeping the Content-Length of the GET form of that error. `ReqTruncated` and
`RespFailed Truncated` arise only at EOF.

**Connection-specific fields** (RFC 9110 §7.6.1; PROFILE "Fields"). The connection options are
the elements of every `Connection` line, in order (a comma list; empty elements allowed; each
element a token, else the head is invalid). `connection_specific opts name` holds when the name
(case-insensitive) is `connection`, `keep-alive`, `proxy-connection`, `te`, `transfer-encoding`,
`upgrade` or one of the options. `end_to_end r` and `connection_fields r` are the two ordered
filters; the request keeps the original list. Only `close` has a meaning here.

## 3. The framing algorithm and dispositions (frozen; Astra-reviewed at `9eef202`, revised)

**What each limit counts** (PROFILE "Size limits"; each applies to the current message only):

| Limit | Value | Counts |
|---|---|---|
| Target | 2,048 | raw target octets, query and percent triplets included |
| Request line / status line | 2,100 / 512 | the whole line with its separating spaces, CRLF excluded |
| Field line | 4,096 | raw name, colon and untrimmed value with its OWS, CRLF excluded |
| Field count | 32 | physical field lines, repetitions included; not the start line or the final empty line |
| Head | 8,192 | every octet through the terminating CRLF CRLF |
| Body | 65,536 | the framed payload only |
| Output (server queue, client request) | 73,728 | the whole encoded message |

**Head end.** `head_end buf` is the least `e` with `4 ≤ e ≤ min(|buf|, 8192)` and
`buf[e-4..e] = CR LF CR LF`. If there is none: `|buf| ≥ 8192` decides `431` (client
`TooLarge`); otherwise *incomplete*. Only CRLF ends a line (RFC 9112 §2.2's MAY for bare LF is
not taken: a head delimited only by bare LF never ends, and is `431` at 8,192 bytes or
`Truncated` at EOF); a leading empty line is not skipped (§2.2's SHOULD is not taken; the empty
request line is `400`). A bare CR or LF inside a line falls to the class checks. The start line
is `[0, l₀)`, `l₀` the first CRLF; field lines follow, each ending at the next CRLF, until only
the final CRLF is left.

**Server, `parse_request auth buf`.** Four stages; within a stage, rows in order; the first
failing row decides. Mixed faults are therefore decided by this order (e.g. an over-long target
on an over-long line is `414`; an unsupported method with an oversized body is `501`; a
malformed line 5 of 40 lines is `400`, a valid head of 33 lines `431`).

| # | Stage | Check | Outcome |
|---|---|---|---|
| 1 | 1 head | no head end within 8,192 and `|buf| ≥ 8192` | `431` |
| 2 | 1 | request line is not `method SP target SP version`: exactly two SP, a non-empty token method (RFC 9110 §5.6.2, §9.1), a non-empty target, `HTTP/` DIGIT `.` DIGIT (RFC 9112 §2.3, §3) | `400` |
| 3 | 1 | `|target| > 2048` (RFC 9112 §3 MUST 414) | `414` |
| 4 | 1 | `|request line| > 2100` (below §3's recommended 8,000: PROFILE's strict choice) | `400` |
| 5 | 1 | field lines in order: index ≥ 32 → `431`; length > 4,096 → `431`; first byte SP/HTAB (obs-fold, or whitespace after the start line: §2.2, §5.2, rejected) → `400`; no `:`, empty name, or a non-tchar name byte (covers whitespace before the colon, §5.1 MUST 400) → `400`; a trimmed-value byte outside HTAB, SP, 0x21–0x7E, 0x80–0xFF (RFC 9110 §5.5) → `400` | as stated |
| 6 | 1 | version ≠ `HTTP/1.1` | `501` (valid HTTP/1.x outside the profile; RFC 9110 §15.6.6's 505 is outside I3's set, recorded in E-2) |
| 7 | 2 valid | target invalid for the method (below) | `400` |
| 8 | 2 | `Host` lines ≠ 1, or the value ≠ `auth` byte for byte (§3.2 MUST for the count; a mismatching and an invalid Host are both `400`, frozen) | `400` |
| 9 | 2 | `Content-Length` and `Transfer-Encoding` both present (§6.1, §6.3 rule 3) | `400` |
| 10 | 2 | more than one `Content-Length` line, or its value not `1*DIGIT` (strict: identical repeats and lists refused) | `400` |
| 11 | 2 | `Transfer-Encoding` list invalid (an element not a token, or no element), or `chunked` not the last coding, or more than once (§6.3 rule 4 MUST 400; §7.1) | `400` |
| 12 | 2 | a `Connection` or `Expect` element not a token, or an `Upgrade` element not `token ["/" token]` (RFC 9110 §7.6.1, §10.1.1, §7.8) | `400` |
| 13 | 3 profile | method not GET/HEAD/POST | `501` |
| 14 | 3 | target not origin-form (a valid absolute-form) | `501` (D-H1) |
| 15 | 3 | `Transfer-Encoding` (valid, chunked last), `Expect` or `Upgrade` present | `501` (in that order) |
| 16 | 4 body | `Content-Length` > 65,536 (decimal capped at 65,537, leading zeros allowed) | `413` |
| 17 | 4 | `|buf| < e + cl` | incomplete; otherwise `ReqComplete {method, target, fields, body = buf[e, e+cl)} (e + cl)` |

**Targets (row 7), by method** (RFC 9112 §3.2): CONNECT needs authority-form, OPTIONS may use
`*`, the rest origin- or absolute-form.
- origin-form: `/` then bytes of `pchar ∪ {/, ?}` with every `%` followed by two hex digits
  (validated, never decoded);
- asterisk-form: exactly `*`, valid only for OPTIONS;
- authority-form, only for CONNECT: bytes of `unreserved ∪ sub-delims ∪ {:, [, ]}` with valid
  percent triplets, containing `:` followed by 1*DIGIT at the end;
- absolute-form, for any method but CONNECT: `ALPHA *(ALPHA / DIGIT / + / - / .)` `:` then
  bytes of `pchar ∪ {/, ?, [, ]}` with valid percent triplets (so no fragment);
- anything else is invalid. **Narrower than RFC 3986** (E-3): the inner grammar of authorities
  and hier-parts is not checked, so some invalid absolute- or authority-form targets get `501`
  rather than `400`; neither is ever accepted.

Request bodies without `Content-Length` are empty (§6.3 rule 7). GET and HEAD with a declared
body are framed and accepted. The `TE` request field (not `Transfer-Encoding`) and `Trailer` are
ordinary fields (no trailers can follow without chunked). **E-3** also narrows rows 11–12: a
transfer coding with parameters, and an expectation with parameters, are refused as `400`
rather than distinguished.

**Client, `parse_response m buf`** (m = the outstanding request's method; RFC 9112 §6.3 rule 1
for HEAD, 1xx, 204 and 304):

| # | Check | Outcome |
|---|---|---|
| 1 | no head end within 8,192 and `|buf| ≥ 8192` | `TooLarge` |
| 2 | status line not `HTTP/` DIGIT `.` DIGIT SP 3DIGIT SP reason, reason bytes HTAB, SP, 0x21–0x7E, 0x80–0xFF (the second SP required, RFC 9112 §4) | `Malformed` |
| 3 | status line > 512 | `TooLarge` |
| 4 | version ≠ `HTTP/1.1` (strict) | `Unsupported` |
| 5 | code < 100 or > 599 → `Malformed` (RFC 9110 §15); 1xx → `Unsupported` (D-H3) | as stated |
| 6 | field lines as server row 5 (obs-fold refused: E-2) | `TooLarge` / `Malformed` |
| 7 | `Content-Length` with `Transfer-Encoding`; repeated or non-`1*DIGIT` `Content-Length`; a `Transfer-Encoding` or `Connection` list with a non-token element; `204` with `Content-Length` or `Transfer-Encoding` (RFC 9110 §8.6, RFC 9112 §6.1) | `Malformed` |
| 8 | `Transfer-Encoding` present (a valid list, whatever its last coding: E-R2 S4) | `Unsupported` |
| 9 | m = HEAD, or 204, or 304 | complete at `e`, empty body, whatever the fields declare |
| 10 | no `Content-Length` (close-delimited, D-H3) | `Unsupported` |
| 11 | `Content-Length` > 65,536 | `TooLarge` |
| 12 | `|buf| < e + cl` | incomplete; otherwise `RespComplete {…, body = buf[e, e+cl)} (e + cl)` |

`Upgrade`, `Expect` and `Trailer` in a response are ordinary fields (no framing effect).
`Content-Length: 0` on an ordinary response completes at the head.

**EOF** (RFC 9112 §8; PROFILE "EOF"). A decided outcome is unchanged; an incomplete one is
`ReqTruncated` / `RespFailed Truncated`, never complete. Astra §9: a declared body completed by
the bytes that follow it is complete (a CL parser cannot see the sender's intended boundary);
truncation is tested only at real EOF.

## 4. Serializers and send predicates (twin `specs/Encode.antt`)

`serialize_request r` = method SP target SP `HTTP/1.1` CRLF, each field `name: value` CRLF in
order, CRLF, body. `serialize_response m r` = `HTTP/1.1` SP 3DIGIT SP reason CRLF, fields, CRLF,
then the body unless m = HEAD (RFC 9110 §9.3.2: the HEAD response is the GET response's head;
F passes the GET representation, so its Content-Length is right by construction).

**Send predicates (outgoing ⊂ incoming):**

- `request_send_ok auth r`: the bytes parse back, `parse_request auth s ≡ ReqComplete r |s|`
  (which forces method, target, Host = auth, field syntax, Content-Length = |body| or an empty
  body, no Transfer-Encoding/Expect/Upgrade, every limit), at least one `Connection` line, every
  Connection line exactly `close` in any case (repeats allowed), and no `TE` or `Trailer` (E-R2
  S2; responses likewise).
- `response_send_ok m r`: `parse_response m s ≡ RespComplete (head_view m r) |s|`; status not
  304 and below 600 (and not 1xx, which parsing refuses); exactly one `Date` line of IMF-fixdate
  shape; a `Connection: close` line; `Allow` present on 405; no `Transfer-Encoding`, `Upgrade`,
  `Expect`, `Trailer` or `TE`; status 204 → empty body; otherwise `|r.body| ≤ 65,536` and exactly
  one Content-Length equal to `|r.body|` (also for HEAD, where the parse cannot see it), and for
  205 an empty body (E-R2 B1).

`encode_request auth r cap` is `Ok s` exactly when `|s| ≤ cap` and `request_send_ok auth r`
(checked in that order: `NoCapacity` first, then `NotSendable`); `encode_response m r cap`
likewise. The implementation computes `|s|` from the message before building anything (scratch
bounded by `cap`); on `Err` nothing is queued and the queue is unchanged. So every `Ok` satisfies I3's round trips, `parse_request auth (serialize_request r)
≡ ReqComplete(r, |bytes|)` and `parse_response m (serialize_response m r) ≡ RespComplete(head_view m r, |bytes|)`.
Kernel-evaluated witnesses: the I-2 health request and the 200/HEAD/204/405 shapes encode `Ok`.
**Stretch (M7):** syntactic predicates on the *encoded* size imply the round trips (which
messages serialize, independently of the check), request and response.

**E's own responses.** `error_response c head date`: `HTTP/1.1 <code> <reason>`, `Date: date`,
`Content-Type: text/plain`, `Content-Length: n`, `Connection: close`, CRLF, and the fixed body
(the reason phrase and LF, ≤ 32 bytes) unless `head`; n is the body's length either way.
`ServerError` is the 500 that replaces a response the server cannot encode. Each satisfies
`response_send_ok` (KATs).

## 5. Engines (I3) and the step twin (`specs/Engine.antt`)

**Input ownership (revised after E-R1 B5).** While a message is being read, the engine
**consumes every byte it is presented, up to the end of the current message, into its own
bounded message state**: the head bytes so far (≤ 8,192, no copy beyond), then the parsed head
and the body so far (≤ 65,536). So the "previous unconsumed suffix" of I3 is always empty while
reading, and I3's presentation precondition holds for every caller; after a decision, the
unconsumed bytes are the next message's, and the engine never reads them. Every claim is about
the **exact byte stream the engine consumed**, whatever the caller does: no history
precondition, no ghost state. The head end is found by appending one byte at a time and testing
only the last four (no rescan); the head is parsed once; each body byte is copied once.

Spellings are per event: `input(&mut self, buf)`, `eof`, `write_completed(k)` (built as `written(k)`), `respond(&Response)`
(server), `submit(&Request)` (client); each returns `Step { consumed, actions }` and is an
**exact equation with the twin's step**, `(self.new, result) ≡ spec.server_step self.old (Input buf.now)`,
the twin's `server_step` taking an I3 `Event`. `output(&self)` exposes the whole queue: the
exposed prefix is always all of it, so `Write(n)` has n = |queue| and an acknowledgement k must
satisfy k ≤ n.

**Server transition table** (phases: `Read h`, `Body m t fs cl b`, `Dispatched m`,
`Responding`, `Failed f` with f ∈ {Refusal c, Truncated, Misuse}, `Closed`):

| Phase \ event | `Input buf` | `Eof` | `Respond r` | `Written k` |
|---|---|---|---|---|
| `Read h` | append bytes until the head ends or reaches 8,192; then as `Body`, or refuse (queue `error_response`, `[Fail (Refusal c), Write n]`, `Failed`), or `[NeedInput]`; consumed = bytes appended | h = [] → `Closed`, `[Close]`; else `Failed Truncated`, `[Fail Truncated, Close]` | ignored | k = 0 ignored; k > 0 → `Failed Misuse`, `[Fail Misuse, Close]` |
| `Body …` | take min(cl − |b|, |buf|); complete → `Dispatched m`, `[Request r]` (built: `[Dispatch r]`); else `[NeedInput]` | `Failed Truncated`, `[Fail Truncated, Close]` | ignored | as `Read` |
| `Dispatched m` | ignored (consumed 0) | ignored (half-close; the response is still sent) | `encode_response m r OUTPUT_MAX` → queue it, else queue the 500; `Responding`, `[Write n]` | as `Read` |
| `Responding` | ignored | ignored | ignored (one response) | k ≤ |q|: drop k; queue now empty → `Closed`, `[Close]`, else `[Write (remaining)]`; k > |q| → `Failed Misuse`, queue discarded, `[Fail Misuse, Close]` |
| `Failed f` (absorbing) | ignored | ignored | ignored | drop min(k, |q|) of the error response; `[Close]` when this empties a non-empty queue, `[Write (remaining)]` while bytes remain |
| `Closed` (absorbing) | ignored | ignored | ignored | ignored |

**Client transition table** (phases `Idle`, `Read m h`, `Body m st reason fs cl b`, `Done`,
`Failed f` with f ∈ {a `Failure`, Unencodable, Misuse}, `Closed`):

| Phase \ event | `Submit r` | `Input buf` | `Eof` | `Written k` |
|---|---|---|---|---|
| `Idle` | `encode_request auth r OUTPUT_MAX` → queue, `Read r.method []`, `[Write n]`; else `Failed Unencodable`, `[Fail Unencodable, Close]`, nothing queued | buf = [] ignored; else (bytes before any request) `Failed Malformed`, `[Fail Malformed, Close]` | `Closed`, `[Close]` | k = 0 ignored; else `Failed Misuse` |
| `Read m h`, `Body …` | ignored (one outstanding request) | as the server with `parse_response m`; complete → `Done`, queue discarded, `[Response resp, Close]` (built: `[Deliver resp, Close]`); failure → `Failed f`, queue discarded, `[Fail f, Close]` | `Failed Truncated`, `[Fail Truncated, Close]` | k ≤ |q| drop k (`[Write (remaining)]` while bytes remain); else `Failed Misuse`, queue discarded |
| `Done`, `Failed f`, `Closed` (absorbing) | ignored | ignored | ignored | ignored |

**Theorems over the step twin (AnTT, `lemmas/`).** `feed s cs` runs `Input` events, each
presenting the previous unconsumed bytes followed by the next chunk (the I3 adapter, built into
`feed`; by the ownership rule above the unconsumed bytes are empty until a decision).

- **T-STAB.** `parse_request auth p` decided ⇒ `parse_request auth (p ++ s)` is the same; a
  completion `ReqComplete r n` has `n ≤ |p|`. Likewise `parse_response m`.
- **T-AGREE.** For every stream `x` and every partition `cs` of `x` (empty chunks allowed), the
  server's actions on `feed (Server.new auth date) cs` are exactly those of the request outcome
  `parse_request auth x`: `NeedInput`s while incomplete; one `Request r` iff it is
  `ReqComplete r n`, with total consumption n; one refusal with its error response iff it is
  `Refused c h`, with total consumption equal to the bytes of the head read so far; nothing
  after. The client likewise from the state after a successful `Submit r` (parameterised by r),
  with `parse_response r.method`.
- **T-PART (I3).** For every partition `cs` of `x`, the non-`NeedInput` actions, the total
  consumption and the **observable projection** (phase and queue; equal as whole states where
  provable) equal those of `feed s [x]`; hence `Eof` afterwards gives the same actions.
- **T-SUFFIX.** `ReqComplete r n` ⇒ `x = head ++ body ++ rest` with `|head| = e`,
  `|body| = cl` (0 for HEAD/204/304 responses), `n = e + cl`, `r.body = body`; the engine's
  total consumption is n, so the adapter keeps exactly `rest`.
- **T-NODISPATCH.** A refusal, a misuse, `Eof` or `Truncated` never emits `Request`; a refusal
  queues exactly `error_response c h date`; from `Failed` no event emits `Request` or
  `Response`. Client: `Response` only with `parse_response m x ≡ RespComplete resp n`, where m
  is the method of the one submitted request, whose exact serialization was queued (I-2).
- **T-BOUND.** In every phase: head bytes ≤ 8,192; target ≤ 2,048; ≤ 32 fields, each line ≤
  4,096; body ≤ 65,536; queue ≤ 73,728; `auth` and `date` are bounded by `new`'s checks.
- **Cost model (M7, else tested only).** The head is tested once per appended byte (last four
  bytes only), parsed once, and each body byte copied once.

## 6. Milestones (each committed when proved)

| M | Deliverable | Proof target |
|---|---|---|
| M0 | this plan, Astra plan review, REVIEWS.md entry | — |
| M1 | `rfc9112` twin + `rfc9112kats` | `refl` KATs: GET, HEAD, POST with binary body, each disposition row, limits by small instances, status lines, 204/304/HEAD, concatenated messages and suffix, EOF |
| M2 | `http1_wire` request side + response side | exact equations: `parse_request`, `parse_response` and their EOF forms |
| M3 | `http1_engine` read path (`input`, `eof`) for both roles; minimal `http1cli` driver linking M2–M3; boundary, concatenation, EOF and split tests | **first milestone (WORKSTREAMS E)**: checked request and response framing incl. HEAD, 204, EOF and suffix |
| M4 | lemmas T-STAB, T-SUFFIX, T-AGREE, T-PART, T-NODISPATCH | AnTT theorems |
| M5 | `encode_request`, `encode_response`, `error_response`; engine `respond`/`submit`/`write_completed` | exact equations; round trip for every `Ok` |
| M6 | tests in full, differential, planted bugs, README claims, SPEC-REVIEW, PORTING, PROOFS | — |
| M7 | stretch: syntactic serializability; cost model; `connection_specific` implementation | as stated |

Cut order if time runs out: M7, then M5's generality (keep the health request and E's own
responses), then additional non-mandatory plants. What remains is reported as Open.

## 7. Tests (Python, `python3 -I`, stdlib only, on the driver executable)

- **Fixtures** with expected outcomes in one table (`tests/fixtures.py`: bytes, method, expected
  outcome, consumed, suffix): GET `/health`, HEAD, POST with a binary body (all 256 byte values),
  the ACME shapes (a ~14,800-byte JWS POST; a 22,298-byte PEM 200), every disposition row,
  mixed faults, malformed percent triplets, each target form by method, Connection nominations,
  oversized numeric Content-Length, 204/205/304/HEAD responses.
- **Every two-way split of every fixture** (large ones too, batched in one driver process),
  **every three-way split of the small ones**, **random partitions** with empty fragments
  (fixed public seeds), **EOF at every position**.
- **Limits on both sides**: target 2,048/2,049; request line 2,100/2,101 (a 2,048-byte target
  with 42/43-byte unsupported methods: `501`/`400`); status line 512/513; field line
  4,096/4,097; 32/33 fields; head 8,192/8,193; body 65,536/65,537; the output cap with a reduced
  capacity, and the production 500 fallback separately (73,729 is unreachable for a valid head
  plus body).
- **Concatenated messages**, requests and responses (HEAD, 204, 304 followed by another
  response or garbage), with explicit expected consumed lengths and suffix bytes; a truncated
  body at real EOF tested apart.
- **Engine events**: partial acknowledgements, `k > n`, repeated and out-of-phase events,
  terminal absorption, capacity failure, the 500 fallback, early responses.
- **Differential** (no install; h11 is absent): `http.client.HTTPResponse` over a socket
  stand-in for responses, `http.server.BaseHTTPRequestHandler` (configured `HTTP/1.1`, explicit
  lengths) for request heads, on their shared domain with deliberate differences listed; a
  loopback compatibility run on 127.0.0.1, recorded as compatibility evidence only.

## 8. Planted bugs (disposable worktree; `docs/PROOFS.md`: bug | where | caught by)

Mandatory (CONVENTIONS): consumed length off by one; a duplicate field dropped; premature
completion (body one byte short); a HEAD response body parsed; 204 with Content-Length accepted.
Added: Host count unchecked; whitespace before the colon accepted; head limit off by one; the
head-end test skipping a candidate end (a CRLF CRLF split across fragments missed); an error
response with content for HEAD; `chunked` not required last. Each planted in the implementation
(expected: a proof failure) and separately in the twin (expected: a KAT or test failure);
undetected mutations are recorded as Open.

## 9. Risks

- **Proof effort for byte parsers.** A position-based twin (like Verilith's `spec.rs`, structure
  only) whose loops are a few generic scans, each proved once, with invariants of the form
  "spec of the whole ≡ spec of what is left".
- **Kernel evaluation cost** for KATs: small instances; full-size boundaries on the executable.
- **Time box (21:00 UTC).** Milestones committed as proved; the rest reported precisely.

## 10. Delegation

Senior workers (Opus 5.5, high effort), role Implementing, reporting to this lead; builds through
the same lock. W1: `http1_wire` (scans, head, parse_request, parse_response) against the
frozen twin. W2: the fixture table, Python tests and differential harness, then the driver
protocol. The lead keeps the twin, the lemmas, the engines and the plants.

## 11. Change requests (WORKSTREAMS "Changes affecting running workstreams")

**All three approved as built in CR-1** (rattle-http `6b82fbb`): E-1 is I3's `error_response e head date`;
E-2 extends D-H3 and adds D-H4; E-3 is the declared deviation D-H5 (PROFILE revision 5). The
entries below are the proposals as made.

- **E-1 (I3 server, PROFILE "Origin responses").** I3's `error_response e` cannot carry `Date`
  (RFC 9110 §6.6.1, required on 4xx from an origin with a clock; PROFILE on every response) or
  drop content for HEAD (RFC 9110 §9.3.2 MUST NOT). Proposal: `error_response e head date`,
  `date` a validated IMF-fixdate supplied by F at connection start (mandatory), `head` from the
  `HEAD SP` prefix. Affects F (adapter construction).
- **E-2 (PROFILE deviations).** Add under D-H3: the client refuses obs-fold in responses (RFC
  9112 §5.2 asks a user agent to replace it). Record as strict choices (not MUST deviations):
  the client accepts only `HTTP/1.1` status lines; the server answers any other version with
  501 (505 is outside I3's set); leading empty request lines are not skipped (§2.2 SHOULD).
- **E-3 (PROFILE "Dispositions", 400 versus 501).** The split is exact for origin-form,
  asterisk-form, the Transfer-Encoding coding order and the token lists, and narrower than
  RFC 3986/9110 for the inner grammar of absolute- and authority-form targets and for
  parameterised transfer codings and expectations (`501` or `400` respectively where the
  standard would give the other). Neither case is ever accepted or dispatched.

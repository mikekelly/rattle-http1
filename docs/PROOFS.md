# Planted bugs (E, HTTP/1.1)

CONVENTIONS.md, "Twins, mutation and planted bugs": each bug below was planted as an exact patch,
one at a time, in a disposable worktree of this repository at `main` `b410392`, then built,
recorded and restored (`git checkout -- <file>`, tree clean before the next plant). No plant was
committed. Implementation and twin were planted separately.

- **Implementation plants** (`wire/`, `encode/`, `engine/`): `tools/b build //wire:http1_wire`
  (or `//encode:http1_encode`, `//engine:http1_engine`). *Caught by* names the first refusing
  goal as Rattle prints it: the function, then its goal (`returns…` for the contract equation,
  `…-init` / `…-preserved` for a loop invariant), or the hand proof in `*/proofs/*.antt`.
- **Twin plants** (`rfc9112/specs/`): `tools/b build -k //rfc9112/kats:rfc9112kats
  //rfc9112/theorems:rfc9112theorems //engine:http1_engine`, so that the known answers, the
  theorems and the implementations are each checked against the planted twin. *KAT* lists every
  known answer that the kernel refuses; *Theorems* every lemma of `rfc9112theorems` that fails
  (see the note above the twin tables on lemmas that fail only because their proof restates the
  planted text); *Implementation* the first implementation goal that
  then no longer proves (expected for every twin plant: the implementations are proved equal to
  the unplanted twin, so their refusal shows only that the two disagree, not which is wrong).
- **Escapes.** A twin plant that no KAT refuses is a finding, even when a theorem or the
  implementation proof refuses it: the KATs are the only check written from PLAN §3 and the RFC
  independently of both the twin's text and the implementation. Each escape has a suggested KAT
  in `tools/kats.py` form (not added here).
- The earlier workers' plants named in the brief were re-run here (R1–R15, I8b, I1b), except
  "absorb one byte late" (I8b and R12 plant `absorb` instead) and "refusal also dispatching"
  (`refuse` has no request to dispatch; I11a and I11b plant the refusal instead).

## Implementation: `wire/` (`//wire:http1_wire`)

| # | Bug | Patch (one line) | Where | Caught by |
|---|---|---|---|---|
| I1a | consumed length off by one (mandatory) | `…body: body }, e + cl)` → `…, e + cl + 1)` | `parse_request` | proof `parse_request-returns` (`wire/proofs/Lib.antt:138`, the `ReqComplete … (e + cl)` step) |
| I2 | a duplicate field dropped (mandatory) | `Ok(f) => out.push(f)` → push only if `n == 0 \|\| !same(&out[n - 1].name, &f.name)` | `fields` | `fields` goal `lines-preserved` (loop invariant `fields.lines`) |
| I2b | a repeated Content-Length uncounted | `s.lengths += 1;` → `s.lengths = 1;` | `note` | `note` goal `returns-then-named-2` |
| I3a | premature completion, request (mandatory) | `if cl <= buf.len() && e <= buf.len() - cl` → `… + 1 … + 1 - cl` | `parse_request` | proof `parse_request-returns` (`wire/proofs/Lib.antt:135`, `omega` cannot show `e + cl ≤ length B`) |
| I3b | premature completion, response (mandatory) | the same in `parse_response` | `parse_response` | proof `parse_response-returns` (`wire/proofs/Lib.antt:195`) |
| I4 | a HEAD response body parsed (mandatory) | `if is_head(m) \|\| st == 204 \|\| st == 304` → `if st == 204 \|\| st == 304` | `response_checks` | `response_checks` goals `returns-then-lengths-eq0`, `returns-then-cl`, `returns` |
| I5 | 204 with Content-Length accepted (mandatory) | `st == 204 && (0 < s.lengths \|\| 0 < s.codings)` → `st == 204 && 0 < s.codings` | `response_checks` | `response_checks` goal `returns-then-st-eq304` |
| I6 | Host count unchecked | `!(s.hosts == 1) \|\| !same(&s.host, auth)` → `!same(&s.host, auth)` | `request_checks` | `request_checks` goals `returns-then-not-is_origin`, `returns-then-upgrades`, `returns-then-cl`, `returns` |
| I7 | whitespace before the colon accepted | name checked and sliced up to `rskip(Class::Ows, buf, p, c)` instead of `c` | `field_line` | `field_line` goals `returns-then-not-all_in`, `returns` |
| I8a | head limit off by one (8193) | `if buf.len() < 8192 { buf.len() } else { 8192 }` → `8193` | `head_end` | `head_end` goal `search-init` (loop invariant `head_end.search`) |
| I9 | Transfer-Encoding `chunked` not required last | `i.ok && i.chunked == 1 && i.last` → `i.ok && i.chunked == 1` | `te_ok` | `te_ok` goal `returns` |
| I10 | percent triplet hex digits unchecked | `!(2 < b - i && is_hex(…1) && is_hex(…2))` → `!(2 < b - i)` | `uri_ok` | `uri_ok` goal `scan-preserved` (loop invariant `uri_ok.scan`) |
| R1 | status-line limit 513 (re-run) | `if 512 < l0 {` → `if 513 < l0 {` | `response_head` | `response_head` goals `returns-then-not-version_11`, `returns-then-st`, `returns-then-st-lt200`, `returns` |
| R2 | target limit 2049 (re-run) | `if 2048 < s2 - (s1 + 1) {` → `if 2049 < …` | `request_head` | proof `request_head-returns-then-not-version_11` (`wire/proofs/Lib.antt:55`, needs `… ≤ 2048`); `request_head` goal `returns-then-l0` |
| R3 | 33 field slots (re-run) | `let mut room: usize = 32;` → `33` | `fields` | `fields` goal `lines-init` |
| R4 | request-line limit 2101 | `if 2100 < l0 {` → `if 2101 < l0 {` | `request_head` | proof `request_head-returns-then-not-version_11` (`wire/proofs/Lib.antt:55`, needs `l0 ≤ 2100`) |
| R5 | field-line limit 4097 | `if 4096 < len {` → `if 4097 < len {` | `field_line` | `field_line` goals `returns-then-is_ows`, `returns-then-c-p`, `returns-then-not-all_in`, `returns-then-not-all_in-2`, `returns` |

## Implementation: `encode/` (`//encode:http1_encode`)

| # | Bug | Patch (one line) | Where | Caught by |
|---|---|---|---|---|
| I2c | a duplicate field dropped when serializing | `put_field(out, f)` only if `!same(&prev, &f.name)`, `prev = copy(&f.name)` | `put_fields` | `put_fields` goal `each-preserved` (loop invariant `put_fields.each`) |
| R6 | a HEAD response writing its body (re-run) | `if !is_head(m) { put(out, body); }` → `put(out, body);` | `put_body` | `put_body` goal `returns` |
| R7 | capacity `<=` (re-run) | `if (cap as u128) < response_len(m, r)` → `<=` | `encode_response` | `encode_response` goal `returns-then-cap-response_len` |
| R8 | `request_len` one short (re-run) | `method_len(r.method) + 14` → `+ 13` | `request_len` | `request_len` goal `returns` |
| R9 | 304 let through (re-run) | `back && r.status != 304 && o.dates == 1` → `back && o.dates == 1` | `response_ok_on` | `response_ok_on` goal `returns` |
| R10 | Trailer missed (re-run) | `\|\| named(&f.name, &TRAILER)` deleted | `outward_note` | `outward_note` goal `returns` |
| R11 | an error response with content for HEAD (re-run) | `let m = if head { Method::Head } else { Method::Get };` → `let m = Method::Get;` | `error_response` | `error_response` goal `returns` |

## Implementation: `engine/` (`//engine:http1_engine`)

| # | Bug | Patch (one line) | Where | Caught by |
|---|---|---|---|---|
| I1b | consumed length off by one at `Deliver` (mandatory) | `Step { consumed, actions: two(Action::Deliver(…` → `Step { consumed: consumed + 1, …` | `client_body` | `client_body` goal `returns` |
| I8b | head limit off by one (8191) | `… \|\| 8192 <= n` → `… \|\| 8191 <= n` | `absorb` | `absorb` goal `returns-then-n` |
| I11a | refusal without queuing the error response | `let out = error_response(c, head, &date);` → `let out: Vec<u8> = Vec::new();` | `refuse` | `refuse` goal `returns` |
| I11b | refusal without exposing it (`Write` dropped) | `two(Action::Fail(…), Action::Write(n))` → `one(Action::Fail(…))` | `refuse` | `refuse` goal `returns` |
| I12a | `written` accepting k > queue length (server) | `if k <= out.len() {` → `if k <= out.len() \|\| 0 < k {` | `server_written`, `Responding` | `server_written` goal `returns` |
| I12b | `written` accepting k > queue length (client) | the same in the `Read` arm | `client_written` | `client_written` goal `returns` |
| R12 | head-end test on the wrong four bytes (re-run) | `ends_head(h.as_slice(), n)` → `ends_head(h.as_slice(), n - 1)` | `absorb` | `absorb` goals `returns-then-n`, `take-preserved` |
| R13 | consumed off by one at `Dispatch` (re-run) | `Step { consumed, actions: one(Action::Dispatch(…` → `consumed: consumed + 1` | `server_body` | `server_body` goal `returns` |
| R14 | premature dispatch: one body byte missing | `if b.len() == cl {` → `if cl <= b.len() + 1 {` | `server_body` | `server_body` goal `returns` |
| R15 | premature `Deliver`: one body byte missing (re-run) | the same in `client_body` | `client_body` | `client_body` goal `returns` |

## Twin: `rfc9112/specs/Message.antt` and `Bytes.antt` (parsing)

*Theorems*: the lemmas of `rfc9112theorems` that no longer prove ("—": it still proves). A lemma
whose proof restates the planted definition's text fails on any edit to it, so a failure here is
not by itself evidence that the behaviour is checked; where the statement visibly still holds
under the plant this is marked "text only".

| # | Bug | Patch (one line) | Where | KAT | Theorems | Implementation |
|---|---|---|---|---|---|---|
| T1 | consumed length off by one (mandatory) | `(ReqComplete … (e + cl))` → `… (suc (e + cl))` | `finish_request` | `kat-get`, `kat-get-suffix`, `kat-post`, `kat-head-dup`, `kat-pct-ok`, `kat-encode-health`, `kat-client-submit`, `kat-client-feed` | `step-head`, `step-body`, `step-head-pending`; `finish-complete-le`, `finish-not-trunc`, `finish-inv` | `parse_request-returns` |
| T2 | a duplicate field dropped (mandatory) | `with_line (Ok l) (Ok ls) = Ok (l ∷ ls)` → `Ok (cond (dup_next l ls) ls (l ∷ ls))` (`dup_next`: next field has the same name) | `with_line` | `kat-two-hosts`, `kat-te-chunked-twice`, `kat-cl-twice` | — | `prepend-line` (`wire/proofs/Steps.antt`) |
| T3a | premature completion, request (mandatory) | `leb (e + cl) (length buf)` → `leb (e + cl) (suc (length buf))` | `finish_request` | `kat-post-short`, `kat-post-short-eof` | `stab-finish`; `step-head`, `step-body`, `step-head-pending`; `finish-complete-le`, `finish-not-trunc`, `finish-inv` | `parse_request-returns` |
| T3b | premature completion, response (mandatory) | the same in `finish_response` | `finish_response` | **none** (escape E1) | `stab-finish-resp`; `cstep-head`, `cstep-body`, `cstep-head-pending`; `finish-resp-complete-le`, `finish-resp-inv` | `parse_response-returns` |
| T4 | a HEAD response body parsed (mandatory) | `(is_head m \|\| eqb st 204 \|\| eqb st 304)` → `(eqb st 204 \|\| eqb st 304)` | `response_checks` | `kat-head`, `kat-big-cl-head`, `kat-error-431-sendable`, `kat-encode-200-head` | `checks-bodiless` (its statement, "a complete HEAD response has no body", is false) | `response_checks` |
| T5 | 204 with Content-Length accepted (mandatory) | `eqb st 204 && (ltb 0 s.lengths \|\| ltb 0 s.codings)` → `eqb st 204 && ltb 0 s.codings` | `response_checks` | `kat-204-cl` | `checks-bodiless` (text only) | `response_checks` |
| T6 | Host count unchecked | `not (eqb s.hosts 1) \|\| not (same s.host auth)` → `not (same s.host auth)` | `request_checks` | `kat-two-hosts` | — | `request_checks` |
| T7 | whitespace before the colon accepted | name checked and sliced to `rskip Ows buf p c` instead of `c` | `field_at` | `kat-ws-colon`, `kat-head-refused` | — | `field_line` |
| T8a | head limit off by one (8193) | `min (length buf) HEAD_MAX` → `min (length buf) (suc HEAD_MAX)` | `head_end` | **none** (escape E2) | `head_end-bounds`, `head_end-hit`, `head_end-append-some`, `head_end-append-none`, `head_end-prefix`, `head_end-snoc-hit`, `head_end-snoc-miss`, `head_end-miss` | `head_end` |
| T8b | 431 only from 8193 bytes | `leb HEAD_MAX (length buf)` → `leb (suc HEAD_MAX) (length buf)` | `decide_request` | **none** (escape E2) | `stab-decide`; `step-read-none`, `step-pending`; `decide-complete-le`, `decide-not-trunc`, `refused-facts-o`, `decide-inv` | `parse_request-returns` |
| T9 | `chunked` not required last | `i.ok && eqb i.chunked 1 && i.last` → `i.ok && eqb i.chunked 1` | `te_ok` | **none** (escape E3) | — | `te_ok` |
| T10 | percent triplet hex digits unchecked | `ltb (a + 2) b && is_hex … && is_hex … && uri_n …` → `ltb (a + 2) b && uri_n …` | `uri_n` | `kat-pct-bad` | — | `uri-step` (`wire/proofs/Steps.antt`) |

## Twin: `rfc9112/specs/Engine.antt` and `Encode.antt`

| # | Bug | Patch (one line) | Where | KAT | Theorems | Implementation |
|---|---|---|---|---|---|---|
| T11 | the server refusing without queuing the error response | `(SFailed (Refusal c)) (error_response c h s.date), step taken [ Fail …, Write … ]` → `(SFailed (Refusal c)) [], step taken [ Fail (Refusal c), Close ]` | `refuse` | `kat-server-refuse` | `step-read-none`, `step-head` | `refuse` goal `returns` |
| T12a | `written` accepting k > queue length (server) | `cond (leb k (length s.out))` → `cond (leb k (length s.out) \|\| ltb 0 k)` | `server_written`, `SResponding` | **none** (escape E4) | — | `server_written` goal `returns` |
| T12b | `written` accepting k > queue length (client) | the same in `client_written c (CRead m h) k` | `client_written` | **none** (escape E4) | — | `client_written` goal `returns` |
| T13 | a HEAD response written with its body | `++ cond (is_head m) [] r.body))` → `++ r.body))` | `serialize_response` | `kat-error-400-head`, `kat-error-431-sendable`, `kat-encode-200-head` | — | `serialize_response`, `response_len` |
| T14 | 304 let through | `&& not (eqb r.status 304)` deleted | `response_send_ok` | **none** (escape E5) | — | `response_send_ok`, `encode_response` |
| T15 | Trailer missed as a forbidden field | `\|\| named f.name TRAILER` deleted | `outward_note` | **none** (escape E6) | — | `outward_note` |

## Twin: the escape hunt (limits, row order, checks that no KAT exercises)

Each changes one limit by one, swaps two adjacent rows of PLAN §3 with different outcomes, or drops
one check. X18 is a control (a check that a KAT does exercise).

| # | Bug | Patch (one line) | Where | KAT | Theorems | Implementation |
|---|---|---|---|---|---|---|
| X1 | target limit 2049 | `TARGET_MAX = 2048` → `2049` | `Bytes.antt` | **none** (E7) | — | `request_line-is` (`wire/proofs/Steps.antt`) |
| X2 | request-line limit 2101 | `REQUEST_LINE_MAX = 2100` → `2101` | `Bytes.antt` | **none** (E7) | — | `request_line-is` |
| X3 | status-line limit 513 | `STATUS_LINE_MAX = 512` → `513` | `Bytes.antt` | **none** (E7) | — | `response_head` |
| X4 | field-line limit 4097 | `FIELD_LINE_MAX = 4096` → `4097` | `Bytes.antt` | **none** (E7) | — | `field_line` |
| X5 | 33 field lines | `FIELD_COUNT_MAX = 32` → `33` | `Bytes.antt` | **none** (E7) | — | `fields` |
| X6 | row 4 (line > 2100, 400) before row 3 (target > 2048, 414) | the two `cond`s swapped | `request_line` | **none** (E8) | — | `request_line-is` |
| X7 | HEAD/204/304 row before the Transfer-Encoding row (client) | the two `cond`s swapped | `response_checks` | **none** (E8) | `checks-bodiless` (text only) | `response_checks` |
| X8 | version (501) before the field lines (400/431) | `version_then … (Err f) = HeadRefused (fault_code f)` → `cond v (HeadRefused (fault_code f)) (HeadRefused NotImplemented)` | `version_then` | **none** (E8) | — | `request_head-returns` (`wire/proofs/Lib.antt`) |
| X9 | client: invalid Connection list accepted | `framing_invalid s \|\| not s.conn_ok` → `framing_invalid s` | `response_checks` | **none** (E9) | `checks-bodiless` (text only) | `response_checks` |
| X10 | client: 204 with Transfer-Encoding Unsupported, not Malformed | `(ltb 0 s.lengths \|\| ltb 0 s.codings)` → `ltb 0 s.lengths` | `response_checks` | **none** (E9) | `checks-bodiless` (text only) | `response_checks` |
| X11 | authority-form with an empty port | `&& ltb (rskip Digit buf a b) b` deleted | `authority_ok` | **none** (E9) | — | `authority_ok` |
| X12 | row 16 (413) before rows 13–15 (501) | the `ContentTooLarge` `cond` moved first | `request_profile` | **none** (E8) | — | `request_checks` |
| X13 | client: version (Unsupported) before the status-line limit (TooLarge) | the two `cond`s swapped | `status_line` | **none** (E8) | `head-bodiless` (text only) | `response_head` |
| X14 | a 431 refusal of a HEAD request flagged as not HEAD | `(Refused FieldsTooLarge (head_prefix (take HEAD_MAX buf)))` → `(Refused FieldsTooLarge false)` | `decide_request` | **none** (E2) | `stab-decide`, `step-read-none`, `step-pending`, `decide-complete-le`, `decide-not-trunc`, `refused-facts-o`, `decide-inv` | `parse_request-returns` |
| X15 | Upgrade list validity unchecked | `s.conn_ok && s.expect_ok && s.upgrade_ok` → `s.conn_ok && s.expect_ok` | `request_checks` | **none** (E9) | — | `request_checks` |
| X16 | `TE` not connection-specific | `\|\| named n [ 116, 101 ]` deleted | `connection_specific` | **none** | — | **none: NEITHER** (finding F1) |
| X17 | Connection options matched case-sensitively | `same (lower_all o) (lower_all n)` → `same o n` | `nominated` | **none** | — | **none: NEITHER** (finding F1) |
| X18 | control: `chunked` twice accepted | `eqb i.chunked 1` → `ltb 0 i.chunked` | `te_ok` | `kat-te-chunked-twice` | — | `te_ok` |
| X19 | HEAD_MAX 8193 (the shared constant) | `HEAD_MAX = 8192` → `8193` | `Bytes.antt` | **none** (E2) | `decide-inv`, `decide-resp-inv` | `parse_request-returns` |

## Findings

**Disposition (lead, 20 Dec 17:35 UTC).** Every suggested known answer below (33, including F1's
two) was added to `tools/kats.py` and `rfc9112/kats/lemmas/` in the commit that follows this
record; the crate now has 119 `refl` equations and builds green. W6 checked each one in a scratch
edit against its plant before they were added; the plants were not re-run after the addition.
F1's functions still have no implementation (PLAN M7, Open); their two known answers now check
the twin's definitions.

**F1 (neither).** `options`, `connection_specific`, `end_to_end` and `connection_fields`
(Message.antt; REVIEWS B3 "Fixed in the twin") have no implementation, no known answer and no
theorem: X16 and X17 build green everywhere. Until M7 implements them, a bug there reaches every
consumer that uses the twin's definitions. Suggested KATs (`Requests.antt`; the header needs
`end_to_end, connection_fields` imported):

```python
cf = [(b"Connection", b"close, X-Foo"), (b"TE", b"trailers"), (b"x-foo", b"1"), (b"Keep-Alive", b"5"), (b"Accept", b"*/*")]
out.append(f"pub kat-end-to-end : end_to_end {FS(cf)}\n    ≡ {FS(cf[4:])}\nkat-end-to-end = refl\n")
out.append(f"pub kat-connection-fields : connection_fields {FS(cf)}\n    ≡ {FS(cf[:4])}\nkat-connection-fields = refl\n")
```

**Escapes from the KATs** (each caught only by a theorem or by the implementation proof). The
implementation proof catches them only because the implementation was written independently and
happens to be right: a misreading shared by both would pass. The theorems catch E1 and E2 because
the step twin (Engine.antt) restates the same rule independently; they catch X7, X9, X10 and X13
only through proofs that restate the planted text. Every suggested KAT below was checked in a
scratch edit (not committed): all 33 prove by `refl` on the unplanted twin (the four 8 KiB heads
included, about 5 s for the crate), and each escape plant makes the KAT(s) named against it fail.
Lines in `tools/kats.py` form, in the function the name's file belongs to.

- **E1, premature completion of a response (T3b; mandatory plant).** `kat-200-cut` cuts two
  bytes, so a one-byte-early completion passes.
  `k("200-short", "GET", ok[:-1], "RespIncomplete")`;
  `k("200-short-eof", "GET", ok[:-1], "RespFailed Truncated", eof=True)`.
- **E2, the head limit (T8a, T8b, X14, X19).** No KAT reaches HEAD_MAX. A head of exactly
  `total` bytes, its filler in three `X:` lines (each under FIELD_LINE_MAX):

  ```python
  def pad(total, method=b"GET"):
      n = total - len(head(b"X: \r\nX: \r\nX: \r\n", method=method))
      a, b = n - 2 * (n // 3), n // 3
      return head(b"X: " + b"a" * a + b"\r\nX: " + b"a" * b + b"\r\nX: " + b"a" * b + b"\r\n", method=method), [(b"X", b"a" * a), (b"X", b"a" * b), (b"X", b"a" * b)]
  p, xs = pad(8192)
  k("head-max", p, f"ReqComplete {req('GET', b'/', [(b'Host', AUTH)] + xs, b'')} 8192")
  k("head-over", pad(8193)[0], "Refused FieldsTooLarge false")                              # T8a, X19
  k("head-noend", pad(8193)[0][:8192], "Refused FieldsTooLarge false")                      # T8b, X19
  k("head-noend-head", pad(8193, b"HEAD")[0][:8192], "Refused FieldsTooLarge true")        # T8b, X14, X19
  ```
- **E3, `chunked` not last (T9).** `kat-te-gzip`, commented "chunked not last", has no `chunked`
  at all, so the "chunked once" test refuses it whatever `last` says.
  `k("te-chunked-gzip", head(b"Transfer-Encoding: chunked, gzip\r\n"), "Refused BadRequest false")`;
  responses: `k("chunked-gzip", "GET", b"HTTP/1.1 200 OK\r\nTransfer-Encoding: chunked, gzip\r\n\r\n", "RespFailed Malformed")`.
- **E4, acknowledgement beyond the queue (T12a, T12b).** No KAT or theorem has `Misuse`.
  `pub kat-server-written-over : server_step (server AUTH DATE SResponding [ 1, 2, 3 ]) (SWritten 4) ≡ (server AUTH DATE (SFailed Misuse) [], step 0 [ Fail Misuse, Close ])`;
  `pub kat-client-written-over : client_step (client AUTH (CRead GET []) [ 1, 2, 3 ]) (CWritten 4) ≡ (client AUTH (CFailed Misuse) [], step 0 [ Fail Misuse, Close ])`
  (`Engines.antt`; import `Misuse, client, CWritten`).
- **E5, 304 (T14).** `kat-encode-304` has no Content-Length, so it is refused by the
  Content-Length rule whatever the 304 rule says. With `r304 = resp(304, b"Not Modified",
  [(b"Date", DATE), (b"Content-Length", b"0"), (b"Connection", b"close")], b"")`:
  `encode_response GET {r304} OUTPUT_MAX ≡ Err NotSendable` (`kat-encode-304-cl`).
- **E6, Trailer (T15).** No KAT sends a forbidden field. `encode_response GET {r200 with a
  (b"Trailer", b"X") field added} OUTPUT_MAX ≡ Err NotSendable` (`kat-encode-trailer`).
- **E7, the limits (X1–X5; also the earlier 513 / 2049 / 33 implementation plants, which only the implementation
  proofs refused).** No KAT reaches a size limit.

  ```python
  H, t, v = [(b"Host", AUTH)], b"/" + b"a" * 2047, b"a" * 4093
  k("target-max", head(target=t), f"ReqComplete {req('GET', t, H, b'')} {len(head(target=t))}")
  k("target-over", head(target=t + b"a"), "Refused UriTooLong false")                      # X1
  k("line-max", head(method=b"M" * 42, target=t), "Refused NotImplemented false")
  k("line-over", head(method=b"M" * 43, target=t), "Refused BadRequest false")              # X2
  fl = head(b"X: " + v + b"\r\n")
  k("field-line-max", fl, f"ReqComplete {req('GET', b'/', H + [(b'X', v)], b'')} {len(fl)}")
  k("field-line-over", head(b"X: " + v + b"a\r\n"), "Refused FieldsTooLarge false")         # X4
  fm = head(b"X: a\r\n" * 31)
  k("fields-max", fm, f"ReqComplete {req('GET', b'/', H + [(b'X', b'a')] * 31, b'')} {len(fm)}")
  k("fields-over", head(b"X: a\r\n" * 32), "Refused FieldsTooLarge false")                  # X5
  # in response_kats:
  r = b"a" * 499
  sm = b"HTTP/1.1 200 " + r + b"\r\nContent-Length: 0\r\n\r\n"
  k("status-line-max", "GET", sm, f"RespComplete {resp(200, r, [(b'Content-Length', b'0')], b'')} {len(sm)}")
  k("status-line-over", "GET", b"HTTP/1.1 200 " + r + b"a\r\nContent-Length: 0\r\n\r\n", "RespFailed TooLarge")  # X3
  ```

  The `r` of E8's `status-line-over-http10` is this one.
- **E8, row order (X6, X7, X8, X12, X13).** No KAT has two faults whose rows differ in outcome.
  `k("target-and-line-over", head(method=b"M" * 40, target=b"/" + b"a" * 2060), "Refused UriTooLong false")`;
  `k("http10-bad-field", head(b"X : y\r\n", version=b"HTTP/1.0"), "Refused BadRequest false")`;
  `k("absolute-cl-big", head(b"Content-Length: 65537\r\n", method=b"POST", target=b"http://example.test:8443/x"), "Refused NotImplemented false")`;
  responses: `k("head-chunked", "HEAD", b"HTTP/1.1 200 OK\r\nTransfer-Encoding: chunked\r\n\r\n", "RespFailed Unsupported")`;
  `k("status-line-over-http10", "GET", b"HTTP/1.0 200 " + r + b"a\r\nContent-Length: 0\r\n\r\n", "RespFailed TooLarge")`.
- **E9, checks with no refusing KAT (X9, X10, X11, X15).**
  `k("connect-no-port", head(method=b"CONNECT", target=b"example.test:"), "Refused BadRequest false")`;
  `k("upgrade-bad", head(b"Upgrade: a/\r\n"), "Refused BadRequest false")`;
  responses: `k("connection-bad", "GET", b"HTTP/1.1 200 OK\r\nConnection: close, @\r\nContent-Length: 0\r\n\r\n", "RespFailed Malformed")`;
  `k("204-te", "GET", b"HTTP/1.1 204 No Content\r\nTransfer-Encoding: chunked\r\n\r\n", "RespFailed Malformed")`.

## Counts

| | Planted | Refused by an implementation proof | Refused by a KAT | A theorem lemma fails | Refused by nothing |
|---|---|---|---|---|---|
| Implementation plants | 34 | 34 | n/a | n/a | 0 |
| Twin plants | 37 | 35 (the implementation no longer proves) | 11 | 14 (5 of them text only) | 2 (X16, X17) |

Twin plants no KAT refuses: 26. Of these, 9 make a theorem lemma fail (T3b, T8a, T8b, X14, X19;
X7, X9, X10, X13 text only), 15 are refused only by the implementation proof (T9, T12a, T12b,
T14, T15, X1–X6, X8, X11, X12, X15), and 2 by nothing (F1). The theorem lemmas that fail under
X14 and X19 were not each classified as statement or text; X19 changes the parse and step twins
alike, so its failures are probably text only.

## Later plants (after this campaign)

Each change made after the campaign carried its own plants, applied to the working tree, built
in full, then restored (reported by the worker who made the change; not rerun by W6):

| Change | Bug | Caught by |
|---|---|---|
| `http1_fields` (W7) | `te` removed from the fixed connection-specific names | proof: `connection_specific` goal `returns` |
| `http1_fields` (W7) | Connection options compared case-sensitively | proof: `same_lower` goal `returns-then-c-y` |
| T-BOUND (W8) | E's error response bound lowered to 100 bytes | proof: `error-small-test` |
| E-R2 B1 (WA) | impl: `r.body.len() <= 65536` dropped | proof: `response_ok_on` |
| E-R2 B1 (WA) | twin: `leb (length r.body) BODY_MAX` dropped | KATs `head-body-over`, `head-body-over-cl` |
| E-R2 S2 (WA) | twin: only-`close` Connection lines made trivial | KAT `req-connection-host` |
| E-R2 S2 (WA) | impl: `connections == closes` dropped | proof: `request_ok_on` |
| E-R2 S4 (WA) | twin: response coding back to "chunked last and once" | KATs `chunked-gzip`, `te-gzip`, `te-chunked-twice`, `te-gzip-head` |
| E-R2 S5 (WA) | twin: host ≤ 253 dropped | KAT `open-host-over` |
| E-R2 S1 (WA) | twin: date names back to any letters | KATs `open-date-names`, `-day-case`, `-month-case`, `-day`, `-month` |
| E-R2 S1 (WA) | impl: `day_name` also accepts `Jan` | proof: `day_name` |
| E-R2 S2 (WA) | twin: TE removed from the forbidden names | KATs `te-response`, `req-te-trailers`, `req-te-chunked` |
| E-R2 S2 (WA) | twin: the request forbidden-field check dropped | KATs `req-trailer`, `req-te-trailers`, `req-te-chunked` |
| E-R2 B1 (WA) | twin: 205's empty-body conjunct dropped | KAT `205-cl1` |
| E-R2 S2 for responses (WC) | impl: `connections == closes` dropped from `response_ok_on` | proof: `response_ok_on` goal `returns` |
| E-R2 B3/B4 (WB) | a false lemma in `Events.antt`; a wrong state in `client-mixed` | the theorem crate refuses both |

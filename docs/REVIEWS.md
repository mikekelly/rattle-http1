# Reviews

Independent reviews of workstream E (rattle-http1), and what was done about each finding.

Each review ran as a read-only session of the reviewer, Astra 6.3 (GPT-6.3); its question, event
log and verdict are kept with the programme's review logs, outside this repository. Where a
disposition below cites a section of the README, it means the README of that time: the claims
table, the theorem list and "What is not claimed" are now in [CLAIMS.md](CLAIMS.md), and the build
steps, hashes and test counts in [REPRODUCING.md](REPRODUCING.md).

## E-R1: Astra 6.3 (high), plan review of docs/PLAN.md revision 1

**What was reviewed.** `rattle-http1@9eef202` (`docs/PLAN.md` revision 1), against rattle-http's
frozen package (PROFILE revision 4, INTERFACES I3, WORKSTREAMS E, CONVENTIONS, THEOREM I-2) and
Astra's programme review §9 and §3 I3. **The run:** the read-only `codex exec` of CONVENTIONS.md, 20 Dec
2026 15:25–15:30 UTC. Astra made no changes and ran no builds.

**Verdict:** "Revise. Approve the architecture and the zero-consumption strategy, but correct the
target and framing disposition predicates, implement Connection-option separation, enforce
outbound profile requirements, restore the public I3 input precondition, complete the engine
failure and association contracts, and tighten E-1/E-2 before freezing the twin. Move checked EOF,
suffix preservation and a linked minimal driver into the first milestone."

**Disposition:** `docs/PLAN.md` revision 2 (`5c52f70`), before any twin or code was written; the
twin (`98cfef5`) follows revision 2. Revision 2 had no second Astra pass; the conformance review
at hand-off covers it.

| # | Finding | Disposition |
|---|---|---|
| B1 | Targets: percent triplets unchecked, scheme prefix taken as absolute-form, method-specific forms ignored | **Fixed.** A method-aware classifier (PLAN §3 "Targets"): percent triplets validated (never decoded), asterisk-form only for OPTIONS, authority-form only for CONNECT (ending in `:` 1*DIGIT), absolute-form scheme + URI bytes (no fragment). Astra's table is a set of KATs (`kats/lemmas/Requests.antt`: `pct-bad`, `pct-short`, `absolute-fragment`, `get-star`, `options-star`, `connect`, `connect-path`, `pct-ok`). The inner grammar of authority- and absolute-form is not checked: **E-CR3** (narrower 400/501 contract, never acceptance). |
| B2 | Presence cannot separate invalid from unsupported framing; order | **Fixed.** Four stages (head and structure; validity; profile; body), first failing row decides. Transfer-Encoding is a parsed comma list: `chunked` last and once → 501, otherwise 400 (RFC 9112 §6.3 rule 4); Connection/Expect elements must be tokens, Upgrade `token ["/" token]`. Mixed-fault precedence stated. A mismatching and an invalid Host are both 400 (frozen). The version check (501) precedes stage 2, because stage-2 rules are HTTP/1.1's; recorded in E-CR2. Parameterised codings and expectations are 400 (E-CR3). |
| B3 | Connection-option separation is required | **Fixed in the twin.** `options`, `connection_specific`, `end_to_end`, `connection_fields` (Message.antt) use the fixed names and every Connection option; invalid Connection lists are 400 / Malformed. An implementation function is M7 (stretch); until then consumers use the twin's definitions over the parsed request, which keeps every field. |
| B4 | Serializers could send messages outside PROFILE | **Fixed.** Send predicates (Encode.antt): requests need `Connection: close` and must parse back exactly; responses need one IMF-shaped Date, `Connection: close`, Allow on 405, never 304 or 1xx, no TE/Upgrade/Expect/Trailer, empty 204/205 content, and a Content-Length equal to the body (for HEAD the GET representation's, which F supplies as the body; the engine writes the head only). The date is mandatory and validated at `Server::open`. |
| B5 | `feed` alone does not establish I3's public input contract | **Fixed by redesign.** While reading, the engine consumes every presented byte up to the end of the current message into its own bounded state (head ≤ 8,192, then parsed head and body ≤ 65,536). So no history precondition exists, and every claim is about the exact bytes consumed, for any caller. No cached head is ever paired with other bytes. |
| B6 | The theorem set does not establish I3 or I-2 | **Accepted; restated** (PLAN §5): T-AGREE (feeding any partition yields exactly `parse_request` of the stream; the client from the state after a successful `Submit r`), T-PART with an observable projection, T-SUFFIX as an explicit decomposition, T-NODISPATCH tied to `Step.consumed` and failure, T-BOUND over all retained state, and I-2's association (the client's method is the submitted request's; its exact encoding is what is queued). |
| B7 | Failure, closure and acknowledgement underspecified | **Fixed.** Total transition tables (PLAN §5) transcribed as the twin's `server_step` / `client_step`: `Failed` absorbs and drains only E's error response, with `Close` when drained; the exposed prefix is the whole queue, k > n is `Misuse`; output discarded on client failure; 500 fallback and Truncated representable. |
| S1 | Response framing details | **Fixed.** §6.3 rule 1 cited; 204 with TE is Malformed; 1xx Unsupported (after the status line parses); 205 sent with empty content; Upgrade/Expect/Trailer are ordinary response fields; `ReqTruncated` for requests; Content-Length 0 completes at the head (KAT `cl-zero`). |
| S2 | Limits and counting | **Fixed.** Counting table in PLAN §3; the 2,100/2,101 request-line test uses 42/43-byte unsupported methods; output tested with a reduced capacity; capped decimal with unbounded digits and leading zeros (KAT `cl-max-head`). |
| S3 | Strict choices | **Recorded** in PLAN §3 and `docs/SPEC-REVIEW.md` (leading empty line, bare LF, TE versus Transfer-Encoding, Trailer, the request-line limit below RFC 9112 §3's recommended 8,000, `auth` shape checked at `open`). |
| S4 | Serializer availability | **Partly.** Capacity first, scratch bounded (`encode_*` compute the length before building); the response equation names m; kernel-evaluated witnesses for the health request and 200/HEAD/400/431 shapes (`kats/lemmas/Sending.antt`). The syntactic serializability theorem stays M7. |
| S5 | E-1/E-2 | **Tightened.** E-CR1: date mandatory, HEAD recognised by the `HEAD SP` prefix before any other check (also for 431), Content-Length of the GET form. E-CR2 split into one deviation (client obs-fold) and strict choices. Labelled proposed. |
| S6 | Tests and plants | **Adopted** in PLAN §7–§8 (two-way splits of every fixture, concatenated responses, mixed faults, engine events; the incremental-search plant corrected to a skipped candidate end). |
| N1 | Zero consumption until completion | Superseded by B5's redesign (the engine consumes as it reads; the adapter holds less). |
| N2 | Order of work | **Adopted.** First milestone = checked framing with EOF and suffix plus a linked driver; M7 cut first. |

## CR-1: the orchestrator's rulings on E-CR1–E-CR3 (rattle-http `6b82fbb`, 20 Dec about 17:45 UTC)

**Acknowledged by E.** All three approved as built; no code changes.

- **E-CR1.** INTERFACES.md I3 now reads `error_response e head date` (Date from
  `Server::open(auth, date)`; HEAD writes the head only with the GET form's Content-Length; the
  500 for an unencodable response). E's twin and `http1_encode` already implement exactly this.
- **E-CR2.** D-H3 extended (the client refuses obs-fold and any status line other than
  `HTTP/1.1`); the new **D-H4** covers the server (leading empty lines not skipped; 501 for other
  versions). Declared as deviations, not strict choices. `docs/SPEC-REVIEW.md` cites them.
- **E-CR3.** The coarser 400/501 split is the declared deviation **D-H5**; the README's claims
  table claims the split exact only where PROFILE says so, and cites D-H5. This answers E-R1 B1's
  request for owner agreement.
- **F-CR4.** `slice-lock` now closes fd 9 for the command. E's `tools/b` keeps its own lock
  handling (with `9>&-`), which stays harmless.

## E-R2: Astra 6.3 (high), conformance review of rattle-http1 at `f9e240f`

**What was reviewed.** `rattle-http1@f9e240f` (clean tree) against PROFILE revision 5, INTERFACES
I3 with CR-1, WORKSTREAMS E, CONVENTIONS, THEOREM I-2, PLAN revision 2 and E-R1. **The run:**
read-only `codex exec`, 20 Dec 17:36–17:40 UTC. Astra made no changes; it ran the
existing driver (five test files and 146 in-memory differential checks passed; loopback was
blocked by its sandbox) and did not rerun AnTT.

**Verdict:** "Not conformant for phase-1 sign-off at `f9e240f`": four blocking items (B1–B4). "The
core request framing, incremental ownership strategy, suffix preservation and Input partition
results are sound on review." **Disposition:** every blocking item fixed and proved on `main`
(commits `8e7166b`, `9281c84`, `07bd345`, `03c2343`, `0837a38`); no second Astra pass.

| # | Finding | Disposition |
|---|---|---|
| B1 | A HEAD response could carry a wrong Content-Length (representation > 65,536; 205 with CL 1) | **Fixed** (`9281c84`). `response_send_ok` requires `|body| ≤ BODY_MAX` before the capped comparison, and 205 an empty body with exactly one `Content-Length: 0`. Known answers at 65,536/65,537 and for 205; executable tests in `limits.py`, `scans.py`. Plants A, B, K refused. |
| B2 | The theorem crate was private and not linked by the driver | **Fixed** (`8e7166b`). `rfc9112theorems` and `rfc9112kats` are public and dependencies of `//cli:http1cli`, whose verdict checks them; README names the import paths for F. |
| B3 | Errors-never-dispatch covered only Input events | **Fixed** (`Events.antt`, `AfterFail.antt`, `Open.antt`): no EOF, respond, acknowledgement or submit step dispatches or delivers; failed and finished phases absorb every event; nothing after a `Fail`; for any event list from `server_new`, at most one Dispatch, of the request that the consumed bytes parse to (client likewise). Completeness holds for Input feeds only (EOF or misuse can precede completion), stated in README. |
| B4 | No checked bridge from submission to delivery (I-2) | **Fixed** (`Association.antt`, `Mixed.antt`): a successful submit from `client_new` queues exactly `serialize_request r` with phase `CRead r.method`; legal acknowledgements preserve it; then Deliver q iff `parse_response r.method` of the consumed bytes completes with q, exactly once, also with acknowledgements interleaved. |
| S1 | Date shape accepted any letters | **Fixed** (`9281c84`): day and month names enumerated, case-sensitive (RFC 9110 §5.6.7); calendar validity and the clock are F's (README "not claimed"). |
| S2 | Outgoing requests could carry TE, Trailer, other Connection options | **Fixed** (`9281c84`, `d407c14`): `TE` and `Trailer` forbidden both ways; every Connection line of what E sends, requests and responses, must be `close`. |
| S3 | Connection separation only in the twin | **Fixed**: `http1_fields` (W7, `8904909`) proved equal to the twin; driver command and `tests/connection.py`. |
| S4 | The client called a valid non-chunked Transfer-Encoding Malformed | **Fixed** (`9281c84`): for responses a syntactically valid coding list is Unsupported (D-H3), an invalid one Malformed; request dispositions unchanged. |
| S5 | No hostname bound in `auth_shape` | **Fixed** (`9281c84`): host ≤ 253 bytes; T-BOUND proved for every reachable state (`Bound.antt`, W8), including the date. |
| S6 | E's 431 status line is 44 bytes, PROFILE says "< 40" | **Change request E-CR4** (rattle-http `a70bb7c`), **approved as CR-4** (rattle-http `cd78255`): the generated maximum is "< 48"; the 512 limit is respected; the standard reason phrase stays. |
| S7 | Claims table statuses | **Fixed** in README: the twin's review attributed per review; KATs as proved equations; 400/501 split **Reviewed** with the no-dispatch implication proved; Connection separation **Proved**; cost moved to "not claimed"; the open serializability row names its first goal; mutation counts moved out of the table; "What is not claimed" expanded (raw serializers, date semantics, trace completeness). |
| S8 | Production output boundary untested | **Fixed** (`07bd345`): 73,728 / 73,729 both ways in `limits.py`. |
| S9 | SPEC-REVIEW omissions | **Fixed** in `docs/SPEC-REVIEW.md` (client transfer coding, §6.1 for 204 TE, TE versus Transfer-Encoding, Trailer, Date §5.6.7, GET/HEAD request content, 205 at sender and recipient, the client's limits, the authority shape, bare CR's known answer). |
| N1–N2 | Request twin and Models faithful | No action; README notes `scan_list`'s public `requires` and the raw serializers. |
| N3 | NeedInput placement not characterised | **Proved** (`NeedInput.antt`): exactly one `NeedInput` per Input step before the decision. |
| N4 | The paper step's adapter invariant; early delivery | README states the invariant; `Mixed.antt` covers interleaved acknowledgements and states that delivery discards unsent request bytes (F should drain the request before relying on it). |
| N5 | Evidence corrections | **Fixed**: a response with a 22,298-byte body; `%` tested in the URI classes; every E error response sendable for GET and HEAD (12 known answers), 204 and 405 witnesses. |

## E-R2 re-review: Astra 6.3 (high), focused re-review of the dispositions at `3c13fa5`

**The run:** read-only `codex exec`, 20 Dec 18:31–18:35 UTC. Astra ran the
existing driver's tests (all passed; loopback blocked by its sandbox) and no builds.

**Verdict:** "Conformant with changes at `3c13fa5`. E-R2's four original blockers are resolved
sufficiently for F to proceed against the published contracts and theorems." No blocking items.

| # | Finding | Disposition |
|---|---|---|
| 1 | T-BOUND omits the retained authority; the field bound allows name and value 4,096 each | **Fixed** (W8, `0265028`): `server_bounded`/`client_bounded` include `length auth ≤ 259` (from `auth_shape`, `auth-length`), and `field_bounded` is `|name| + 1 + |value| ≤ 4096`. The theorems from `server_open`/`client_open` need no hypothesis; the four from `server_new`/`client_new` now take `length auth ≤ 259` (stated in the README) |
| 2 | `client-i2-mixed` lacks the cumulative consumption equation | **Fixed** (WB, `a4a21c4`): `MixP` carries `ccons_of m y + F.consumed ≡ ccons_of m (y ++ chunks es)`; `client-mixed` gains consumption and leftover; `client-mixed-complete` and `client-i2-mixed-exact` give, when q is delivered, consumption n with `parse_response r.method (take n x) ≡ RespComplete q n` |
| 3 | The README's description of client traces before the submit is wrong (an empty Input and `Written 0` are ignored in `CIdle`) | **Fixed** (WB, `e588d05`, `Idle.antt`): `client-new-once` for any event list from `client_new` (and `client-open-once`): no delivery, or idle no-ops, the one successful submit of r, then at most one delivery, completed for `r.method` by the bytes consumed after the submit; README wording corrected |
| 4 | PLAN/HANDOFF said "exactly one" `Connection: close`; F's field-filtering obligation missing; 204 exception | **Fixed** (`8ef4dfb`): at least one, every line exactly `close`, repeats allowed; HANDOFF directs F to `http1_fields::end_to_end` before interpreting application fields; 204 and 205 rules stated |
| 5 | E-CR4 (status-line generated maximum) unresolved | **Resolved**: approved as CR-4 (rattle-http `cd78255`), "< 48" |
| 6 | Claims and standards wording | **Fixed** (`8ef4dfb`): the cost row removed from the table (explained under "What is not claimed"); the partition row distinguishes EOF equality from the EOF rule's evidence; review attribution per review; the client's token-only coding grammar; GET/HEAD content at the sender; response Upgrade/Expect/Trailer; `error_response`'s date precondition documented (README, HANDOFF) |
| Note | Two known-answer declarations repeat earlier equations | Recorded: 166 is a count of checked declarations, not of distinct cases |

## CR-9: the final libraries review (Astra), findings 10 and 14

E was reopened for a documentation and script round under the orchestrator's CR-9 rulings.

| # | Finding | Disposition |
|---|---|---|
| 10 | Two claims-table phrases (README rows on errors-never-dispatch and I-2, and the arbitrary-trace bullet) imply stronger trace guarantees than the theorems: arbitrary traces give **at most** one delivery; exactly one needs a successful encoding, admissible acknowledgements and a complete response feed; a failed server still emits `Write`/`Close` while draining its error response | **Fixed** in README: "nothing after a `Fail`" is now "no subsequent dispatch or delivery after a `Fail`", saying that a failed server may still emit `Write` and `Close` while it drains; the I-2 row states **at most one** delivery on any event list from `client_new` (`client-new-once`) and **exactly one** only under its conditions (successful `encode_request`, acknowledgements within the queue, Input chunks completing a response: `client-i2`, `client-i2-mixed-exact`); the arbitrary-trace bullet and the theorem list say the same. No theorem changed. |
| 14 | Reproduction and status records stale: `tools/b`'s lock path, the reproduction commands, HANDOFF's CR-1/CR-4 status, historical against final hashes | **Fixed**: `tools/b` calls the sibling-relative `../rattle-http/tools/slice-lock` (no absolute path; an environment variable picks the CPU set; the fd-9 workaround is gone since F-CR4); the README's "Building and testing" lists the three sibling checkouts, the compiler check, the `user.bazelrc` to create, and the full commands, including the known answers' regeneration check (`git diff --exit-code`); HANDOFF records CR-1 and CR-4 as approved (no change request open) and every removed worktree; the README separates the final-pin driver hash from three historical ones, by revision; REVIEWS E-R2 S6 and the re-review's item 5 record CR-4. |

**Rebuild.** These changes touch no build input. The build was rerun with the new `tools/b` on
another CPU set, 20 Dec 22:23–22:49 UTC: `tools/b build //...` exit 0
(Rattle's own libraries were rechecked, since the CPU set changed the actions' environment); the
driver's SHA-256 is unchanged, `fa092195c4c65910d6105080df20e148584ed5af82e18cb33cff3f5b6ca1cd30`;
`python3 -I tests/run_all.py` 7 of 7 files pass; `python3 -I tools/kats.py` regenerates the
known answers unchanged.

**Since CR-9 (publication).** The README became a landing page: its claims went to
[CLAIMS.md](CLAIMS.md) and its build steps, hashes and test counts to
[REPRODUCING.md](REPRODUCING.md), unchanged in substance. `tools/b` no longer needs rattle-http:
it runs `bazel` directly unless `RATTLE_CPUS` is set. No build input changed.

## Focused review of the roadmap changes, 23 December 2026

Astra 6.3 reviewed `035478dda4948a3703af4dfe3f744a85e7e7af43`, pinned by CAT `e400506`, against its local claims and sources. Astra’s E-R2 re-review covered `3c13fa5`. CR-9 clarified trace claims and reproduction. This independent source review covers the later functional changes. It used local sources and recorded results only.

The engine methods retain their `server_step` and `client_step` equations. Both new `phase` accessors return the modeled phase. `server-reads-feed` and `client-reads-feed_mixed` require the adapter to preserve unconsumed input. `server-exchange` requires a complete request and acknowledgements within the response queue. `respond_queue-is` selects the serialization or fallback 500. `request_sendable-encodes` and `response_sendable-queue` give sufficient conditions only. The request predicate excludes percent triplets.

`client-new-once` allows zero deliveries. `client-i2-mixed-exact` accounts for consumption and suffix on delivery. Early delivery discards the queued remainder. `client-i2-drained` requires successful encoding, full acknowledgement while the response remains incomplete and zero further acknowledged bytes. Transport delivery remains outside these contracts.

The review led to two documentation corrections at this revision. The line numbers refer to the reviewed commit.

- `docs/CLAIMS.md:138` omits the additional `length date ≤ 29` premise of `server-reachable-bounded` from `server_new`. Successful `server_open` supplies both bounds.
- `docs/HANDOFF.md:75` should say `t < |q| = t + k` for a new `Close`. After closure, acknowledging zero emits nothing (`ack_acts`).

The documentation commit records a successful build, seven passing test files and unchanged regeneration at parent `305b8e6`. The reviewer counted 171 known-answer declarations. `docs/PROOFS.md` records five additions catching four previously missed mutations across six plants.

## CR-13 acknowledgement, 23 December 2026

The [I5 observation rule](https://github.com/mikekelly/rattle-http/blob/935ce40cd5472c8e1a3879c0a9a06ccf738dc525/docs/INTERFACES.md)
uses this library's existing completion, response and acknowledgement results.
CAT checks four local HTTPS observations. Delivery on the intended connection,
driver transcription and both socket observations remain outside these proofs.
No HTTP/1.1 contract or implementation changed.

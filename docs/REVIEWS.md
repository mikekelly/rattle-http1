# Reviews

Independent reviews of workstream E (rattle-http1), and what was done about each finding.

## E-R1: Astra 6.3 (high), plan review of docs/PLAN.md revision 1

**What was reviewed.** `rattle-http1@9eef202` (`docs/PLAN.md` revision 1), against rattle-http's
frozen package (PROFILE revision 4, INTERFACES I3, WORKSTREAMS E, CONVENTIONS, THEOREM I-2) and
Astra's programme review §9 and §3 I3. **The run:** `/home/ubuntu/code/rattle/logs/astra-http1-plan/`
(`question.md`, `events.jsonl`, `verdict.md`), the read-only `codex exec` of CONVENTIONS.md, 20 Dec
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

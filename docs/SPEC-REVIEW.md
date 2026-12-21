# The twin against RFC 9110 and RFC 9112

20 December 2026. A review of `rfc9112/specs/` (the twin) against RFC 9110 (HTTP Semantics) and
RFC 9112 (HTTP/1.1), for rattle-http PROFILE.md revision 5, "HTTP/1.1 profile", rechecked against
revision 7 on 21 December 2026: revision 6 (CR-9) extended D-H2 to name `Upgrade` (a request
carrying it gets 501) and D-H4 to declare the 2,100-octet request line, both exactly as the twin
already does; revision 7 changed only D-T9. Each row is a
choice the twin makes where the RFCs leave one, or where the profile narrows them; deviations
from a MUST or SHOULD carry PROFILE's identifier (D-H1–D-H5, CR-1). Reviewer: the E lead, by
reading each definition against the cited section. Astra 6.3 reviewed the plan revision 1 (E-R1),
the twin and the revised tables at `f9e240f` (E-R2), and the dispositions at `3c13fa5` (E-R2
re-review); `docs/REVIEWS.md` has each finding. The known answers (`rfc9112/kats/`) pin each row.

## Message syntax (RFC 9112 §2–§5)

| RFC | What it says | The twin | KATs |
|---|---|---|---|
| 9112 §2.1 | message = start-line CRLF *(field-line CRLF) CRLF [message-body] | `head_end`: the first CR LF CR LF; lines cut at each CRLF (`find_crlf`, `fields_n`) | `get`, `get-cut` |
| 9112 §2.2 | a recipient MAY recognise a bare LF as a line terminator | **Not taken**: only CRLF ends a line; a head delimited by bare LF never ends (431 at 8,192 bytes, Truncated at EOF) | `bare-lf` |
| 9112 §2.2 | a bare CR MUST be treated as invalid or replaced by SP | Invalid: CR is in no class that a line's parts accept (`ctl-value` pins the class with 0x01; `tests/scans.py` checks CR and LF in every class) | `ctl-value` |
| 9112 §2.2 | a server SHOULD ignore at least one empty line before the request-line | **Not taken** (D-H4): the empty request line is 400 | `empty-line-first` |
| 9112 §2.2, §5.2 | whitespace between the start-line and the first field: reject or consume | Rejected (400 / Malformed), as obs-fold | `obs-fold` |
| 9112 §2.3 | HTTP-version = "HTTP/" DIGIT "." DIGIT, case-sensitive | `version_ok` | `bad-version` |
| 9112 §2.3 | a recipient processes a higher 1.x minor as the highest it supports | Server: any version other than 1.1 is 501 (D-H4); client: Unsupported (D-H3) | `http10` (both) |
| 9112 §3 | request-line = method SP request-target SP HTTP-version; exactly single SP | `request_line_ok`: first SP, next SP, the version 8 bytes with no SP | `get`, `line-over` |
| 9112 §3 | a server that receives a request-target longer than it wishes to parse MUST respond 414 | 2,048 bytes (PROFILE), 414, checked after the line's structure | `target-max`, `target-over`, `target-and-line-over` |
| 9112 §3 | RECOMMENDED: support request-lines of at least 8,000 octets | **Not taken** (D-H4 since PROFILE revision 6): 2,100 (PROFILE), 400 | `line-max`, `line-over` |
| 9110 §9.1 | methods are case-sensitive tokens | `method_of` by exact bytes; other tokens 501 | `lowercase-method`, `put` |
| 9112 §3.2 | request-target forms by method: origin; absolute; authority (CONNECT only); asterisk (OPTIONS only) | `target_form` by method; percent triplets validated (RFC 3986 §2.1), never decoded; no fragment | `pct-bad`, `pct-short`, `pct-ok`, `get-star`, `options-star`, `connect`, `connect-path`, `connect-no-port`, `absolute`, `absolute-fragment` |
| 9112 §3.2.2 | a server MUST accept absolute-form | **Deviation D-H1**: 501 | `absolute`, `absolute-cl-big` |
| RFC 3986 §3 | the inner grammar of authority and hier-part | **Not checked** (D-H5): absolute-form is scheme `:` URI bytes; authority-form is URI-authority bytes ending in `:` 1*DIGIT | — |
| 9112 §3.2 | a server MUST respond 400 to a request lacking Host or with more than one, or an invalid Host | Exactly one Host line, its value byte-equal to the configured authority, else 400 (a mismatching Host is also 400; PROFILE) | `no-host`, `two-hosts`, `host-mismatch` |
| 9112 §4 | status-line = HTTP-version SP status-code SP [reason-phrase] | `status_line_ok`; the second SP required even for an empty reason | `empty-reason`, `no-reason-sp` |
| 9110 §15 | status codes 100–599; a client MUST understand the class of an unknown code | outside 100–599 Malformed; 1xx Unsupported (D-H3) | `600`, `100` |
| 9112 §5.1 | no whitespace between field name and colon; a server MUST reject with 400 | the name must be all tchar | `ws-colon` |
| 9112 §5.1 | OWS around the value is excluded | `value_start`, `value_end` (`skip`, `rskip` over SP and HTAB) | `head-dup` |
| 9112 §5.2 | obs-fold: a server MUST reject (400) or replace; a user agent MUST replace before interpreting | Rejected at both ends; at the client a **deviation** (D-H3) | `obs-fold` (both) |
| 9110 §5.5 | field-content = field-vchar with SP/HTAB inside; CR, LF, NUL invalid | value bytes HTAB, SP, 0x21–0x7E, 0x80–0xFF | `ctl-value` |
| 9110 §5.3 | repeated field lines combine in order; their order is significant | every field line kept, in order, case of the name as received | `head-dup` |
| PROFILE | field line 4,096; 32 lines; head 8,192 (431 / TooLarge) | `field_at`, `fields_n` (the first offending line decides), `head_end` | `field-line-*`, `fields-*`, `head-*` |

## Framing (RFC 9112 §6, RFC 9110 §8.6)

| RFC | What it says | The twin | KATs |
|---|---|---|---|
| 9112 §6.1 | Transfer-Encoding with Content-Length: a server MAY reject (400) and MUST close | 400 / Malformed | `te-cl`, `te-gzip-cl` |
| 9112 §6.1 | a server MUST NOT send Transfer-Encoding in 1xx or 204 | a 204 with Transfer-Encoding is Malformed at the client | `204-te` |
| 9112 §6.3 rule 4 (responses) | a response whose final coding is not chunked is delimited by closure | the client: a coding list whose elements are all tokens is Unsupported (D-H3: close-delimited and chunked both refused); any other list is Malformed, including RFC-valid parameterised codings (E's token-only element grammar, D-H5's narrowing applied to responses) | `chunked`, `chunked-gzip`, `te-gzip`, `te-invalid` |
| 9110 §10.1.4 | TE (the request field) is not Transfer-Encoding; it is connection-specific | received: an ordinary, connection-specific field; sent: refused (no TE, no Trailer in what E sends) | `req-te-trailers`, `te-response` |
| 9110 §6.6.2 | Trailer announces trailer fields (chunked only) | received: an ordinary field (no trailers can follow without chunked); sent: refused | `encode-trailer`, `req-trailer` |
| 9112 §6.3 rule 4 | a request whose final transfer coding is not chunked: MUST 400 | the Transfer-Encoding list parsed across lines: chunked last and once → 501 (D-H2), otherwise 400; parameterised codings 400 (D-H5) | `te-chunked`, `te-gzip-chunked`, `te-gzip`, `te-chunked-gzip`, `te-chunked-twice` |
| 9110 §8.6 | Content-Length = 1*DIGIT; identical repeats or lists MAY be accepted | **Strict**: one line, 1*DIGIT, leading zeros allowed; repeats and lists 400 / Malformed | `cl-list`, `cl-twice`, `cl-max-head` |
| 9110 §8.6 | a server MUST NOT send Content-Length in 1xx or 204 | a 204 with Content-Length or Transfer-Encoding is Malformed at the client | `204-cl`, `204-te` |
| 9112 §6.3 rule 1 | HEAD responses, 1xx, 204 and 304 end after the head | `response_checks`: body length 0 for HEAD, 204, 304 whatever the fields say; 1xx refused | `head`, `204`, `304`, `big-cl-head`, `head-chunked` |
| 9112 §6.3 rule 7 | a request with neither is of length 0 | `body_length` 0 | `get` |
| 9110 §9.3.1–2 | content in a GET or HEAD request has no defined semantics; senders SHOULD NOT send it unless directly targeted | received: framed by Content-Length and accepted (the application may ignore it); sent: our client's send predicate does not forbid it, so F must not put content in a GET or HEAD it sends | `post` (framing), `tests/fixtures.py` |
| 9110 §7.8, §10.1.1, §6.6.2 | Upgrade, Expect and Trailer in a response | received by the client as ordinary fields (no framing effect; a 101 is refused as 1xx); never sent by E | `tests/fixtures.py` |
| 9112 §6.3 rule 8 | a response with neither is close-delimited | **Deviation D-H3**: Unsupported | `no-cl` |
| 9112 §8 | incomplete messages | `eof_request`, `eof_response`: an incomplete outcome is Truncated at EOF, never complete | `get-cut-eof`, `post-short-eof`, `200-cut-eof` |
| 9110 §10.1.1, §7.8, §7.6.1 | Expect, Upgrade, Connection lists | elements must be tokens (Upgrade `token ["/" token]`) else 400; Expect and Upgrade present → 501 (D-H2, which names `Upgrade` since PROFILE revision 6, where RFC 9110 §7.8 lets a server ignore it); parameterised expectations 400 (D-H5) | `expect`, `expect-bad`, `upgrade`, `upgrade-bad`, `connection-bad` |
| 9110 §7.6.1 | connection-specific fields: Connection, the fields it nominates, and the fixed set | `connection_specific`, `end_to_end`, `connection_fields`, implemented and proved equal in `http1_fields` | `end-to-end`, `connection-fields`, `tests/connection.py` |

## What E sends (RFC 9110 §6.6.1, §9.3.2, §15)

| RFC | What it says | The twin | KATs |
|---|---|---|---|
| 9110 §6.6.1, §5.6.7 | an origin with a clock MUST send Date in 2xx–4xx; IMF-fixdate = day-name `,` SP date1 SP time-of-day SP GMT, names case-sensitive | every response E sends has exactly one Date of that shape (names enumerated; calendar validity and the clock are F's); E's own error responses use the date given at `open` (CR-1, E-CR1) | `error-400`, `encode-200`, `open-date-*` |
| 9110 §9.3.2 | a server MUST NOT send content in a HEAD response | `serialize_response HEAD` writes the head only, keeping the GET form's Content-Length | `error-400-head`, `encode-200-head`, `encode-wrong-cl` |
| 9110 §15.5.6 | a 405 MUST carry Allow | refused by `response_send_ok` without Allow | `encode-405-no-allow` |
| 9110 §15.3.5–6 | no content in 204 or 205 (a sender requirement) | sent: 204 empty with no Content-Length, 205 empty with `Content-Length: 0`; received: a 205 is framed by its Content-Length like any response (no extra recipient rule) | `204`, `204-cl0`, `205`, `205-head`, `205-cl1`, `205-head-cl1` |
| PROFILE | no 304; at least one `Connection: close` line both ways, and every Connection line exactly `close` (any case); no Transfer-Encoding, TE, Upgrade, Expect or Trailer sent; a representation ≤ 65,536 with its exact Content-Length (for HEAD too) | `response_send_ok`, `request_send_ok` | `encode-304`, `encode-304-cl`, `encode-trailer`, `encode-no-close`, `req-connection-host`, `head-body-over` |
| PROFILE | the client's limits: status line 512, head 8,192, field line 4,096, 32 fields, body 65,536; output 73,728 both ways | `status_line`, `fields_n`, `head_end`, `response_checks`, `encode_*` | `status-line-*`, `big-cl`, `tests/limits.py` |
| PLAN §1 | the configured authority: `host ":" port`, host lower-case letters, digits, `-`, `.`, at most 253 bytes, 1–5 port digits | `auth_shape`, checked by `Server::open` / `Client::open` | `open-host-over`, `open-noport` |

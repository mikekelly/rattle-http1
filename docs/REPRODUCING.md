# Reproducing

How to rebuild rattle-http1, rerun its tests, and compare the result with the recorded hashes.
The verdict is the build's exit status: `bazel build //...` exits 0 only if every crate passes
Rattle's proof check, the 171 known answers and the theorems are checked, and the driver's
verdict holds. File names are paths from the repository root.

## What a checkout needs

- **Two sibling checkouts in one directory**: this repository, and
  [Rattle](https://github.com/anthropics/rattle) at commit
  `3237c1496bb7566637d2bacf51c67d8c984d4e56` in `../rattle` (`MODULE.bazel`'s
  `local_path_override` is `../rattle/rattle`). No other module dependency.
- **Rattle's compiler, built** at `../rattle/rattle/build/rattle`
  ([Rattle's bootstrap](https://github.com/anthropics/rattle/blob/3237c1496bb7566637d2bacf51c67d8c984d4e56/rattle/README.md#building-from-source)).
  Its SHA-256 must be `f33002fbf311d44a0c1d4df229dbcbed5bdb06e401a992fb12f615fdc35747e0`.
- **Bazel** (Rattle pins 9.3.1 in `rattle/.bazelversion`), on x86-64 Linux, and **Python 3** for
  the tests and the known-answer generator (standard library only).

Machine settings are not in git: `.bazelrc` imports an optional `user.bazelrc` (ignored by git)
for settings such as `--jobs` or `--repository_cache`.

## Build and test

```sh
cd rattle-http1
sha256sum ../rattle/rattle/build/rattle      # f33002fbf311d44a0c1d4df229dbcbed5bdb06e401a992fb12f615fdc35747e0
bazel build //...                      # exit 0: every crate, the 171 known answers, the theorems, the driver verdict
sha256sum bazel-bin/cli/http1cli       # the roadmap-branch hash below
python3 -I tests/run_all.py            # 7 of 7 test files on that executable, about 3 s (HTTP1CLI=… for another binary)
python3 -I tools/kats.py && git diff --exit-code rfc9112/kats   # the known answers regenerate unchanged
```

`tests/run_all.py` prints the driver's path and SHA-256, one line per test file (`ok`, the time
taken and that file's last line), and ends with `summary: 7 of 7 test files pass`. It exits
non-zero if any file fails. `tests/differential.py` opens loopback connections on 127.0.0.1.

[PROOFS.md](PROOFS.md) records the planted bugs. To rerun the checks on the
stream lemmas after the verdict build, use

```sh
bazel build //rfc9112/theorems:rfc9112theorems.dev
python3 -I tools/stream_plants.py
```

**`tools/b`, an optional helper.** `tools/b ARGS...` runs `bazel ARGS` and prints only errors,
open goals and the full log's path. If the environment variable `RATTLE_CPUS` is set (a
`taskset` CPU list) and a sibling checkout of
[rattle-http](https://github.com/mikekelly/rattle-http) has `tools/slice-lock`, it runs Bazel
through `../rattle-http/tools/slice-lock "$RATTLE_CPUS" -- bazel ARGS`; otherwise it runs
`bazel` directly. The earlier results used this helper. The stream checks used plain
`bazel` and Python in a shared idle-priority queue with a two-CPU ceiling and
one Bazel job.

## Driver executable hashes

`sha256sum bazel-bin/cli/http1cli`:

| | SHA-256 | Revisions |
|---|---|---|
| **Roadmap branch** | `adf434a4c4cbbc18aaa14fbae690b290bcf1ad2b3e8ae334c1074af6947af837` | `d607f4d` onwards (`Server::phase` / `Client::phase` and the driver's `phase` event). Rebuilt with the same hash at `f80c2f4` and with the stream lemmas on 23 December. |
| **Final pin** (published) | `fa092195c4c65910d6105080df20e148584ed5af82e18cb33cff3f5b6ca1cd30` | `d407c14` to `a2e101b` (the last change to code the driver links before the accessors), from clean builds at `3c13fa5` and `11b6a2f`; rebuilt with the same hash in the CR-9 round (`docs/REVIEWS.md`) |
| Historical | `2afc29ac1f8dd431af6d6dbee63f326c9b35ad409391552e91a330e492cacff4` | `9281c84`–`3110edb` (E-R2 fixes before the response Connection rule) |
| Historical | `bf280e20f8e95bff884eb7e2a635508ee840177a8a9a6655ce58be36b6a7a05e` | `1c03c6e`–`8e7166b` (with `http1_fields`, before the E-R2 fixes) |
| Historical | `5f72893262e7bb5d1e3e653e63e45d4cfb32d2ef2a99b1be776dd170173e5e5a` | `5c517ab`–`f9e240f` (the first driver; reviewed in E-R2) |

## Test counts

On 23 December 2026 the full verdict build of the sources in `304309b` succeeded
on 18 targets, including the driver. All seven files passed with 7,391 checks.
Only `engine.py` changed counts, from 60 on the roadmap branch and 53 at the
earlier final pin.

| Test file | Checks | What |
|---|---|---|
| `fixtures.py` | 356 | 117 request and 61 response fixtures, with and without EOF: GET /health, HEAD, POST with all 256 byte values, a 14,800-byte JWS POST (seed 9112), a 22,298-byte PEM response and a response whose body is 22,298 bytes (seed 9113), every row of PLAN §3's tables, mixed faults, percent triplets, target forms by method, Connection nominations, transfer codings, 204/205/304/HEAD |
| `framing.py` | 3,804 | 117,612 two-way splits (every fixture), 282,610 three-way splits, 2,136 random partitions with empty fragments (seed 20261220), EOF at 117,612 positions, concatenated requests and responses with the suffix checked, a truncated body at real EOF apart |
| `limits.py` | 67 | each limit on both sides (seed 65536), the production output limit 73,728 / 73,729 both ways, HEAD representations at 65,536 / 65,537 |
| `engine.py` | 74 | transitions, configuration, every phase, eight cases for suffixes and EOF, six checks of GET and HEAD exchanges between engines |
| `scans.py` | 2,502 | the byte classes against RFC 9110/3986 for all 256 bytes, every scan, date names, the authority bound, encoders, error responses |
| `connection.py` | 430 | RFC 9110 §7.6.1: 30 hand-written cases and 400 seeded random lists against a model written from the RFC |
| `differential.py` | 158 | `http.client` and `http.server` (HTTP/1.1) on their shared domain, 25 + 84 deliberate differences listed exactly, loopback on 127.0.0.1 both ways |

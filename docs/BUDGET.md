# The budget is real

nginx's answer to memory pressure is the OOM killer: the request that
blew the process's memory is answered by the kernel, with a SIGKILL,
for every connection at once. lobo's answer is a 503 with a name: a
`memory_budget` a request can exceed, deterministically, observably,
and alone. This page is the model, the enforcement contract, the audit
behind it, and the line between what is structural today and what
waits on upstream.

## The model: regions are the substrate

Wolf's memory is region-owned: allocations live in arenas that die
wholesale, and the `003f3cc` design put each request's and each connection's
working set in the serving tree's own frames. The budget's premise is
that per-request memory is *attributable*: you can only refuse a
request for its memory if its memory is its own.

`206f5ab`'s structure audit (target 1) tested that premise and found it
half-true at the current pin:

- Response bodies (the largest per-request allocation) now live in
  per-response `region` blocks in `serve/` and die with their
  response. Before the audit every served body was charged to the
  process ROOT region for the process's whole life
  (`[mem.region.create.3]`: the ambient region is the caller's, and
  nothing up the serve tree had scoped one; lobo had ZERO `region`
  blocks before `206f5ab`).
  Measured: ~290 KB retained per request before, ~24-26 KB after; a
  16 KiB-body drive now costs the same memory as a 16-byte-body
  drive (the `tools/lobo-membudget` differential witness, a gauntlet
  step).
- String work (request heads, parse results, response heads) still
  cannot join a region: the native tier realizes str materializations
  in a process-lifetime root arena, a documented v0 seam in wolf's
  own runtime (`wolf_rt/src/str.rs`), now filed with lobo's numbers as
  wolf-lang#191. Until that pin lands, a long-running lobo retains
  each request's string work; the audit witness names the gap
  on every run and flips to a hard O(1) gate at the fix's pin bump.
- lobo#70 (2026-10-10) corrects the bullet above: wolf-lang#191 closed
  on 2026-09-13 and the flip was never made, because the fix lets a
  string join a region and lobo's serving path scopes none around a
  pass or a request. Counted at the 0.2.26 pin and on wolf-lang trunk
  alike: 2,054 bytes of RSS a keepalive request, 9,941 a connection,
  4.3 KB a 250 ms idle pass (816 MB after 400,000 requests; about
  1.5 GB a day idle), against none for the oracle. The retention is
  lobo's to scope and is filed as lobo#66 with the parity numbers
  that follow from it (docs/PROFILE.md, lobo#70's addendum); the audit's
  named skip still prints wolf-lang#191 until that lane flips it.
- lobo#71 (2026-10-10, lobo#66) scopes them, and the skip is a gate. The
  serving loop runs each pass in `region pass` and each connection
  step in `copy region step` (`src/main.lu`), so a request's strings,
  its parse and its response head die with the step and a pass's
  lists die with the pass; what the loop keeps from one pass to the
  next is stored in place, by index, in tables that are never rebuilt
  on a hot path (the connection table, the generation counts, the
  carry as bytes in a pooled buffer), and the head-and-date memo lives
  in a region of its own that is let go once it passes 1 MiB. Counted
  on the same drive: **4.6 bytes** of RSS a keepalive request (it was
  2,060), **63 to 70** a connection (9,940), **none** idle, with or
  without connections attached (4.3 KB a pass); RSS 6.0 MB after
  400,000 keepalive requests (819 MB). What is left is the runtime's,
  measured with no lobo code and filed: its file table grows 4 bytes
  per `fs_open` and its socket table about 57 bytes per accepted
  connection, neither slot ever reused (wolf-lang#661); a proc that
  is spawned, monitored and joined leaves about 280 bytes
  (wolf-lang#662), which is what a budgeted response still costs,
  since it runs in one. `tools/lobo-membudget` holds all of it as
  hard rows (see Witnesses).

  **What may still grow, by rule.** A call that must grow one of the
  loop's tables is aimed at a region that lives as long as the
  process (`in life { … }`), so each of these is bounded by something
  other than the number of requests: the connection table and the
  carry pool by the most connections ever open (or holding a partial
  request) at once, each carry buffer by the longest carry it ever
  held; the list of parked names by the upstream names the configs
  name; a reload by one generation (its frozen model, its TLS
  material, its log outputs — a reload has never returned its
  predecessor's); an issuance by one `SslConf`; the resolver by about
  three copies of its tables per DNS query (it is replaced whole when
  a query starts, when an answer's bytes arrive and when it settles);
  a draining generation's retirement by one table. With `cert auto`
  on, the renewal daemon is a proc that lives as long as the process
  and frees nothing between checks (one check per
  `cert_check_interval`, a day by default): the one thing left that
  grows with time and not with events; what a check costs was not
  measured.

### The audit method (a deliverable)

`e6c3920` update: the audit no longer has to observe from outside.
wolf-lang#202 landed `region_bytes(r)` and `live_region_bytes()`
([mem.region.account.1/.2]) at pin `0.2.1+dev.e6cf24e`, and lobo reads
them, so the numbers below stopped being estimates. What follows is kept
in full because it is still the *shape* of the audit, and because the
`ps(1)` witness still guards the half the ledger cannot see (the
process root, where at `206f5ab` all string work landed and where since
lobo#71 nothing a request or a pass allocates does). The OUTSIDE
method:

1. `tests/rig/memdrive.lu` drives N keepalive requests over one
   connection (a close before N is a named failure, the keepalive
   half of the witness);
2. `tools/lobo-membudget` samples the server's RSS via `ps(1)` around
   two same-shape drives whose only difference is body size (16 B vs
   16 KiB), and asserts the difference is allocator noise, not bodies;
3. a per-request retention ratchet (< 64 KB/req under a padded-head
   shape) caught lobo-side structural regressions while the string
   half was open; since lobo#71 the three flat-memory rows below it are
   the gate and the ratchet reads 0. Since lobo#73 (the file memo,
   lobo#67) the big body is 48 KiB, over the memo's 32 KiB bound, so
   the differential still measures the per-response region and never
   a kept file.

Probes behind the fix (recorded 2026-08-31, pin addcd7f, macOS/arm64):
a 20k-iteration `region`-wrapped List loop holds 1.5 MB where the bare
loop holds 84 MB (regions work, cross-call included, despite a
misleading W1001, filed as wolf-lang#192); the same loop over str
interpolation holds 666 MB with or without the region (wolf-lang#191,
fixed at 0.2.14: a built string joins the region it is built in).
#192 healed at the `e6c3920` pin: r04 fixed both halves (W1001 gains its
call test, E1010 reads through the error row), so the misleading
diagnostic that made the `206f5ab` probe hard to read is gone.

## The measured numbers

`serve` now reads `region_bytes` inside the per-response and per-chunk
regions the `206f5ab` audit put there, and carries the reading out as
`ReqOut.mem_rt`. The entry high-waters it per generation beside `206f5ab`'s
metered figure. Both are published: `mem-rt-hw` in `lobo status`,
`mem_rt_high_water` in the JSON, `lobo_request_region_bytes_high_water`
at `/metrics`, and the process-wide `live_region_bytes()` as
`live-region-bytes:` / `lobo_live_region_bytes`.

Two numbers, two questions, never subtracted from each other:

| | `mem-hw` | `mem-rt-hw` |
|---|---|---|
| what it counts | bytes lobo DECIDED to admit | bytes the RUNTIME charged the response region |
| who computes it | lobo's admission meter | the region ledger, `[mem.region.account.1]` |
| when it is knowable | BEFORE the bytes are read — which is what makes a pre-admission 503 possible | only after |
| what it rules | the budget | nothing; it reports |
| units | request bytes | implementation-measured per tier |

What the ledger says, measured 2026-09-01, pin `0.2.1+dev.e6cf24e`,
macOS/arm64 (`tests/serve/region_measured.lu` pins the relations;
these are the raw readings behind it):

| response | budget charges | region ledger reads |
|---|---|---|
| an 18-byte file | 18 | **496** native / 288 checked |
| one 64 KiB stream chunk | 65,536 | **1,048,560** native / 1,048,576 checked |
| a HEAD | 0 | **0** |
| a 128 KiB file, streamed | 65,536 (one chunk) | 1,048,560 |
| a 256 KiB file, streamed | 65,536 (one chunk) | 1,048,560 — *the same number* |

Read the last two rows first: doubling the file does not move the
number. That is the O(1)-in-file-size claim `206f5ab` could only argue
from RSS noise, now stated by the runtime as an equality, and it is the
property that makes a long-running lobo's body memory bounded. The
per-chunk region works as designed.

The other side of it: a 64 KiB chunk charges 1 MiB, 16x. Two
multipliers, neither of them a lobo bug:

1. 8x, because a byte buffer is a `List[int]`. `fs_read_chunk`,
   `fs_read_bytes` and `net_read_bytes` all return one machine int (8
   bytes) per byte. 64 KiB of file is 512 KiB of storage.
2. 2x, because the ledger is cumulative by contract.
   `[mem.region.account.1]`: "a reallocation's abandoned buffer stays
   charged; nothing is ever subtracted while the region lives". A list
   grown to 65,536 elements by doubling therefore charges the sum of
   every buffer it ever had: 8+16+…+524,288 ≈ 1,048,568, which is what
   we measure, to the byte.

Filed, not absorbed: wolf-lang#203 (the byte-buffer representation,
with these numbers), and a comment on #187 because the gap bears on
the cap half's units. Until one of them lands, read `memory_budget` as
a POLICY instrument in admitted-request bytes, bounding
what lobo lets in, deterministically, before it is read. It is not a
prediction of RSS, and on the streaming path an operator who reads
`memory_budget 1m` as "about a megabyte of memory per request" is out
by 16x.

`live_region_bytes()` is the process-wide companion, with its own
caveat from the clause: it is not an RSS proxy. The
process-root arena is never counted (through lobo#70 every string a
request built landed there, for want of a region around the request;
since lobo#71 only what the loop keeps does). On an idle lobo it reads 0,
because every response region has died; that is `[mem.region.account.2]`
working, not a broken gauge.

## The fence and the budget

Two different instruments:

- The fence bounds *inputs* before they are read: header sizes,
  body sizes. It answers with the input-shaped statuses nginx answers
  (400/413/414). The fence is nginx-compatible directive by directive.
- The budget bounds *admitted memory* per request: what lobo has
  actually taken in (head bytes, body bytes) plus what it is about to
  materialize to respond (the response body's bytes). It answers 503
  and closes the connection, shedding the memory.

### The fence directives (perimeter, nginx-named)

| directive | contexts | semantics |
|---|---|---|
| `client_max_body_size <size>` | http, server, location† | request body cap → 413. `0` = unlimited (nginx's rule). Default 1m. |
| `large_client_header_buffers <n> <size>` | http, server | `<size>` bounds the request line (→ 414) and each header line (→ 400 "Request Header Or Cookie Too Large"); `n × size` bounds the whole header block (→ 400, same body). Default 4 8k. |
| `client_header_buffer_size <size>` | http, server | parse-clean, `planned`: a read-buffer *tuning* knob, not a fence — the hard bounds above are what lobo enforces; `e1c9d31` (perf) decides whether the small-buffer fast path earns its place. |

† location-level `client_max_body_size` parses and is NAMED inert at
v0 (lint LOBO-L009): limits resolve at http/server level while server
selection is host-blind, the L005 pattern, lifted by the routing
sprint. Bad values are the oracle's own spelling:
`"client_max_body_size" directive invalid value` (probed).

`client_max_uri_length`-class rows: none, because nginx has no such
directive; the request line is bounded through
`large_client_header_buffers`, and lobo matches nginx name-for-name
instead of inventing a fence nginx spells differently.

### The budget directive (lobo-native)

```
memory_budget <size>;    # http or server context; lobo-native (L008)
```

Per-REQUEST admitted-bytes budget under the vhost that serves it.
`0` (or absent) = off. nginx `-t` rejects the directive; adopting it
is the same one-way door as `cert auto`/`log_headers`, linted at load
(the WWS-L-native class). The effective Limits (fence + budget)
FREEZE per generation beside the model: a reload re-resolves them,
and a draining generation keeps serving under its own numbers, the
frozen-model discipline applied to the budget.

What counts against a request: its header-block bytes, its body
bytes (declared or chunk-accumulated), and the response body bytes it
is about to materialize (a whole small file, or one 64 KiB stream
chunk). What does not: the frozen config, listeners, the sinks,
the runtime itself, error-response builds (O(1) small), and the
proxied *upstream response* leg (plaintext upstream responses now stream
in bounded per-chunk memory — a 65,536-byte cumulative head limit,
16,384-byte pre-header buffer, and 64 KiB per-chunk regions — rather than
buffering whole response bodies; HTTPS upstreams still buffer until
streamed).

## Enforcement: deterministic per exceed-site

The rule, written before the code: the fence fires first, the budget
second, at every site. A request over both `client_max_body_size`
and the budget is a 413; the more specific error wins. Then, per
site:

| site | when it checks | over → | notes |
|---|---|---|---|
| `admin` | on the `e6c3920` `/metrics` and `/status.json` endpoint, before the rendered body is written | 503, close | the fifth site, appended (the frozen field keeps its key; the VALUE set widens). The exposition is a response body lobo materializes, so it is charged like one — a scrape that sheds under a tiny budget is CORRECT, and a rig case |
| `region` | `c2b9655`: at the runtime's own region cap — `16 × pow2ceil(budget)` ledger units, `e1c9d31`'s envelope — inside the body proc: the read for a small file, the first chunk for a streamed one | 503, close (small path); close (stream path — the head is on the wire) | the sixth site: the RUNTIME refused, not the meter ([mem.region.cap.3]: the breach is contained at the proc boundary and reaches the join as `fault(alloc-contract)`). `would` reports `budget+1` (a killed proc's charge is unobservable at the join) and the event gains a trailing `cap=<ledger units>` field. **Not reachable from a config since the envelope** — the envelope follows the growth law, so no body the meter admits can cross the cap (the theorem below, asserted over the whole admissible shape space). It is the backstop for a runtime charge the meter does not model, and its witness is the join driven directly in `tests/serve/budget_cap.lu` |
| `head` | after the head is framed and parses clean | 503, close | fences (414/400) precede it; the head was necessarily read to be measured — the fence bounds that over-admission at `n × size` |
| `body` | BEFORE reading a declared (Content-Length) body | 503, half-close drain, close | the budget's strongest moment: refused pre-admission, zero body bytes read; `would` = head + declared length |
| `body-chunked` | while chunks accumulate | 503, half-close drain, close | fence (413) checked against the same running total first; `would` reports `budget+1` — the crossing point (an unread chunked body's true total is unknowable). On the serving loop a `proxy_pass` route's body that had not all come with its head is read by its exchange (lobo#142), under the same check against the same total; the exchange's account carries the site and the loop writes the event |
| `file` | before any response byte is written, from `stat` size | 503, close | whole file ≤ 64 KiB charges its size; a streamed file charges one 64 KiB chunk; HEAD charges nothing; a conditional GET's 304 wins first (it materializes no body) |

A budget 503 always closes the connection (a keepalive would keep the
conn's buffers). The 503 is nginx's
own shape: `503 Service Temporarily Unavailable`, default error body,
`Connection: close`.

Routing is not a charge site: it allocates O(config), not
O(request) (per the contract's site enumeration).

Proxy: the request body is charged at the `body` site before the
upstream leg runs; plaintext upstream *responses* stream in bounded
per-chunk memory (65,536-byte cumulative head limit, 16,384-byte
pre-header buffer, and 64 KiB per-chunk regions) rather than buffering
whole response bodies (HTTPS upstreams still buffer until streamed;
`proxy_buffering` is still `planned`).

TLS: budgets enforce on TLS connections identically (the checks
live in the shared lifecycle), and since lobo#142 a refusal is
reported as on plaintext: a TLS connection is a row of the step loop,
with its access record, its counters and its events.

### Which half is structural today — BOTH (`c2b9655` edition)

The meter admits; the runtime enforces. wolf-lang#204 shipped `region
r(cap: n)` ([mem.region.cap.1-3]) and a breach inside a
proc is contained at the proc boundary, reaching the join as
`fault(alloc-contract)`. lobo consumed them: a budgeted request's
regioned body work runs inside a `spawn proc` (`src/budget`, the
first proc in lobo's request path) under `cap: ledger_cap(memory_budget)`,
and the join maps the reason: normal → the response went out, error
→ the socket broke, `fault(alloc-contract)` → 503 with a name,
`site=region`, any other fault → 500 (a trap contained, where
before it was the process). The measured `region_bytes` reading `e6c3920`
publishes comes back out of the proc through a loopback self-pipe
the entry opens once, because a proc's `normal(value)` is unreadable
at the join and a channel cannot be a proc argument on wolfc
(wolf-lang#219 records the gap).

It was built and the release tier refused to emit it: a `spawn
proc` whose spawner lives in any module but the entry landed its
entry shim outside its object (`func.addr of
@budget.run_small.task0.entry outside this object's subset`, the
#136 shape for a PROC). Filed as wolf-lang#219; wolf-lang#221 fixed it
(the LLVM emitter now declares an out-of-subset `func.addr` referee
by its mangled symbol and lets the linker resolve it, under every
partition, `WOLF_MIDEND=0` included, which is the mode lobo's
gauntlet built in while #146 was open), and the adoption merged at
the 5f99b9f pin. The proof is the gauntlet's own
release step: `wolf build --release src/main.lu` links
`src/budget`'s proc, and every release-binary witness (`lobo-
membudget`, `lobo-signal`, `lobo-resolver`, the differentials) runs
that binary. Since lobo#60 (wolf 0.2.24) that step runs wolf's mid-end
and whole-program phase; from `c2b9655` to lobo#59 it passed `WOLF_MIDEND=0`.

Per lane:

| lane | the cap adoption | how it is known |
|---|---|---|
| native (debug tier) | runs | `tests/serve/budget_cap.lu` (the four relations, the join driven directly), `budget_cap_e2e.lu` (the real server, 200 through the proc, `mem-rt-hw` back through the pipe), `cap_shape.lu` |
| release (the mid-end on since lobo#60; `WOLF_MIDEND=0` before) | runs — #219's fix | the gauntlet's tiers step builds it; `tools/lobo-membudget`'s cap rounds drive the whole budgeted path through a real socket against `target/lobo-release` — since `e1c9d31` that includes the envelope's closure measurement (the `c2b9655` breach serving 200, the meter's 503 beside it) |
| checked — `wolf conform-run --checked` (the UB machine, the corpus runner's lane) | **refuses, by name**: `unsupported` at `mem`, `x-unsupported-construct: "structured concurrency in checked execution (C1 deferred)"` — the machine runs no `spawn`/scope/`select` at all; a proc is refused where every spawn is (the C1 sprint, not a fix) | `//! checked-refuses:` on `budget_cap.lu` and `cap_shape.lu` — the runner ASSERTS the named record, never skips the lane (at v0.2.2 the record was empty: #219's second observation, fixed by wolf-lang#221). Every witness that fires a refusal BEFORE the proc keeps its checked lane (`budget_refusals.lu`, `budget_e2e.lu`, `region_measured.lu`) |
| checked — `wolf run --checked` | runs (it is the NATIVE build under the checked profile, a different machine) | not a corpus lane; stated so nobody bisects it again |
| lupin | runs the shape (`cap_shape.lu`); the serve suite cannot run there (lupin has no fs) | the corpus lane |

The arithmetic (the directive documents it). The cap bounds the
region's LEDGER, which `[mem.region.account.1]` keeps in the tier's
own units, cumulative and high-water. Two factors set it:

- 16×, the per-byte factor. #203 measured lobo's streaming shape
  at sixteen times the payload: 8× because a byte buffer is a
  `List[int]`, 2× because growth's abandoned buffers stay charged.
- `pow2ceil`, the growth factor. The buffer grows by DOUBLING and
  the ledger keeps every abandoned buffer, so a body's charge is set
  by the smallest power of two at or above it, not by the body.

So `ledger_cap(budget) = 16 × pow2ceil(budget)`: the cap envelope.
The first version wrote `budget × 16` from a single measurement; `c2b9655` measured the whole
curve, found the flat envelope false, and routed the decision; this is
its resolution. The spec's own advice is to derive caps from measured
readings rather than payload constants, and lobo publishes the reading
(`mem-rt-hw`) the arithmetic is checked against; when #203 changes the
growth law the exponent changes with the pin, in one place.

The growth law (`c2b9655`'s measurement, unchanged). Measured at the
5f99b9f bump, native tier, `fs_read_bytes` into a fresh capped region
(`tests/serve/budget_cap.lu` pins the relations; these are the raw
readings):

| body bytes N | ledger charge | ÷ N |
|---|---|---|
| 18 | 496 | 27.6 |
| 1,000 | 16,368 | 16.4 |
| **1,024** | 16,368 | 16.0 |
| **1,025** | **32,752** | **32.0** |
| 4,096 | 65,520 | 16.0 |
| 4,097 | 131,056 | 32.0 |
| 40,000 | 1,048,560 | 26.2 |
| 65,535 / 65,536 | 1,048,560 | 16.0 |

The law is `charge(N) = 16 × pow2ceil(N) − 16`: 16× the payload
exactly AT a power of two (where #203 measured, and where the 64 KiB
chunk sits), and up to 32× just past one.

What the envelope changed, and why. Under the first flat `budget × 16`
envelope the law opened a BAND in which the runtime refused a request
the meter had ADMITTED: a 33,000-byte file under `memory_budget 40k`
was admitted (head + 33,000 < 40,960) and then charged 1,048,560
against a cap of 655,360, dying at the join. That is the cap acting as
a SECOND METER with different arithmetic from the first: two numbers
an operator must reconcile, one of them undocumented in their config.
`c2b9655` left the envelope alone and routed the decision, because "what is
the cap FOR" is a campaign question, not a lane's. The answer is
backstop: the meter is the surface an operator configures and
reasons about; the cap exists to contain a runtime charge the meter
does not model, and it should never fire on a shape the meter has
already ruled on.

Making the envelope follow the law delivers that, and the theorem
now holds:

> No body the meter admits can cross the cap. Small path: the
> meter admits only `N ≤ budget`, so `pow2ceil(N) ≤ pow2ceil(budget)`
> and the charge `16 × pow2ceil(N) − 16` is strictly under
> `16 × pow2ceil(budget)`. Stream path: a streamed body is admitted
> only when the meter can charge one 64 KiB chunk, so
> `budget ≥ 65,536`, so the cap is at least 2,097,152, over the
> 1,048,560 a chunk region charges.

It is ASSERTED: `tests/serve/budget_cap.lu` walks
every budget from 1 byte up past the stream threshold and checks the
worst admissible body against the cap at each. And it is MEASURED end
to end: `tools/lobo-membudget` serves the file `c2b9655` measured as
a breach (33,000 bytes under `memory_budget 40k`) and reads back
`mem-rt-hw=1048560` against a cap of 1,048,576, a 200 in full with a
sixteen-unit margin, with NO `site=region` event anywhere in the run.
The 50,000-byte file beside it is still a 503 `site=file`: the meter
refuses it, before any proc is spawned.

Operator rule. Set `memory_budget` to the bytes you are willing to
admit. There is no second arithmetic to reconcile and no
power-of-two footnote. (`c2b9655`'s rule, "set it to at
least the power of two above the largest small file you serve", is
RETIRED by the envelope; a config written to it is still correct, just no
longer necessary.) What the cap costs you is address space the region
may reserve, not bytes it will use: a budget of 40k caps its regions
at 1,048,576 ledger units rather than 655,360, and the ledger is a
count, not an allocation.

Per-CONNECTION budgets (a cap on the conn's carry at accept)
stay the second door: they need the proc boundary to be a
per-connection unit, which is the request stepper's rework, not this
sprint's. Recorded in the ledger (the stepper rework owns it; the cap arm
is no longer gated on anything upstream).

## Observability

- Log event (`f283537` vocabulary, appended, nothing renamed):
  `budget-exceeded gen=<g> site=<head|body|body-chunked|file|admin>
  budget=<bytes> would=<bytes>` at level `error`, through the same
  seam as every generation event (stderr always; the configured
  `error_log` level-gated, text or JSON door). The refused request
  also writes an ordinary access line with `status` 503.
- Status stanza (`cbf52e7` surface, additive; schema stays 1): each
  generation's line gains `mem-hw=<bytes>` (the high-water admitted
  bytes of any single request served under that generation),
  `budget-503s=<n>` (refusals) and, from `e6c3920`, `mem-rt-hw=<bytes>` (the
  MEASURED high water). The stanza head gains
  `live-region-bytes: <bytes>`. JSON: `"mem_high_water"`,
  `"budget_503s"`, `"mem_rt_high_water"`, `"live_region_bytes"`.
  `e6c3920`'s metrics endpoint serves this same object at `/status.json`,
  and the exposition's `lobo_request_admitted_bytes_high_water` /
  `lobo_request_region_bytes_high_water` / `lobo_live_region_bytes`
  carry the same three numbers for a scraper (docs/metrics.md).
- Per hand under `worker_processes N` (`3a9462d`, docs/WORKERS.md):
  the meter, the cap, `live_region_bytes()` and every number above
  live inside the process that served the request, so a
  `memory_budget` of 64k is 64k in EACH of N hands, never 64k across
  them. The master's `lobo status` sums `live-region-bytes` over the
  hands and shows each hand's `budget-503s`; a `/metrics` scrape is
  ONE hand's numbers (`lobo_worker_id` names which).

## Witnesses

- `tools/lobo-membudget`, the audit witness (gauntlet step): bodies
  die per-response (differential drive), the retention ratchet, and
  since lobo#71 the flat-memory gate (lobo#66), three bounds on RSS
  growth after a warm-up of each shape: under 512 KB over 4,000
  keepalive requests, under 512 KB over 2,000 connections of one
  request each, under 128 KB over 10 idle seconds with 16 kept-alive
  connections attached. At lobo#70's trunk the three read 80 MB, 64 MB
  and 320 KB (run 38081745433, red on linux and macOS); after lobo#71
  about 100 KB, 180 KB and 0. The capped server takes the first two
  through its proc under a 4 MB bound (1.6 MB and 0.9 MB, against
  81 MB and 65 MB), the difference being the runtime's per-proc
  residue (wolf-lang#662). No one region carries the property alone:
  with the pass's region removed the memo's region still frees a
  pass's work (the gate stays green, a megabyte more resident), and
  with both removed the first two rows read 21 MB and 12 MB.
  Since lobo#73 the plain server's files are four seconds old before it
  starts, so the three rows run WITH the file memo (lobo#67: a kept
  file is not opened, and the runtime's 4 bytes per `fs_open` stop
  accruing), and a fourth row holds the memo itself: under 512 KB over
  4,000 keepalive requests for a kept 16 KiB file (it reads 0). What
  the memo may hold is bounded twice: 256 entries of at most 32 KiB,
  and the memo region's 1 MiB, at which the table is let go.
- `tests/serve/carry_e2e.lu` (the carry as pooled bytes: a dripped
  head, pipelined requests, rows that move while they hold half a
  head, twelve partial heads at once) and
  `tests/serve/memo_rollover_e2e.lu` (the memo's region let go under
  4,500 misses, every answer checked, the multipart boundary counting
  on across it).
- `tests/serve/file_memo.lu` and `tests/serve/file_memo_e2e.lu` (lobo#73,
  lobo#67): what the file memo admits and what ends a hit, in process
  and through the real server on both tiers beside the oracle.
- `tests/serve/budget_shapes.lu`, pure: limit resolution from config
  (defaults, overrides, `0` semantics, buffer math), the 503 shape.
- `tests/serve/budget_refusals.lu`, in-process round-trips: every
  exceed-site's status, the fence-first interplay both ways, HEAD's
  zero file charge.
- `tests/serve/region_measured.lu`, THE MEASURED witness: a
  small file charges a bounded region, a HEAD charges nothing, two
  stream files of different lengths charge the SAME high water (the
  O(1) claim as an equality), and `live_region_bytes()` returns to its
  entry reading after every response; `[mem.region.account.1/.2]`'s
  relations, never their units.
- `tests/serve/budget_e2e.lu`: the corpus config with a tiny
  budget + a large-header request pins the 503-with-a-name end
  to end: the wire status, the access-log 503, the `budget-exceeded`
  event fields, and the status stanza's counters.
- `tests/serve/budget_cap.lu`, THE CAP witness: the
  budget-off path unchanged, the envelope holding through the proc
  with `mem_rt` back through the self-pipe, the stream path chunk by
  chunk, and the join driven directly to a contained
  `fault(alloc-contract)` with `live_region_bytes()` at baseline.
- `tests/serve/budget_cap_e2e.lu`: the real server under
  `memory_budget 4k`: 200 through the capped proc, `mem-rt-hw`
  non-zero in the status stanza.
- `tests/serve/slow_stream_e2e.lu` (lobo#46): the real server
  under `memory_budget 128k` (and without one) streams a 24 MiB file
  to a client that stops reading, and a second client and `status` are
  answered meanwhile. Since lobo#56 the serving loop does not JOIN the
  streamed body's proc: `budget.start_stream` writes the chunks beside
  the loop and reports the write outcome and the measured high water
  down the loop's stream pipe; the
  loop folds `mem_rt` into the generation when the line arrives, so
  `mem-rt-hw` moves when the stream ENDS, not when its head is written.
  **The stream's chunks are not under the region cap** (budget or
  not), and **past the pool's room a budgeted small body skips its
  proc too**. A proc parked in a runtime wait holds pool workers
  (wolf-lang#570): at the 0.2.22 pin, with streams parked on slow
  clients, the next budgeted request's `run_small` proc never ran and
  the loop waited in its join (the 16-cpu Linux host under `taskset -c 0-3`, and the
  4-vcpu CI runner, run 37173076304). The loop counts its streams
  against `stream_room` and past it writes the small body in a plain
  region, as an unbudgeted one is. lobo#56 measured the room at 0.2.22
  (a budgeted GET / beside N parked streams answers up to N = 0 on 2
  and 4 cpus, 2 on 8, 4 on 12, 6 on 16: `cpus / 2 - 2`). wolf 0.2.24
  fixed the pool's retire rule, and lobo#59 re-measured with the room
  opened (`tests/serve/stream_cap_e2e.lu`'s sweep, downloads read at
  64 KB/s): the proc runs beside up to 6 streams on 1 cpu, 14 on 4,
  62 on 16 (`4·max(cpus, 2) - 2`), and the room is now
  `3·max(cpus, 2) - 2` (4, 10, 46). wolf 0.2.29 removed the pool's
  limit: with the room opened in a measurement build the proc
  ran beside 500 parked streams on 4 cpus (lobo#83,
  `logs/sweep-open29-c4.log`). The room is kept
  where it was, as lobo's own margin: past it the loop never waits in
  a proc's join, which is what a host that refuses another thread
  would otherwise make it do. The meter still rules every site before a byte is
  written, and since the envelope the cap could not fire from a config; what is
  skipped is the backstop, and only while the pool is crowded.
  `run_stream` (capped) stays for callers outside the loop.
- `tests/serve/cap_shape.lu`: the one-module shape on native AND
  lupin (200 rounds, a breach, the next round clean); the checked
  lane's named refusal asserted.
- `tools/lobo-membudget`'s cap rounds (`c2b9655`, re-baselined at `e1c9d31`):
  the release binary under `memory_budget 40k`, with rounds A'/B'
  re-baselined THROUGH the proc (the same two gates), then the envelope's
  closure through a real socket, where the 33,000-byte file `c2b9655`
  measured as a `site=region` breach now serves 200 in full
  (`mem-rt-hw=1048560` against a cap of 1,048,576), the power-of-two
  neighbour beside it serves 200, a 50,000-byte file is refused by
  the METER (503 `site=file`) and NO `site=region` event appears
  anywhere in the run, fifty keepalive requests after it,
  `budget-503s=1` and `mem-rt-hw` in `lobo status`.


## Proxied requests: what the flat row measures

`flat, proxied` retains its **512 KiB RSS-growth bound**, after 400 warm-up
requests. It drives one keepalive client in turn, 400 requests per
connection, against the rig's fixed backend. It is not a 512 KiB total
server-memory budget, a kernel-memory bound, or a bound for arbitrary
concurrency. `os_cpus()` supplies the reported schedulable CPU count;
counting installed CPUs would mislabel a pinned run.

On Linux, the original rigback/memdrive fixture can be measured alone:

```sh
taskset -c 0-3 tools/lobo-membudget --proxy-census
taskset -c 0-7 tools/lobo-membudget --proxy-census
LOBO_MEMBUDGET_PROXY_REQUESTS=60000 tools/lobo-membudget --proxy-census
```

The last command is unpinned. The optional request count is a rig input,
not a daemon setting: 2,000–60,000, in multiples of 400. It preserves the
warm-up, connection shape and 512 KiB bound, and prints the short, 20k
and 60k phases. A drive failure or CPU-query error is red, not a skip.

The master row (four idle hands, the master's RSS across 60 s) starts
with a check of its own, `[membudget-master-start]`: the master's
`worker-started worker=4` line within 10 s. A master that exits first is
red with its exit code and the last 20 lines of its log; one alive
without the line is red with its state and children. A start whose
listener cannot bind its probed port is retried on two new ports, at
most twice, each retry a printed note. The start can be witnessed alone,
N times, with a tally of the outcomes:

```sh
taskset -c 0-3 tools/lobo-membudget --starts 300
```

At frozen pool baseline `f32a1b7`, rebuilt at wolf 0.2.34, the original
fixture's RSS readings were (KiB; totals include warm-up):

| CPUs | 0 | 400 | 2,400 | 20,400 | 60,400 | growth after warm-up |
|---:|---:|---:|---:|---:|---:|---:|
| 4 | 4,592 | 4,992 | 5,004 | 5,008 | 4,968 | −24 |
| 8 | 4,692 | 5,096 | 5,112 | 5,112 | 5,112 | +16 |
| 16 | 4,872 | 5,292 | 5,292 | 5,296 | 5,296 | +4 |

Historical pre-pool source `251b6db`, built with the **same** 0.2.34
compiler/runtime, instead grew 216 / 336 / **2,288 KiB** over that drive
at 4 / 8 / 16 CPUs. Its 16-CPU short row grew 1,316 KiB. This reproduces
#106 without blaming the pin. The persistent pool already bounds work to
one job-reading worker for this sequential shape. A separate 2,400-
request trace observed ten job-buffer-reading TIDs in the historical
shape and one in the persistent pool. Runtime read scratch is per thread;
worker and host-allocator warm-up must not be mistaken for a request's
region retaining its body. The trace does not attribute every retained
byte to scratch alone.

RSS excludes kernel charges. A separate proxy-only cgroup probe, with
backend and driver outside that cgroup, measured this resting CPU curve:

| CPUs | anonymous RSS (KiB) | kernel stack charges (KiB) | page-table charges (KiB) |
|---:|---:|---:|---:|
| 4 | 616 | 128 | 124 |
| 8 | 728 | 192 | 160 |
| 16 | 948 | 320 | 216 |

These are cgroup charges, not a sum to add to RSS; the initial thread may
have been charged before cgroup attachment. Kernel slab charges also
rose during the connection drive, while RSS stayed flat. The census's
`VmPTE` and Threads lines separate page-table/thread growth from user
resident memory; they are not a complete kernel-memory accounting.

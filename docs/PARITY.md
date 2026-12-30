# Parity (W8) — the bar, written before the measurement

Dated 2026-09-08. Everything under *The bar* below was
written BEFORE this sprint ran a single benchmark. The numbers the
repo already held (0.1.0's 1.50x on the close shape and 2.15x on
keepalive, from `04e0840`'s table in `docs/WORKERS.md`) are the reason a
bar is needed, not its input. A sprint that moves the bar does so in
a commit that says why, and any closeout reporting against it names
the bar's date.

The tool that measures the bar as written is
`tools/lobo-parity`. It is NOT a gauntlet step: a number depends on
the box. Its table goes into the ledger at the foot of this page,
dated, host-named, load-quoted.

## Operational deltas

| delta | nginx | lobo | witness |
|---|---|---|---|
| **binary identity** (0.1.6, lobo#110) | replacing the on-disk executable does not change the master's image: a dead worker is replaced by a fork of the old image | before a replacement exec, compares startup device/inode, size and mtime with the path; a change (even identical bytes at a new inode) or unreadable path refuses that slot once at `[emerg]`; survivors keep serving until a restart restores the count | `tests/shell/binary_identity_e2e.lu`; linux black-box oracle row `tests/differential/binary_identity.py`; details in `docs/WORKERS.md` and `docs/CONTROL.md` D5. `control upgrade` is unimplemented |
| **a CR in a field value** | a header line that ends CR CR LF is served, except where the value is a `Host` that holds nothing else, which is a 400 | 400 for any field value that holds a CR, on every path, and the connection closes: RFC 9110 §5.5 has a recipient refuse the message or replace the byte before it processes or forwards it | `tests/serve/field_cr_e2e.lu` |
| **a lone LF or CR in a chunked body's lines** | 400 when the bad line has arrived before the answer; otherwise the path's answer, then the connection closes | the same bodies are refused, and the connection closes. On a path that does not use the body the answer is the path's own (a file 200, a POST to it 405) unless the body's end has arrived with the head; a proxied path answers 400 | `tests/serve/line_ends_e2e.lu`, `tests/serve/frame_lines.lu` |
| **what a chunked body counts against `client_max_body_size`** | its data | its data, extensions and trailers: RFC 9112 §7.1.1 asks for a limit on extensions, and this is it. A body whose extensions or trailers pass the limit is a 413 | `docs/ARCHITECTURE.md`, `tests/serve/discard_scan.lu` |
| **a space or tab before the `;` of a chunk extension** | served | 400 on a proxied path, and on any path when the whole body came with the head; RFC 9112 §7.1.1 allows it, and lobo is to follow | open |
| **a time no wait can be** | `-t` takes a time up to 9223372036854775807 milliseconds | `-t` refuses one past 4611686018427387903 milliseconds as an invalid value: a time is added to a clock reading, and that leaves room for it | `tests/config/number_fit.lu` |

## The bar

### The workload — the differential's own

- One static file, 1 KiB (sixteen 64-byte lines, the file
  `tools/lobo-prefork-bench` has served since `3a9462d`), `text/html`,
  `GET /index.html HTTP/1.1`, loopback.
- No access log on either side. nginx: `access_log off`. lobo:
  no `access_log` directive, and absent one lobo writes no access
  log (`src/config/logconf.lu`'s named delta). Logging is a cost
  and a different shape from this one.
- The oracle is the pinned nginx (`tests/differential/NGINX-PIN`),
  the same binary the differential runs, `worker_processes N`, the
  `events` block empty (the platform default: kqueue here, epoll on
  linux), every other directive nginx's default.
- lobo is the release-tier binary the gauntlet builds
  (`target/lobo-release`, the shipped build, flag for flag: wolf's
  mid-end on since lobo#60; every ledger row before lobo#60 was taken with
  `WOLF_MIDEND=0`, while wolf-lang#146 stood), `worker_processes N`, every
  other directive lobo's default.

### The shapes — both gate

- close: one connection per request (`ab` without `-k`; the
  client closes after each reply). The accept path plus one request.
- keepalive: `ab -k`; every connection is reused for the whole
  run. The read/serve path.

lobo's gap is two numbers, 1.50x on one shape and 2.15x on the
other at 0.1.0, and a bar that averaged them would hide the worse
one. Each shape is met or not met on its own.

### The cells

| cell | N (`worker_processes`, both servers) | c (`ab -c`) | gates? |
|---|---|---|---|
| the bar | the host's cpu count | 32 | **yes** |
| per-process | 1 | 32 | no — reported every time |

- N = cpus is the stranger's configuration (`worker_processes
  auto` is what a twenty-year nginx user writes), and it is the cell
  where lobo's distribution across hands is part of the answer.
- N = 1 is informative and always printed: the two event loops
  side by side with no distribution question in the way. It is the
  per-request cost, and it is where a profile's finding shows first.
- Cores used (Σ cpu seconds over the server's process tree ÷ the
  run's wall, read off `ps(1)` after the run, so it is the host's
  accounting) is printed for EVERY cell and gates
  nothing. A server that reaches parity by burning several times the
  cpu has reached a different thing, and the number is on the table.

### The hosts — both, or it is a sentence about one

- linux x86-64: where a stranger runs a server. The only linux
  x86-64 the org has hands on is the CI runner (`ubuntu-latest`, four
  vcpus, a shared VM); N there is 4, and the runner's noise is why
  the statistic below is a RATIO taken on one box in one session and
  never an absolute carried between boxes.
- macOS arm64: the development box (the M5 Pro laptop: Apple M5 Pro,
  18 cpus = 12 performance + 6 efficiency, macOS 26.4.1 at `94af3b4`).

W8 is met only when the bar holds on both. Hosts disagree: wolf-lang#240
measured `reuse_port` distributing on linux and NOT on macOS, and the
accept path is half of one shape, so a result on one host is that
host's result and carries that host's name.

### The runs, and what confidence means

- A run is `ab -t 5 -n 1000000 -c 32 [-k]`: five seconds of wall
  clock against one server, the request cap out of reach. (`3a9462d`–`04e0840`
  ran `-n 20000`, which is under a quarter of a second at nginx's
  keepalive rate, so it measured the timer.)
- A set is five pairs, interleaved: lobo then nginx, lobo
  then nginx, …, each server started fresh for its pair, both shapes
  run against each fresh server. Drift (thermal, a background job,
  a file cache warming) lands on both sides of a pair.
- The statistic is the ratio nginx ÷ lobo per pair, and the
  number reported is the median of the five ratios, with the
  minimum and maximum beside it. The repo's prior habit (three runs
  of each, a median of each side) could not tell a ten percent
  difference from noise: `04e0840`'s three close-shape runs spread
  21,443–25,470 around 23,663, ±8.5%.
- Validity, checked by the tool. A set that fails any of these is
  refused with its reason, and a refused set is not a result:
  - *quiet rig*: `uptime`'s one-minute load before the set is printed
    in the header; a set taken above 3.0 does not count (this box
    idles near 2 with its editors up; the bogus `timeout` a lane once
    recorded came at 46+).
  - *the generator is not the ceiling*: `ab` is single-threaded, and
    `docs/WORKERS.md`'s own table has nginx at 52k (one worker) and
    86k (eighteen) on the keepalive shape, numbers as likely to be
    `ab`'s limit as nginx's. The tool prints the
    generator's own cpu seconds ÷ wall for every run; a run where
    that exceeds 0.90 is a measurement of `ab` and the set is
    refused (split the load across k generators and take it again).
    In practice the tool starts k `ab` processes together, each
    with c ÷ k connections (k = 4 by default, so eight connections
    each at c = 32); req/s is their sum, and EVERY generator's own
    cpu ÷ wall is held under the ceiling. k is printed in the set's
    header; the total concurrency c is the bar's number, not k.
  - *the oracle is stable*: the five nginx numbers on a shape must
    satisfy max ÷ min ≤ 1.15, else the box was not quiet and the
    set is discarded.
  - *nothing failed*: `ab`'s `Failed requests` and `Non-2xx` are
    zero on every run, or the set is refused.

#### Refusal scope (written 2026-09-09 before the series' first set)

`94af3b4`'s quiet-box set was refused by the tool on exactly one count,
nginx's N=1 keepalive spread, and left the question of scope open.
Settled here, before any number of the series exists: the *quiet rig* rule
is the set's, since a loaded box loads every cell. The *generator*,
*oracle* and *nothing failed* rules are read **per cell**. A refusal
on the gating cell (N = cpus) refuses the set. A refusal on the
informative cell (N = 1) refuses that cell: its rows are marked
`(REFUSED)` in the table, they are not a result, and the gating
verdict stands. The reason is the one `94af3b4` saw: a single process on
this box lands on a performance core or an efficiency core run to
run and its numbers swing 1.3–2x, which is a fact about the N=1 cell
and says nothing about the eighteen-hand cell it was refused beside.
`tools/lobo-parity` implements the scope (exit 3 only on a set-wide
or gating-cell refusal; the N=1 refusal is printed by name and exits
0). Every ledger row from then on is read under this rule; `94af3b4`'s
macOS row above was reported the same way by hand.

### What counts as met

W8 is met when, on both hosts, on both shapes, at N = cpus and
c = 32, the median of the five per-pair ratios nginx ÷ lobo is
≤ 1.10, which puts lobo within ten percent of nginx, from a valid
set as defined above, measured by `tools/lobo-parity`, whose table is
in the ledger below and in the campaign closeout.

Ten percent is one noise floor above the oracle's own run-to-run
spread; nearer than that this method cannot see. Any gating cell
above 1.10 is not met. "Met on macOS" is a sentence about macOS.

### The bar's configuration — the default on both sides (ruled 2026-09-11)

lobo#15 shipped `listen ADDR reuseport;`, nginx's opt-in flag, and asked
whether the bar should then carry it on BOTH sides so the comparison
is nginx's own flag against lobo's. **The answer (B1,
2026-09-11): it should not.** `tools/lobo-parity` builds both configs
at each server's DEFAULT — for lobo the inherited socket, for nginx
`reuseport` off — and the flagged number is reported BESIDE the
default one, on the same VM, labelled as flagged. A flag must not be
able to hide a regression on the default path, which is the path
every operator who writes nothing gets. So the gating row on any
shape is always the default's; a `listen_args` set is an extra column
in the closeout and in the entry below it, never the row that gates.

## Ledger

Sets appended newest first. A row is here because its set was
VALID; a refused set is named in the sprint's closeout, not here.

### 2026-10-21 · linux x86-64 · the CI runner (ubuntu-latest, 4 cpus) · lobo#109: the 0.1.5 release tree against 0.1.4's, TWO trees on one VM · **VALID** · close **MET** (1.032x), keepalive **MET** (0.933x); 0.1.5 ÷ 0.1.4 **1.003x / 1.002x**

The release's own measurement. This side is the 0.1.5 release tree
(`09cd04e`: trunk `fc9f749` with the version sites moved; every later
commit is a document), built with wolf 0.2.33; the reference is the
`v0.1.4` tag (`570e2a9`), built with the toolchain its own pin file
names, wolf 0.2.29, as that release was. workflow_dispatch,
`parity=true`, `ref_tree=v0.1.4`, run **39656019826**, load(1m) 1.49,
five interleaved pairs, three fresh servers a pair.

| cell | shape | 0.1.5 req/s | 0.1.4 req/s | nginx req/s | nginx ÷ 0.1.5 median [min, max] | nginx ÷ 0.1.4 | **0.1.5 ÷ 0.1.4** median [min, max] |
|---|---|---|---|---|---|---|---|
| N=4 c=32 | close | 24,020 | 23,973 | 24,798 | **1.032x** [1.010, 1.048] | 1.039x [1.016, 1.050] | **1.003x** [0.992, 1.017] |
| N=4 c=32 | keepalive | 96,529 | 96,341 | 90,082 | **0.933x** [0.928, 0.952] | 0.937x [0.930, 0.943] | **1.002x** [0.991, 1.007] |
| N=1 c=32 | close | 20,765 | 20,369 | 15,290 | 0.734x [0.713, 0.755] | 0.745x [0.734, 0.760] | 1.008x [0.997, 1.037] |
| N=1 c=32 | keepalive | 45,973 | 47,106 | 37,237 | 0.813x [0.743, 0.832] | 0.817x [0.762, 0.835] | 1.018x [0.956, 1.047] |

Both shapes are inside the 1.10 bar at four workers, and 0.1.5 serves
static files as 0.1.4 did (within a percent on both shapes). The same
day on the 16-cpu Linux host, the two released binaries (0.1.4's published, 0.1.5's
from the release rehearsal) and the pinned nginx in turn, five rounds,
in a throwaway container: the server on cpus 0-3, a prompt nginx
upstream on 4-5, the clients on 6-7 (disjoint cores), not the bar's
method — static keepalive 1.011x and connection-per-request 0.985x of
0.1.4's at four workers; proxied, one client in turn 0.77x (a 4,000-byte
header) and 0.96x (`ab -c 1`) of 0.1.4's, 32 clients 1.06x (the pool of
exchange procs, lobo#100). The packed 0.1.5 binary's RSS after 400,000
keepalive requests was 4,664–4,740 kB against 0.1.4's 4,588–4,636 kB,
both flat (`ev/rss.log`, `ev/tput-rel5.log`).

### 2026-10-14 · linux x86-64 · the CI runner (ubuntu-latest, 4 cpus) · lobo#88: the 0.1.4 release tree against 0.1.3's, TWO trees on one VM · **VALID** · close **MET** (1.034x), keepalive **MET** (0.920x); 0.1.4 ÷ 0.1.3 **1.009x / 0.992x**

The release's own measurement. This side is the 0.1.4 release tree
(`842e558`: trunk `f9fea55` with the version sites moved), built with
wolf 0.2.29; the reference is the `v0.1.3` tag (`d6bd15b`), built with
the toolchain its own pin file names, wolf 0.2.27, as that release was.
workflow_dispatch, `parity=true`, `ref_tree=v0.1.3`, run
**38503723305**, load(1m) 1.56, five interleaved pairs, three fresh
servers a pair.

| cell | shape | 0.1.4 req/s | 0.1.3 req/s | nginx req/s | nginx ÷ 0.1.4 median [min, max] | nginx ÷ 0.1.3 | **0.1.4 ÷ 0.1.3** median [min, max] |
|---|---|---|---|---|---|---|---|
| N=4 c=32 | close | 24,430 | 24,215 | 25,263 | **1.034x** [1.007, 1.046] | 1.044x [1.022, 1.050] | **1.009x** [1.000, 1.015] |
| N=4 c=32 | keepalive | 93,087 | 93,801 | 86,115 | **0.920x** [0.910, 0.939] | 0.909x [0.903, 0.951] | **0.992x** [0.980, 1.012] |
| N=1 c=32 | close | 20,762 | 21,228 | 15,059 | 0.725x [0.722, 0.726] | 0.709x [0.699, 0.714] | 0.979x [0.967, 0.986] |
| N=1 c=32 | keepalive | 40,803 | 44,605 | 33,925 | 0.843x [0.712, 0.854] | 0.761x [0.711, 0.798] | 0.922x [0.840, 0.999] |

Both shapes are inside the 1.10 bar at four workers, and 0.1.4 answers
within one percent of 0.1.3 (close 1.009x, keepalive 0.992x): the
release changes correctness and operability, not throughput. This VM
was about half lobo#77's speed (nginx close 25,263 req/s against 48,403),
so the rows compare within the set only. The packed 0.1.4 binary's RSS
after 400,000 keepalive requests on the 16-cpu Linux host was 4,688 kB against 0.1.3's
4,488 kB (both flat, growth 0 B/request); the 200 kB is the readiness
set and the two reserved descriptors 0.1.4 holds from the start
(`logs/gates.log`).

### 2026-10-11 · linux x86-64 · the CI runner (ubuntu-latest, 4 cpus) · lobo#77: the 0.1.3 release tree against 0.1.2's, TWO trees on one VM · **VALID** · close **MET** (1.020x), keepalive **MET** (0.921x); 0.1.3 ÷ 0.1.2 **1.099x / 1.261x**

The release's own measurement. This side is the 0.1.3 release tree
(`847882f`: trunk `b256d2e` with the version sites moved, so lobo#75's
fix is in it), built with wolf 0.2.27; the reference is the `v0.1.2`
tag (`8533cb5`), built with the toolchain its own pin file names,
wolf 0.2.23, as that release was. workflow_dispatch, `parity=true`,
`parity_n=4`, `ref_tree=v0.1.2`, run **38155999607**, load(1m) 1.78,
five interleaved pairs, three fresh servers a pair.

| cell | shape | 0.1.3 req/s | 0.1.2 req/s | nginx req/s | nginx ÷ 0.1.3 median [min, max] | nginx ÷ 0.1.2 | **0.1.3 ÷ 0.1.2** median [min, max] |
|---|---|---|---|---|---|---|---|
| N=4 c=32 | close | 47,521 | 43,274 | 48,403 | **1.020x** [1.016, 1.034] | 1.132x [1.114, 1.156] | **1.099x** [1.097, 1.120] |
| N=4 c=32 | keepalive | 185,402 | 146,959 | 170,385 | **0.921x** [0.910, 0.932] | 1.161x [1.156, 1.170] | **1.261x** [1.247, 1.286] |
| N=1 c=32 | close | 41,397 | 31,963 | 33,596 | 0.808x [0.801, 0.821] | 1.057x [1.037, 1.061] | 1.300x [1.287, 1.325] |
| N=1 c=32 | keepalive | 85,177 | 63,764 | 71,181 | 0.820x [0.785, 0.847] | 1.099x [1.074, 1.132] | 1.333x [1.298, 1.442] |

This VM was about twice as fast as lobo#73's four (nginx close 48,403
req/s against 24,992 to 25,685), so the rows compare within the set
only. lobo#74's set (run 38122969213, its head against trunk, one VM:
close 1.030x, keepalive 0.913x at four workers) was reported in its
pull request and is recorded here for the first time.

The same day on the 16-cpu Linux host, the two release-tier linux binaries beside
each other (0.1.3 built on the 16-cpu Linux host from `847882f`, 0.1.2 from its
published archive), server and generators held to 8 of the 16 cpus,
load(1m) 1.43 at the start and about 6 while it ran, a VALID set by
the tool's rules: close **1.010x** [0.986, 1.105] (0.1.2: 1.087x),
keepalive **1.108x** [1.072, 1.208] (0.1.2: 1.395x), 0.1.3 ÷ 0.1.2
1.059x and 1.259x; at one worker 0.816x and 0.865x. The keepalive
cell is outside the bar by 0.008 there. The 8-cpu hold is this
lane's, not the bar's, and the box was not quiet, so the row is
recorded and not counted against the runner's.

### 2026-10-11 · linux x86-64 · the CI runner (ubuntu-latest, 4 cpus) · lobo#73: wolf 0.2.27 and the file memo, TWO trees on one VM, FOUR VMs · **four VALID sets at four hands** · close **MET on four of four** (1.022x–1.038x), keepalive **MET on four of four** (0.914x–0.934x: lobo ahead of nginx); the memo moves the rate by **1.03x–1.04x / 1.18x–1.20x** over the pin alone

lobo#73 does two things, measured apart. The pin moves lobo to wolf
0.2.27 / lupin 0.1.50 with no source change (wolf-lang#649's arena: 7 % fewer
user instructions a request). The file memo (lobo#67) keeps a small
file's bytes beside the identity `fs_stat` answered for its path, so
a request for a kept file makes one stat where it made an open, an
fstat, a read and a close: three syscalls fewer than the tree before
it and than nginx (`docs/PROFILE.md`, lobo#73's addendum). Each set
below is a two-tree delta on ONE VM against ONE nginx: this side is
lobo#73's branch (`c038dd5`, `c29e207`, and `ce02889` twice: one serving
code, a comment and tests between them), the reference is the pin
alone (`51089ef`), both at wolf 0.2.27; workflow_dispatch,
`parity=true`, `ref_tree=51089ef`. The parity file is four seconds
old before the first server starts (the memo admits nothing younger
than three; a site's files are older than that).

| run | load, nginx close req/s | shape | lobo#73 req/s | pin req/s | nginx req/s | nginx ÷ lobo#73 median [min, max] | nginx ÷ pin | **lobo#73 ÷ pin** median [min, max] |
|---|---|---|---|---|---|---|---|---|
| **38114237409** | 1.83, 24,992 | close | 24,595 | 23,637 | 24,992 | **1.022x** [1.014, 1.039] | 1.069x | **1.042x** [1.031, 1.052] |
| | | keepalive | 93,777 | 77,858 | 85,845 | **0.918x** [0.913, 0.928] | 1.101x | **1.196x** [1.190, 1.218] |
| **38115586226** | 1.77, 25,685 | close | 24,860 | 24,052 | 25,685 | **1.031x** [1.017, 1.064] | 1.075x | **1.034x** [1.018, 1.044] |
| | | keepalive | 94,352 | 79,460 | 88,081 | **0.934x** [0.927, 0.953] | 1.113x | **1.186x** [1.161, 1.211] |
| **38116620581** | 1.64, 25,402 | close | 24,693 | 23,878 | 25,402 | **1.038x** [1.027, 1.041] | 1.067x | **1.030x** [1.019, 1.039] |
| | | keepalive | 93,359 | 79,528 | 86,046 | **0.927x** [0.918, 0.936] | 1.094x | **1.183x** [1.168, 1.188] |
| **38116627609** | 1.58, 25,443 | close | 24,765 | 24,015 | 25,443 | **1.027x** [1.018, 1.056] | 1.060x | **1.031x** [1.026, 1.037] |
| | | keepalive | 95,080 | 80,020 | 87,119 | **0.914x** [0.900, 0.939] | 1.097x | **1.188x** [1.176, 1.207] |

(All rows N=4 c=32, the gating cell.) The pin alone against the
0.2.26 tree, one more VM (run **38112700746**, load 1.73, VALID):
close 1.062x [1.046, 1.090] against trunk's 1.076x, keepalive 1.090x
[1.069, 1.116] against 1.173x; the pin moves the rate by 1.013x and
1.078x. So at the pin alone keepalive reads 1.090x–1.113x on five
VMs, on the bar and not inside it; with the memo it is under 1.00 on
all four.

**Two hands** (`parity_n=4,2`: a second set on the same VM, the N=2
cell gating in the tool's sense; three sets asked for, two VALID,
one REFUSED on the oracle's own spread, nginx max ÷ min 1.167 on
keepalive, and so not a row):

| run | load | shape | nginx ÷ lobo#73 median [min, max] | nginx ÷ pin | lobo#73 ÷ pin |
|---|---|---|---|---|---|
| **38115586226** | 2.11 | close | **0.964x** [0.954, 0.972] | 1.005x | 1.043x |
| | | keepalive | **0.821x** [0.796, 0.847] | 1.079x | 1.319x |
| **38116627609** | 2.00 | close | **0.965x** [0.954, 0.974] | 1.006x | 1.045x |
| | | keepalive | **0.842x** [0.774, 0.868] | 1.076x | 1.315x |

**One hand**, informative, taken beside every set above (six valid
readings): close 0.702x to 0.723x (the pin 0.808x to 0.831x),
keepalive 0.808x to 0.894x (the pin 1.004x to 1.072x).

On the 16-cpu Linux host (16 cpus, the server and the generators on four of them
under `taskset -c 0-3`; other lanes were building on the box, load
2.3 to 2.4 when each set began and 3.8 to 5.3 when it ended, the
set's own eight processes included), three VALID sets and one
REFUSED on the box's load (5.04 at its start; `par-k2.log`
8e9ac2aa…): four hands **1.025x** [1.005, 1.033] keepalive and
**1.026x** [1.010, 1.096] close (`par-k4.log` adf49b94…; the pin
1.104x and 1.067x), and again on the head's own build **1.004x**
[0.934, 1.013] and **1.015x** [0.977, 1.031] (`par-k4b.log`
749e8e8d…; the pin 1.097x and 1.038x); two hands **0.955x** [0.937,
0.958] and **0.969x** [0.949, 0.982] (`par-k2b.log` f122fac2…; the pin
1.086x and 0.999x); one hand 0.895x–0.904x keepalive and
0.806x–0.820x close. As at lobo#71, a 16-cpu box with other work on it
is a further reading and not a row of the README's table.

Read one row at a time, as the ledger reads everything: **both
shapes are inside the bar at four hands on every VM and on the 16-cpu Linux host,
and keepalive, the shape that was outside it since the first linux
set, has nginx behind lobo on the runner.** lobo#73 predicted
0.99–1.07x keepalive and 0.98–1.05x close for the runner: the
keepalive cell came in better than its band (the memo's saving is
kernel time, and the runner's kernel calls cost more than the 16-cpu Linux host's),
the close cell inside it.

### 2026-10-10 · linux x86-64 · the CI runner (ubuntu-latest, 4 cpus) · lobo#71: the memory returned, TWO trees on one VM, THREE VMs · **three VALID sets** · close **MET on two of three** (1.062x, 1.075x; 1.104x), keepalive **MET on one of three** (1.082x; 1.111x, 1.130x); the head moves the rate by **1.06x–1.10x / 1.05x–1.09x**

lobo#71 (lobo#66) scopes the serving loop: a pass and a connection step
each run in a region that is freed, and what the loop keeps is
stored in place, so a request no longer leaves 2 KB (and a connection
10 KB) of memory behind for the kernel to fault in fresh
(`docs/PROFILE.md`, lobo#71's addendum). Each set measures it as a
two-tree delta on ONE VM against ONE nginx: this side is lobo#71's
branch (`dbd68b1` in the first set, `91247eb` in the other two: the
same serving code), the reference is trunk `d1bf135`, both at
wolf 0.2.26 / lupin 0.1.49; workflow_dispatch, `parity=true`,
`ref_tree=d1bf135`. Three dispatches, because the first set's close
row stopped four thousandths over the bar with its pairs spanning
it; all three are here, none was dropped, and they are three VMs:

| run | load, nginx close req/s | shape | lobo#71 req/s | trunk req/s | nginx req/s | nginx ÷ lobo#71 median [min, max] | nginx ÷ trunk | **lobo#71 ÷ trunk** median [min, max] |
|---|---|---|---|---|---|---|---|---|
| **38085780224** | 1.82, 63,513 | close | 57,586 | 52,487 | 63,513 | **1.104x** [1.071, 1.122] | 1.211x | **1.095x** [1.081, 1.104] |
| | | keepalive | 176,599 | 160,221 | 200,614 | **1.130x** [1.113, 1.150] | 1.247x | **1.094x** [1.088, 1.116] |
| **38088570687** | 1.91, 48,761 | close | 45,961 | 43,521 | 48,761 | **1.062x** [1.039, 1.074] | 1.125x | **1.058x** [1.053, 1.060] |
| | | keepalive | 157,375 | 149,425 | 170,356 | **1.082x** [1.071, 1.089] | 1.144x | **1.050x** [1.047, 1.072] |
| **38089299844** | 1.68, 36,805 | close | 34,390 | 32,368 | 36,805 | **1.075x** [1.064, 1.105] | 1.134x | **1.062x** [1.052, 1.067] |
| | | keepalive | 113,997 | 105,988 | 126,683 | **1.111x** [1.096, 1.117] | 1.196x | **1.076x** [1.075, 1.079] |

(All rows N=4 c=32, the gating cell.) The one-hand cell, informative
(refused in the first set on the oracle's own spread, 1.174x; valid
in the other two): close 0.940x, 0.914x, 0.897x — one lobo process
answers more connection-per-request traffic than one nginx worker —
and keepalive 1.048x, 1.056x, 1.058x.

The lever is the same on every VM and the bar's verdict is not: lobo#71
is 5 to 10 % faster than trunk in all six rows, and how far that
carries depends on where the VM put trunk (1.125x to 1.211x on
close, 1.144x to 1.247x on keepalive, with no change to either
server). Read as the ledger reads everything else, one row at a
time: the connection-per-request shape is inside the bar on two VMs
and four thousandths outside on the third; keepalive is inside on
one and outside on two. lobo#71 predicted 1.04–1.11x and 1.10–1.17x for
this host. On the 16-cpu Linux host (16 cpus, the server and the generators on four
of them under `taskset -c 0-3`, load 0.54,
`par-head1b.log` 9ce9ac44…, `162e8ee`) the same
two trees read **1.034x** [1.029, 1.042] close (MET there; trunk
1.142x) and **1.130x** [1.112, 1.139] keepalive (trunk 1.263x), with
1.106x and 1.123x between the trees; a 16-cpu box with three quarters
of it idle is not the bar's cell, so that set is a fourth reading and
not a row of the README's table.

### 2026-10-09 · linux x86-64 · the CI runner (ubuntu-latest, 4 cpus) · lobo#64: wolf 0.2.26 against 0.2.25, TWO trees on one VM · **VALID** · **NOT MET on both shapes** (close 1.153x, keepalive 1.254x); the pin moves the rate by **1.001x / 0.999x**

The 0.2.26 bump rebuilds the runtime lobo links (descriptors
0–2 through the host's streams; new spawn and pipe symbols)
and moves the manifest beside the entry (`src/wolf.pkg`), which
changes no release byte. This set measures the bump as a two-tree
delta on ONE VM against ONE nginx: this side is lobo#64's head
(`17ade8e`, wolf 0.2.26 / lupin 0.1.49), the reference is trunk
`92d860f` (wolf 0.2.25 / lupin 0.1.48), each built with the toolchain
its own `wolf-toolchain.toml` pins, mid-end on both. Run
**37979191081** (workflow_dispatch, `parity=true`,
`ref_tree=92d860f`), load 1.72, the slow VM class:

| cell | shape | 0.2.26 req/s | 0.2.25 req/s | nginx req/s | nginx ÷ 0.2.26 | nginx ÷ 0.2.25 | **0.2.26 ÷ 0.2.25** median [min, max] |
|---|---|---|---|---|---|---|---|
| N=4 c=32 | close | 22,071 | 22,054 | 25,509 | **1.153x** [1.131, 1.173] | 1.156x | **1.001x** [0.986, 1.011] |
| N=4 c=32 | keepalive | 68,726 | 68,275 | 86,411 | **1.254x** [1.238, 1.274] | 1.259x | **0.999x** [0.997, 1.012] |
| N=1 c=32 | close | 15,121 | 15,063 | 14,895 | 0.986x | 0.992x | 1.004x [0.987, 1.032] |
| N=1 c=32 | keepalive | 30,770 | 29,787 | 34,540 | 1.133x | 1.149x | 1.040x [0.978, 1.080] |

The runtime rebuild costs nothing measurable on the gating cell
(1.001x and 0.999x, both ranges spanning 1.00); lobo#64's prediction
(0.97x to 1.03x) **held at N = 4**. The one-hand keepalive cell read
1.040x with a 10 % spread, the same noisy cell that read 1.054x at
lobo#61. The bar's verdict does not move.

### 2026-10-09 · linux x86-64 · the CI runner (ubuntu-latest, 4 cpus) · lobo#63: the head against trunk, TWO trees on one VM · **VALID** · **NOT MET on both shapes** (close 1.140x, keepalive 1.260x on the slow class); the head moves the rate by **1.009x / 0.997x**

lobo#63's head (`94a2ca4`: lobo#48–#52 fixed, the #48 memo spelled
allocation-free, and F1 — `proxy.resolve_need` answering at once on a
server with no `proxy_pass`) against trunk `a728fab`, both at wolf
0.2.25, mid-end on, ONE VM, ONE nginx. Run **37956342486**
(workflow_dispatch, `parity=true`, `ref_tree=a728fab`), load 1.85,
nginx close 25.4k — the runner's SLOW class:

| cell | shape | head req/s | trunk req/s | nginx req/s | nginx ÷ head | nginx ÷ trunk | **head ÷ trunk** median [min, max] |
|---|---|---|---|---|---|---|---|
| N=4 c=32 | close | 22,291 | 22,064 | 25,428 | **1.140x** [1.137, 1.150] | 1.156x [1.143, 1.172] | **1.009x** [1.002, 1.019] |
| N=4 c=32 | keepalive | 69,062 | 69,187 | 87,604 | **1.260x** [1.257, 1.283] | 1.266x [1.248, 1.294] | **0.997x** [0.987, 1.027] |
| N=1 c=32 | close | 15,185 | 15,330 | 15,277 | 1.003x | 0.997x | 0.990x [0.979, 0.993] |
| N=1 c=32 | keepalive | 30,866 | 30,154 | 34,267 | 1.178x | 1.134x | 1.002x [0.962, 1.028] |

PREDICTED (lobo#63, before the change): nginx ÷
lobo moves by at most 0.01, and the head reads close 1.14–1.20x,
keepalive 1.16–1.21x. **Close held (1.140x; it moved 0.016, inside
one pair's spread); keepalive's band was falsified (1.260x) — by the
VM class, not the change**: on this slow VM trunk itself reads 1.266x,
as lobo#60's slow-class row read 1.255x, and head ÷ trunk is 0.997x. The
change is ~2.4 % of lobo's user instructions a request (the 16-cpu Linux host `perf
stat`, the lobo#63 addendum in `docs/PROFILE.md`), which is ~0.5 % of a
request's cpu: below what this method resolves, as predicted. The bar's
verdict does not move.

### 2026-10-08 · linux x86-64 · the CI runner (ubuntu-latest, 4 cpus) · lobo#63: trunk's source at wolf 0.2.25, ONE tree · **VALID** · **NOT MET on both shapes** (close 1.166x, keepalive 1.185x on the fast class)

The "before" of lobo#63's profile: run **37779490101** at `acd5c09`
(trunk `a728fab`'s source plus the lane's contract note), load 1.87,
nginx close 46.3k (the FAST class), with the profile leg (keepalive,
N=4, all hands) and the count leg in the same job:

| cell | shape | lobo req/s | nginx req/s | nginx ÷ lobo median [min, max] | lobo / nginx cores | µs cpu a request, lobo / nginx |
|---|---|---|---|---|---|---|
| **N=4 c=32** | close | 39,866 | 46,320 | **1.166x** [1.142, 1.204] | 1.69 / 1.55 | 42.4 / 33.5 (**+8.9**) |
| **N=4 c=32** | keepalive | 138,264 | 163,097 | **1.185x** [1.157, 1.197] | 2.51 / 2.41 | 18.2 / 14.8 (**+3.4**) |
| N=1 c=32 | close | 30,467 | 31,937 | 1.045x [1.017, 1.065] | 0.99 / 0.99 | 32.5 / 31.0 (+1.5) |
| N=1 c=32 | keepalive | 60,830 | 66,077 | 1.093x [1.070, 1.100] | 1.00 / 1.00 | 16.4 / 15.1 (+1.3) |

The keepalive cell's +3.4 µs is lobo's user space (19.1 % of a
request, ≈ 3.5 µs, by the profile leg); the close cell's extra is the
herd's (+2.78 calls a connection: `poll` 1.28, `read` 1.08, `futex`
0.34, `accept4` +0.08). The hands spread **1.01x** at N=4 — there is no
keepalive imbalance at the bar's cell. `docs/PROFILE.md`'s lobo#63
addendum has the rows.

### 2026-10-07 · linux x86-64 · the CI runner (ubuntu-latest, 4 cpus) · lobo#61: wolf 0.2.25 against 0.2.24, TWO trees on one VM · **VALID** · **NOT MET on both shapes** (close 1.208x, keepalive 1.239x); the pin moves the rate by **0.999x / 1.000x**

The 0.2.25 bump adds reloads after calls that may write foreign
memory (wolf-lang#598, #601) and changes both lobo binaries. This set
measures the bump as a two-tree delta (`LOBO_REF`) on ONE VM
against ONE nginx: this side is lobo#61's pin commit (`0fc57e1`, wolf
0.2.25 / lupin 0.1.48), the reference is trunk `21c6f8e` (wolf 0.2.24 /
lupin 0.1.47), each built with the toolchain its own
`wolf-toolchain.toml` pins, mid-end on both. Between the two trees only
the compiler and the stamp strings differ. Run **37701293832**
(workflow_dispatch, `parity=true`, `ref_tree=21c6f8e`), load 1.78:

| cell | shape | 0.2.25 req/s | 0.2.24 req/s | nginx req/s | nginx ÷ 0.2.25 | nginx ÷ 0.2.24 | **0.2.25 ÷ 0.2.24** median [min, max] |
|---|---|---|---|---|---|---|---|
| N=4 c=32 | close | 51,284 | 51,323 | 61,821 | **1.208x** [1.200, 1.210] | 1.205x | **0.999x** [0.993, 1.007] |
| N=4 c=32 | keepalive | 157,704 | 157,889 | 195,383 | **1.239x** [1.234, 1.261] | 1.244x | **1.000x** [0.986, 1.010] |
| N=1 c=32 | close | 38,065 | 38,146 | 43,487 | 1.143x | 1.140x | 1.001x [0.996, 1.005] |
| N=1 c=32 | keepalive | 66,691 | 66,270 | 82,286 | 1.186x | 1.245x | 1.054x [0.942, 1.072] |

The reloads cost nothing measurable on the gating cell (0.999x and
1.000x, both ranges spanning 1.00). lobo#61's prediction (0.97x to 1.03x
on both shapes) **held at N = 4**; the one-hand keepalive cell read
1.054x with a 13 % spread, the noisiest cell of the four, and is not a
cell the bar gates on. This VM ran 2.3x faster than lobo#60's (51k against
22k close), and nginx ÷ lobo on the reference tree reads 1.205x /
1.244x here against 1.151x / 1.282x there, so the close cell's move from
lobo#60's row is the VM, not the pin: the same tree reads the same verdict
on both sides of this set. The bar's verdict does not move.

### 2026-10-07 · linux x86-64 · the CI runner (ubuntu-latest, 4 cpus) · lobo#60: wolf's mid-end ON against OFF, TWO trees on one VM, wolf 0.2.24 · **VALID** · **NOT MET on both shapes** (close 1.151x, keepalive 1.255x); the mid-end moves the rate by **1.004x / 1.025x**

The #146 flip-back turned wolf's mid-end on in the release
tier, so every row below this one was taken with `WOLF_MIDEND=0`. This
set measures the flip as a two-tree delta (`LOBO_REF`) on ONE
VM against ONE nginx: this side is lobo#60's head (`9acf0d6`, mid-end on),
the reference is trunk `9167cb5` built as its own gauntlet built it
(`WOLF_MIDEND=0`), both at wolf 0.2.24. Between the two trees only the
build flag reaches the request path (lobo#60's other change, lobo#55,
resolves `root`/`alias` once at load). Run **37683057126**
(workflow_dispatch, `parity=true`, `ref_tree=9167cb5`), load 1.92:

| cell | shape | on req/s | off req/s | nginx req/s | nginx ÷ on | nginx ÷ off | **on ÷ off** median [min, max] |
|---|---|---|---|---|---|---|---|
| N=4 c=32 | close | 22,142 | 22,075 | 25,436 | **1.151x** [1.122, 1.160] | 1.154x | **1.004x** [0.994, 1.007] |
| N=4 c=32 | keepalive | 69,681 | 68,082 | 87,345 | **1.255x** [1.236, 1.286] | 1.282x | **1.025x** [1.010, 1.034] |
| N=1 c=32 | close | 15,128 | 15,041 | 15,034 | 0.992x | 1.000x | 1.011x [0.999, 1.017] |
| N=1 c=32 | keepalive | 30,232 | 29,780 | 34,969 | 1.164x | 1.164x | 0.998x [0.975, 1.043] |

The mid-end buys at most 2.5 % on the gating cell and nothing outside
the noise at one hand: the request path is the kernel's, as lobo#13 and
lobo#45 found. lobo#60's prediction (on ÷ off between 1.00x and 1.10x on
both shapes at N = 4) **held**. The bar's verdict does not move
(lobo#45 on this host: 1.151x / 1.240x). Two 16-cpu Linux host sets of the same pair
(`taskset -c 0-3`, N = 4) were REFUSED by the tool, load 6.45 and 3.16
from other lanes and nginx's spread up to 2.2x; their indicative deltas
were 0.997x / 1.006x and 0.990x / 1.020x
(p-n4.log 20481546…, p-n4b.log e278787c…).

**The rows at wolf 0.2.20 (2026-10-02).** README's table carried
one row per host, both taken before 0.2.16 (macOS with wolf 0.2.8 at
lobo#7, linux with 0.2.11 at lobo#17). The three entries below re-take the
bar exactly as written, on the runner, on this Mac, and — new — on
the 16-cpu Linux host, whose three sets were refused and are entered as refused (the
precedent for indicative macOS sets), because a host that
will not give a valid set is itself the finding.

### 2026-10-02 · linux x86-64 · the CI runner (ubuntu-latest, 4 cpus) · lobo#45: trunk's source at wolf 0.2.20, ONE tree · **VALID** · **NOT MET on both shapes** (close 1.151x, keepalive 1.240x on the slow class)

The bar re-taken at the 0.2.20 pin (both README rows predated 0.2.16).
Run 37056568350 (`parity=true profile=true profile_shape=keepalive
profile_n=1 syscalls=true this_name=lobo#45`) at `f6195bc` — trunk
`f49f014`'s source plus the lane's contract, so the serving path is
trunk's byte for byte. Load 1.88 after the settle loop, nginx close
**24.9k**, keepalive 84.8k: the runner's SLOW class (lobo#13's and lobo#15's
rows were on it too, so these ratios compare with theirs). nginx
1.30.4, 5 pairs × `ab -t 5`, c=32 over 4 generators, no failed
request:

| cell | shape | lobo req/s | nginx req/s | nginx ÷ lobo median [min, max] | lobo / nginx cores | µs cpu a request, lobo / nginx |
|---|---|---|---|---|---|---|
| **N=4 c=32** | close | 21,761 | 24,947 | **1.151x** [1.107, 1.153] | 1.78 / 1.57 | 81.8 / 62.9 (**+18.9**) |
| **N=4 c=32** | keepalive | 68,460 | 84,832 | **1.240x** [1.198, 1.258] | 2.63 / 2.46 | 38.4 / 29.0 (**+9.4**) |
| N=1 c=32 | close | 14,891 | 15,109 | 1.013x [1.002, 1.031] | 1.00 / 0.99 | 67.2 / 65.5 (+1.7) |
| N=1 c=32 | keepalive | 29,731 | 35,146 | 1.172x [1.153, 1.183] | 1.00 / 1.00 | 33.6 / 28.5 (+5.2) |

PREDICTED (lobo#45 P1, before the set): close
1.10–1.25x, keepalive 1.20–1.35x, NOT MET. **Measured inside both
bands.** Against lobo#13's slow-class row at 0.2.11 (1.139x / 1.282x) the
close cell is 0.012 worse and the keepalive cell 0.042 better, both
inside a pair spread; nine releases of wolf moved neither shape. The
count leg in the same job reads the syscalls per request unchanged
(keepalive **6.30 vs nginx 6.14**, close **10.24 vs 10.13**; lobo#13:
6.27 and 10.20), so the gap is not more calls. Where the time goes is
`docs/PROFILE.md`'s lobo#45 addendum: at one hand the keepalive gap is
lobo's user space (lobo + libc 24.5 % of the hand's samples), and four
hands pay what one does not (+14.6 µs a connection and +4.8 µs a
request from N=1 to N=4, where nginx's cost falls or holds).

### 2026-10-02 · macOS arm64 · the M5 Pro laptop (18 cpus) · lobo#45: trunk's source at wolf 0.2.20 · **VALID (3 of 4)** · **MET on both shapes** (close 1.031x, keepalive 1.037x)

The bar re-taken at the 0.2.20 pin on the development box, which
other lanes and the user's own processes share (bun, qemu, a
Rust build, the window server); it was not quiet in any absolute
sense, and the tool's rule is the measure: load(1m) **2.80** at the
start (under 3.0; 6.98 by the end, the set's own generators
included). lobo is the darwin release build of `f6195bc`'s `src/`
(trunk's source) compiled with the published wolf 0.2.20 archive
(`c8a3f1a3…`) and lupin 0.1.43 (`24d3e8f1…`), binary `5c7818e3…`;
nginx 1.30.4 (the pin's configure line, `09e61975…`); `ab` 2.3
(macOS's); 5 pairs × `ab -t 5`, c=32 over 4 generators, no failed
request, 19:47–19:51Z:

| cell | shape | lobo req/s | nginx req/s | nginx ÷ lobo median [min, max] | lobo / nginx cores | ab cores max |
|---|---|---|---|---|---|---|
| **N=18 c=32** | close | 21,231 | 22,060 | **1.031x** [0.994, 1.048] | 5.92 / 4.13 | 0.37 |
| **N=18 c=32** | keepalive | 118,422 | 123,238 | **1.037x** [1.020, 1.063] | 10.39 / 12.70 | 0.37 |
| N=1 c=32 (REFUSED) | close | 33,608 | 33,626 | 0.994x [0.961, 1.028] | 0.68 / 0.58 | 0.28 |
| N=1 c=32 (REFUSED) | keepalive | 83,302 | 88,107 | 1.062x [0.966, 1.126] | 0.97 / 0.96 | 0.28 |

The N=1 cell is refused on nginx's keepalive spread (1.173 > 1.15),
the P/E-core swing this box puts on every one-process row; under the
refusal scope the gating verdict stands. PREDICTED (§3 P3): close
0.95–1.10x, keepalive 0.98–1.15x. **Measured inside both bands.**
Against lobo#7's quiet set at 0.2.8 (1.033x / 1.072x) the close cell
holds and keepalive is 0.035 nearer. lobo's close cell costs more cpu
than nginx's (5.92 against 4.13 cores for the same rate) — the herd
that linux shows as time shows here as cores. W8's macOS standing:
**MET on both shapes at 0.2.20.**

### 2026-10-02 · linux x86-64 · the 16-cpu Linux host (16 cpus) · lobo#45: trunk's source at wolf 0.2.20 · **REFUSED ×3** (nginx's N=16 cell would not hold still; indicative, not a result)

A new host for this ledger: the 16-cpu Linux host, Intel i9-11900K, 8 cores × 2
threads = **16 cpus**, so N = 16; CachyOS, the org's pool box, shared
this afternoon with two other lanes. It is not the bar's
linux host (that is the CI runner, above) and no ratio here compares
with a runner row. `ab` is not installed on the 16-cpu Linux host; the lane built
ApacheBench 2.3 (`<$Revision: 1934973 $>`) from Apache's source
tarballs (apr 1.7.6, apr-util 1.6.5, httpd 2.4.69, each digest-checked)
into the lane's own directory, binary `05f2f6d5…`. lobo is the 0.2.20
release build of `f6195bc` (trunk's source), `6d0fca17…` — the same
bytes as lobo#44's head build; nginx 1.30.4, `65595ac2…`. Three sets,
each refused by the tool on the oracle-stability rule (nginx's five
runs on a shape spread more than 1.15) and on nothing else — load,
generator and failure checks all held:

| set (UTC) | load(1m) at start | N=16 close | N=16 keepalive | N=1 close | N=1 keepalive | refused on |
|---|---|---|---|---|---|---|
| k1 19:48 | 0.34 | 1.838x [1.403, 1.861] | 1.967x [1.925, 2.339] | 1.167x [1.151, 1.171] | 1.202x [1.191, 1.242] | nginx close 1.336, keepalive 1.259 |
| k2 19:54 | 0.96 | 1.547x [1.437, 1.876] | 2.087x [1.790, 2.346] | 1.151x [1.061, 1.167] | 1.216x [1.128, 1.229] | nginx close 1.322, keepalive 1.256 |
| k3 20:49 | 1.89 (5m 2.08; wolf-lang#512's lupin at one core) | 1.866x [1.706, 1.929] | 2.041x [1.564, 2.242] | 1.165x [1.120, 1.221] | 1.183x [1.141, 1.227] | nginx keepalive 1.221 |

Medians of the medians, indicative only: N=16 close ~1.84x and
keepalive ~2.04x (nginx 144–190k and 745–922k req/s; lobo 97–102k
and 393–474k); N=1 close ~1.17x and keepalive ~1.20x, which is the
runner's N=1 shape. nginx moved between two levels pair to pair (close
~142k or ~190k, keepalive ~745k or ~925k) with lobo moving in the same
pairs, so the refusals are the box, not one server; the third set
waited 40 minutes for load under 2 and did not get it. PREDICTED (§3
P2): close 1.00–1.20x, keepalive 1.10–1.40x. **Falsified on both
shapes, by a factor that no refusal explains**: every pair of all
three sets has N=16 close above 1.40 and keepalive above 1.56. The
cells this box adds to the runner's are the sixteen-hand ones, and
`docs/PROFILE.md`'s lobo#45 addendum reads why off `/proc`: at sixteen
hands lobo's close shape spends **66 µs of cpu a connection against
nginx's 17** (the herd, every hand awake for every accept), and its
keepalive hands sit **idle three quarters of the time** with the
connections spread 4x unevenly across them.


### 2026-09-11 · linux x86-64 · the CI runner (ubuntu-latest, 4 cpus) · lobo#17: the route index ÷ trunk, TWO TREES ON ONE VM · **VALID** · **NOT MET on both shapes** (close 1.197x, keepalive 1.263x — the FAST class); **the change is NOT VISIBLE: lobo#17 ÷ trunk 0.983–0.992x on all four cells**

The two-tree instrument, run 34631705651 (`parity=true
ref_tree=8fa95fd this_name=lobo#17 ref_name=trunk`), load 1.81 after the
settle loop, nginx close **53.0k**, keepalive **168.8k** — the FAST
class, roughly double the VM the earlier sets drew, so these ratios are not
comparable to theirs; the comparison this set is FOR is the third
ratio column, where both lobos are the same binary but for the route.
lobo#17 is `b6f29f2` (the route index), `trunk` is `8fa95fd`, built
beside it with the same toolchain; both on lobo's default `listen`
line, nginx on its default — the bar's configuration under B1's
ruling above. 5 pairs × `ab -t 5`, c=32 over 4 generators, the two
lobos alternating pair by pair, no failed request in thirty runs:

| cell | shape | lobo#17 req/s | trunk req/s | nginx req/s | nginx ÷ lobo#17 median [min, max] | nginx ÷ trunk | **lobo#17 ÷ trunk** median [min, max] | cores lobo#17 / trunk / nginx |
|---|---|---|---|---|---|---|---|---|
| **N=4 c=32** | close | 44,226 | 44,411 | 52,958 | **1.197x** [1.189, 1.201] | 1.187x [1.176, 1.198] | **0.990x** [0.988, 1.001] | 1.79 / 1.78 / 1.56 |
| **N=4 c=32** | keepalive | 133,412 | 134,926 | 168,777 | **1.263x** [1.262, 1.280] | 1.251x [1.244, 1.297] | **0.990x** [0.976, 1.013] | 2.59 / 2.61 / 2.39 |
| N=1 c=32 | close | 32,919 | 33,320 | 37,868 | 1.146x [1.136, 1.164] | 1.134x [1.127, 1.143] | **0.992x** [0.980, 0.992] | 0.99 / 0.99 / 0.99 |
| N=1 c=32 | keepalive | 57,671 | 56,026 | 70,823 | 1.237x [1.194, 1.361] | 1.265x [1.173, 1.337] | **0.983x** [0.955, 1.081] | 1.00 / 1.00 / 1.00 |

PREDICTED (`docs/PROFILE.md`'s lobo#17 addendum, written before the
dispatch): **NOT VISIBLE** — lobo#17 ÷ trunk 1.00 [0.98, 1.02] on every
cell, because ~1% of a request is under this instrument's floor
(lobo#12's no-op read 1.005x [0.998, 1.006]). **Measured: 0.990 / 0.990 /
0.992 / 0.983**, every median inside the predicted band, every
bracket containing or abutting 1.00 — and the medians sit just BELOW
one, the opposite sign to a saving the profile leg measured at 0.45
points of the hand's cpu. That is what under-the-floor looks like,
and it is the finding: **the profile can see this change and the bar
cannot.** The count leg has nothing to read either — the change adds
and removes no syscall, and the profile leg's `strace -c` on one hand
confirms it (per request, both trees: `writev`/`openat`/`recvfrom`/
`read`/`statx` 1.000, `close` 1.001 vs 1.000, `poll` 0.033 vs 0.031,
`futex` 0.068 vs 0.068).

**The bar's own row is unchanged by this lane** and stays where lobo#15
left it: on lobo's default, NOT MET on both shapes; with
`listen … reuseport`, close MET at 1.089x on lobo#15's VM. Under B1's
ruling the default is the row that gates.

### 2026-09-11 · linux x86-64 · the CI runner (ubuntu-latest, 4 cpus) · lobo#15: `listen … reuseport` ÷ trunk, TWO TREES ON ONE VM · **VALID** · at lobo's default **NOT MET on both shapes** (close 1.138x, keepalive 1.269x, the slow class); with the flag **close 1.089x MET**, keepalive 1.257x NOT MET

The two-tree instrument, run 34603185051 (`parity=true
ref_tree=d3dec23 listen_args=reuseport this_name=lobo#15 ref_name=trunk`),
load 1.73 after the settle loop, nginx close **25.4k**, keepalive
86.1k — the SLOW class (lobo#13's row was on it too). lobo#15 is `7bd615f`
with `listen 127.0.0.1:PORT reuseport;` in ITS config only
(`LOBO_LISTEN_ARGS`, 1c24a39): each hand binds its own `SO_REUSEPORT`
member and the master binds nothing. `trunk` is `d3dec23` — lobo#13's
tree, the inherited socket — built beside it with the same toolchain
and measured on the bare line, lobo's default. nginx 1.30.4 on ITS
default (no `reuseport`), 5 pairs × `ab -t 5`, c=32 over 4 generators,
the two lobos alternating pair by pair:

| cell | shape | lobo#15 req/s | trunk req/s | nginx req/s | nginx ÷ lobo#15 median [min, max] | nginx ÷ trunk | **lobo#15 ÷ trunk** median [min, max] | µs cpu a request, lobo#15 / trunk / nginx |
|---|---|---|---|---|---|---|---|---|
| **N=4 c=32** | close | 23,314 | 22,368 | 25,423 | **1.089x** [1.085, 1.111] | **1.138x** [1.131, 1.160] | **1.044x** [1.028, 1.053] | **73.3 / 79.6 / 62.1** |
| **N=4 c=32** | keepalive | 68,576 | 67,912 | 86,098 | **1.257x** [1.236, 1.275] | **1.269x** [1.256, 1.277] | 1.016x [0.992, 1.018] | 38.8 / 38.7 / 28.7 |
| N=1 c=32 | close | 15,567 | 15,362 | 15,228 | 0.978x [0.969, 0.993] | 0.991x [0.973, 0.994] | 1.013x [0.999, 1.016] | 64.2 / 65.1 / 65.0 |
| N=1 c=32 | keepalive | 30,307 | 29,386 | 35,401 | 1.185x [1.127, 1.250] | 1.173x [1.154, 1.223] | 0.974x [0.941, 1.050] | 33.0 / 34.0 / 28.2 |

PREDICTED (the lobo#15 addendum, before the dispatch): the flag's delta
on N=4 close 1.05–1.12x with 66–72 µs a connection (measured 1.044x
and 73.3 — the shape right, the size at the bracket's low edge; the
count says why: the probe `poll` grew 1.27 → 1.58 while `accept4`,
`epoll_ctl`, `epoll_wait` and the eventfd pair went to their floors,
10.29 → 9.76 calls a connection against nginx's 10.13); keepalive N=4
0.95–1.01 (measured 1.016x — no hash-imbalance cost); N=1 1.00 ± 0.01
(1.013x / 0.974x, the N=1 keepalive cell swinging as it always has).

**Read: the bar has TWO numbers on the close cell now, and which one
gates is a question about lobo's default, not about the measurement.**
The bar's own config is lobo's default, and lobo's default is nginx's
— the inherited socket, off-by-default `reuseport` — so the gating row
is **1.138x NOT MET**; the flag the operator writes reads **1.089x MET**
against nginx's default on the same VM, which is the first MET on a
linux N=4 cell in this ledger. A set with nginx's own `reuseport`
beside lobo's (the like-for-like) was not taken. The keepalive cell
moved by nothing on either tree (1.269x / 1.257x): the ~6 µs a request
four hands pay over one is not the accept path — `docs/PROFILE.md`'s
lobo#15 addendum reads it off all four hands at once as preemption, 0.35
involuntary switches a request, paid evenly.

**The other candidate's set is named here and not entered**: run
34603232342, a probe branch (a zero accept budget, which the runtime reads
as no budget) ÷ trunk, **REFUSED** on one keepalive run that stalled
at 0.446x with a generator that never finished — a hand parked with
its connections until a SYN that never came. Not a result; the
refusal is the `c893226` bug reproduced, and it is the measurement.

### 2026-09-11 · linux x86-64 · the CI runner (ubuntu-latest, 4 cpus) · lobo#13: the release pair (wolf v0.2.11, lupin 0.1.33), ONE tree · **VALID** · **NOT MET on both shapes** (close 1.139x, keepalive 1.282x on the slow class); N=1 close **0.994x** — one hand is AT parity

The `94af3b4` instrument, run 34598621850 (`parity=true this_name=lobo#13`),
load 1.73 after the settle loop, nginx close **25.6k**, keepalive
87.8k — the runner's SLOW class (lobo#10's row was 1.161x / 1.286x on
this class; lobo#12's the same two numbers on the fast class). lobo#13 is
`92c373b`: lobo's source at trunk `d792290` (lobo#12's router) built by
wolf **0.2.11** (pin c9237c1) from the release archive's toolchain —
the serving path's runtime is fc07cc5's byte for byte (the lobo#13
addendum in `docs/PROFILE.md` reads the diff), so this row is lobo#12's
tree on a slow VM, and the number it adds is the one-hand cell. No
ref tree: a one-VM before/after of a PIN is not something the
workflow can take (lobo#12 named it), and the pin-only tree at lobo#12's
sha would refuse this job's toolchain. nginx 1.30.4, 5 pairs × `ab -t
5`, c=32 over 4 generators:

| cell | shape | lobo#13 req/s | nginx req/s | nginx ÷ lobo#13 median [min, max] | lobo#13 / nginx cores | µs cpu per request, lobo#13 / nginx |
|---|---|---|---|---|---|---|
| **N=4 c=32** | close | 22,447 | 25,627 | **1.139x** [1.128, 1.153] | 1.77 / 1.57 | 78.9 / 61.3 (**+17.6**) |
| **N=4 c=32** | keepalive | 67,551 | 87,753 | **1.282x** [1.229, 1.309] | 2.64 / 2.46 | 39.1 / 28.0 (**+11.1**) |
| N=1 c=32 | close | 15,371 | 15,213 | **0.994x** [0.973, 1.009] | 1.00 / 0.99 | 65.1 / 65.1 (**0.0**) |
| N=1 c=32 | keepalive | 29,230 | 34,496 | **1.171x** [1.156, 1.221] | 1.00 / 1.00 | 34.2 / 29.0 (**+5.2**) |

PREDICTED (the lobo#13 addendum, before the pin was staged): the same
tree's timing as lobo#12's on whatever class the VM is — keepalive ~1.29x
(right: 1.282x), close ~1.16x (1.139x, inside the pair spread of a
class change). The last column is new to the ledger and is the number
the profile is priced against: cores ÷ req/s, the cpu one request
costs each server, which the sets before this one carried as two
columns and never divided.

**Read across the cells, with the profile beside it** (`docs/PROFILE.md`,
the lobo#13 addendum): **at ONE hand the close shape is AT PARITY** —
0.994x, and 65.1 µs of cpu a connection on both servers to the tenth —
and the keepalive shape is 17% off at **5.2 µs a request, which is
lobo's user space** (the profile at N=1 keepalive: 14.3% lobo-release
+ 5.7% libc of a 34 µs request ≈ 6.8 µs, against nginx's ~3% user
space ≈ 0.9 µs). **At FOUR hands both shapes pay what one hand does
not**: close +17.6 µs a connection where one hand pays +0.0 (lobo's
per-connection cpu grows 65 → 79 µs across the cells while nginx's
FALLS 65 → 61 — the herd, lobo#5 / wolf-lang#267: the count's `poll`
1.28, `accept4` 1.08, `futex` 0.36, the reactor's `epoll_wait` 0.14 /
`epoll_ctl` 0.15 per connection, and the profiled hand's
`wolf-reactor` thread at 1.74% of its cpu), keepalive +11.1 µs where
one hand pays +5.2 (lobo 34 → 39 µs across the cells, nginx 29 → 28;
the count says the pass frequency is nginx's own — `poll` 0.15 a
request against `epoll_wait` 0.13 — so what a lobo pass costs at eight
connections a hand is the row, not how often it runs).

**W8 restated for linux, the count beside the timing, at the release
pin.** Count: keepalive **6.27 vs 6.14** (+0.13), close **10.20 vs
10.13** (+0.06) — the runtime's pin bump moved no per-request row.
Timing: keepalive **1.282x**, close **1.139x** at N=4 — **NOT MET on
both shapes**; the count does not claim the bar. What remains has a
cell and a name on each shape: on close, nothing at one hand and the
herd at four; on keepalive, ~5 µs of user space a request at one hand
(the runtime's copies and allocations, #298/#299/#191, beside lobo's
own parser and loop — priced row by row in the profile) and ~6 µs
more at four that neither the count nor a one-hand profile shows.
macOS: lobo#7's MET stands as the last valid macOS set; no macOS set was
taken this sprint (the box carried two compiler lanes; load 3.1–3.8).

### 2026-09-11 · linux x86-64 · the CI runner (ubuntu-latest, 4 cpus) · lobo#12: the router at fc07cc5 ÷ the pin-only tree, ONE VM · **VALID** · **NOT MET on both shapes** (close 1.161x, keepalive 1.286x on the fast class)

The instrument, run 34554232695 (`parity=true ref_tree=08d9362
ref_name=pin-only this_name=lobo#12`), load 1.70, nginx close **46.4k**,
keepalive 150k — the runner's FAST class. lobo#12 is `3c064d2` (the
lobo#12 CHANGELOG entry: `serve.classify`, one `fs_open_mode(p, 5)` and
one `fs_fstat`, the kind table's stat half retired), `pin-only` is
`08d9362` (the same pin, the OLD router — `is_file_warm` and its
table), **both at wolf `0.2.10+dev.fc07cc5`**: the ref tree must pin
the toolchain the job staged, so the accept posture wolf-lang#306 brought is
in BOTH columns and this set isolates the router half alone. nginx
1.30.4, 5 pairs × `ab -t 5`, c=32 over 4 generators:

| cell | shape | lobo#12 req/s | pin-only req/s | nginx req/s | nginx ÷ lobo#12 median [min, max] | nginx ÷ pin-only | **lobo#12 ÷ pin-only** median [min, max] | lobo#12 / pin-only / nginx cores |
|---|---|---|---|---|---|---|---|---|
| **N=4 c=32** | close | 39,860 | 39,731 | 46,383 | **1.161x** [1.138, 1.179] | 1.167x [1.145, 1.185] | **1.005x** [0.998, 1.006] | 1.81 / 1.81 / 1.62 |
| **N=4 c=32** | keepalive | 116,787 | 117,010 | 150,231 | **1.286x** [1.279, 1.291] | 1.292x [1.281, 1.295] | **1.004x** [0.993, 1.005] | 2.67 / 2.68 / 2.45 |
| N=1 c=32 | close | 28,640 | 28,148 | 30,487 | 1.065x [1.062, 1.082] | 1.084x [1.075, 1.096] | **1.017x** [1.013, 1.018] | 0.99 / 0.99 / 0.99 |
| N=1 c=32 | keepalive | 50,986 | 50,985 | 63,186 | 1.248x [1.207, 1.273] | 1.248x [1.201, 1.311] | **1.000x** [0.983, 1.049] | 1.00 / 1.00 / 1.00 |

PREDICTED before the set was read (PR #12's comment, 02:28Z, the run
in flight): lobo#12 ÷ pin-only **~1.00 on both shapes** [0.98, 1.03];
nginx ÷ lobo#12 keepalive **~1.29x** unchanged; nginx ÷ lobo#12 close
**~1.08x** [1.05, 1.12], pricing the accept side's two syscalls per
connection at the earlier ~2–3.5% each against lobo#10's 1.161x.
MEASURED: the router half is **1.005x / 1.004x** at N=4 — right, and
exactly what the count said it would be (the kind table had already
taken the path stat's unit; `classify` removes a lookup, not a
syscall); keepalive **1.286x** — right; close **1.161x — WRONG**, and
wrong in the direction that matters: the ledger's lobo#10 row read
1.161x on the SLOW class with the old accept posture, this row reads
1.161x on the FAST class with the new one, and nothing in a
cross-class comparison can tell those apart. What can be said on one
VM: both trees here carry wolf-lang#306's posture and both sit at 1.16x, so
whatever the two syscalls were worth in time, the close cell's gap
after them is **16% with the syscall count at +0.03 per request** —
the count's whole remaining excess is three hundredths of a call.
The instrument's limit is named rather than worked around: the ref
tree must pin the toolchain the job staged, so a one-VM before/after
of a PIN is not something this workflow can take; a set with the
0.2.9 tree beside this one would need two staged toolchains in one
job.

**W8 restated for linux, the count beside the timing.** Count:
keepalive 6.25 against 6.15 (+0.10, 1.02x), close 10.16 against 10.13
(+0.03, 1.003x). Timing: keepalive 1.286x, close 1.161x — **NOT MET
on both shapes**, N=4. The count now says, on both shapes, that the
remaining gap is NOT syscalls: lobo makes nginx's calls, to a
hundredth on close, and is 16% slower at 1.81 cores against nginx's
1.62; on keepalive it is 29% slower at 2.67 cores against 2.45 with
a tenth of a call more per request. The timing says the bar is not
met, and the count does not claim it. Where the time is: lobo#10's
reading stands for keepalive (the string runtime and the kernel's
transmit path, `docs/PROFILE.md`), and for close the herd's parks —
`accept4` still 1.08 per connection, `poll` 1.28, `futex` 0.32,
`epoll_wait` 0.14 of the reactor thread's — are the rows that have
no nginx counterpart and a wait behind each (lobo#5, wolf-lang#267),
which a count shows as a fraction of a call and a profile shows as a
park. N=1 close reads 1.065x, inside the bar on the non-gating cell.
macOS: lobo#7's MET stands as the last valid macOS set; no macOS set
was taken this sprint (the box carried two compiler lanes).

### 2026-09-10 · linux x86-64 · the CI runner (ubuntu-latest, 4 cpus) · lobo#10: the head memo and the byte views ÷ the pin, ONE VM · **VALID** · **NOT MET on both shapes** (close 1.161x, keepalive 1.286x on the slow class)

The instrument, run 34536710553 (`parity=true ref_tree=c58b4f1
ref_name=pin this_name=lobo#10`, the profile leg on the keepalive shape
and the count leg in the same job), load 1.72, nginx close **25.2k**
— the runner's SLOWEST class (the lobo#9 pin set's, 25.2k), so the
ratios sit where that class puts them and the DELTA is the number.
lobo#10 is `8a14d2a` (the lobo#10 CHANGELOG entry: the response head
memoized beside the kind table, the path and the header names as
views, the reader adopting the read, no trace lists on the route, no
histogram list per observation), `pin` is trunk `c58b4f1`, both at
wolf 0.2.9, nginx 1.30.4, 5 pairs × `ab -t 5`, c=32 over 4
generators:

| cell | shape | lobo#10 req/s | pin req/s | nginx req/s | nginx ÷ lobo#10 median [min, max] | nginx ÷ pin | **lobo#10 ÷ pin** median [min, max] | lobo#10 / pin / nginx cores |
|---|---|---|---|---|---|---|---|---|
| **N=4 c=32** | close | 21,920 | 20,273 | 25,242 | **1.161x** [1.134, 1.168] | 1.247x [1.225, 1.265] | **1.081x** [1.074, 1.089] | 1.79 / 1.92 / 1.62 |
| **N=4 c=32** | keepalive | 66,790 | 51,044 | 85,874 | **1.286x** [1.281, 1.298] | 1.687x [1.657, 1.693] | **1.306x** [1.288, 1.322] | 2.62 / 2.84 / 2.46 |
| N=1 c=32 | close | 14,688 | 12,028 | 14,851 | 1.021x [0.987, 1.041] | 1.240x [1.214, 1.267] | **1.218x** [1.190, 1.256] | 1.00 / 1.00 / 0.99 |
| N=1 c=32 | keepalive | 29,307 | 18,394 | 33,748 | 1.163x [1.145, 1.190] | 1.824x [1.791, 1.870] | **1.551x** [1.534, 1.624] | 1.00 / 1.00 / 1.00 |

PREDICTED before the dispatch (the CHANGELOG entry): N=1 keepalive
+8% [+4, +14], N=4 keepalive +7% [+3, +12], N=4 close +3% [0, +6],
N=1 close +3% [0, +6]; the ratio on the fast class keepalive 1.82x →
~1.70x. MEASURED: **+30.6% on the N=4 keepalive cell, +55.1% at N=1
keepalive, +8.1% and +21.8% on the close cells** — every cell past
the top of its band by a factor of two to four, with the bands
[1.288, 1.322] and [1.534, 1.624] not touching 1.0 anywhere. The
prediction priced the string runtime at the ~13% of a keepalive
request lobo#9's `perf` leaves had summed (`malloc`/`cfree`/`realloc`
~4.7, `ambient_alloc` + `strbuf_str` 3.2, `find`/`to_lowercase` 2.2,
the page faults 3.1) and took ~80% of that; what it did not price is
what those leaves were NOT counting — the inclusive cost of ~110
arena bumps behind a mutex, ~245 libc calls and 6.4 KB of copies per
request spread over the kernel's own `brk`/fault path and the cache
lines they pushed out — and the profile leg in the same job says so:
one hand under `ab -k` answered **31,047 req/s** against
**18,625** (pin) in the perf window, the dso split moved from kernel
64.1 / lobo 22.6 / libc 13.1 to **74.4 / 18.2 / 6.9**, and the count
leg read the syscalls per request UNCHANGED (keepalive 6.37 against
nginx's 6.14, close 12.38 against 10.13; `brk` 0.04 → 0.01 is the
arena growing slower). NOT MET on both shapes; what moved is the
keepalive cell on this class, **1.687x → 1.286x** on one VM, and the
close cell 1.247x → 1.161x. W8's linux standing after lobo#10: NOT MET,
close ~1.16x and keepalive ~1.29x on the slow class (the fast class
is not re-measured this sprint); macOS: lobo#7's MET, indicative at
lobo#10 (the entry below).

### 2026-09-10 · macOS arm64 · the M5 Pro laptop (18 cpus) · lobo#10: the head memo and the byte views ÷ the pin, two trees · **REFUSED** (load 5.26; indicative, not a result)

The two-tree instrument on the box the user's daemons held all
day (no quiet window confirmed), 22:18Z, load(1m) 5.26 at the start,
refused by the tool on load and on nginx's N=18 keepalive spread
(1.182), read for SHAPE only: lobo#10 is `8a14d2a` (the lobo#10 CHANGELOG
entry — the response head memoized beside the kind table, the path
and the header names as views, the reader adopting the read, no
trace lists on the route, no histogram list per observation), `pin`
is trunk `c58b4f1`, both at wolf 0.2.9 with the same staged pair,
nginx 1.30.4, 5 pairs × `ab -t 5`, c=32 over 4 generators:

| cell | shape | lobo#10 req/s | pin req/s | nginx req/s | nginx ÷ lobo#10 median [min, max] | nginx ÷ pin | **lobo#10 ÷ pin** median [min, max] | lobo#10 / pin / nginx cores |
|---|---|---|---|---|---|---|---|---|
| N=18 c=32 | close | 18,752 | 18,652 | 18,382 | 0.977x [0.922, 1.004] | 0.977x [0.955, 0.995] | **1.017x** [0.973, 1.058] | 4.54 / 4.69 / 3.09 |
| N=18 c=32 | keepalive | 101,357 | 97,668 | 103,243 | 1.007x [0.985, 1.091] | 1.045x [0.992, 1.058] | **1.038x** [0.909, 1.054] | 8.46 / 8.56 / 9.76 |
| N=1 c=32 | close | 29,504 | 28,828 | 29,906 | 1.065x [1.002, 1.296] | 1.016x [0.957, 1.167] | 0.956x [0.868, 1.096] | 0.70 / 0.78 / 0.60 |
| N=1 c=32 | keepalive | 68,499 | 53,528 | 75,453 | 1.115x [1.034, 1.546] | 1.419x [1.344, 1.440] | **1.280x** [0.918, 1.300] | 0.95 / 0.95 / 0.95 |

PREDICTED (the CHANGELOG entry, before the set): N=1 keepalive +8%
[+4, +14], N=4/18 keepalive +7% [+3, +12], close +3% [0, +6] on both.
Read: the one-hand keepalive cell — the cell the profile was taken
on — moved **+28%** (median; the band is the P/E-core swing this box
puts on every N=1 row), past the top of its band; the eighteen-hand
cells +1.7% and +3.8%, the shape predicted (the hands are not cpu-
bound on this box: 8.5 cores for 100k req/s, the herd and the kernel
in front of the strings); the N=1 close cell is noise either way.
The cores column is the reading the load cannot fake: lobo#10 serves the
same req/s with fewer cores on every cell (4.54 vs 4.69, 8.46 vs
8.56, 0.70 vs 0.78). The macOS standing remains lobo#7's (MET on both
shapes; indicative at 0.2.9 and at lobo#10).

### 2026-09-10 · linux x86-64 · the CI runner (ubuntu-latest, 4 cpus) · lobo#9: the warm kind table ÷ the pin, ONE VM · **VALID** · **NOT MET on both shapes** (close 1.365x, keepalive 1.822x on the fast class)

The instrument, run 34506393898 (`parity=true ref_tree=9a24fde
ref_name=pin this_name=warm`, the count leg in the same job), load
1.95, nginx close **77.2k** — the runner's fastest class (an earlier set met it
once at 75.4k), so the ratios sit where that class puts them and the
DELTA is the number. `warm` is `e568707` + its interface commit (the
router remembers a path's regular-file answer for one second; the
CHANGELOG's lobo#9 entry), `pin` is `9a24fde` (the v0.2.9 pin, nothing
else), both at wolf 0.2.9:

| cell | shape | warm req/s | pin req/s | nginx req/s | nginx ÷ warm median [min, max] | nginx ÷ pin | **warm ÷ pin** median [min, max] | warm / pin / nginx cores |
|---|---|---|---|---|---|---|---|---|
| **N=4 c=32** | close | 56,369 | 55,357 | 77,200 | **1.365x** [1.346, 1.409] | 1.398x [1.365, 1.449] | **1.021x** [1.011, 1.049] | 2.02 / 2.03 / 1.60 |
| **N=4 c=32** | keepalive | 129,474 | 125,874 | 233,456 | **1.822x** [1.744, 1.834] | 1.855x [1.820, 1.884] | **1.027x** [0.993, 1.049] | 2.88 / 2.93 / 2.38 |
| N=1 c=32 | close | 32,789 | 32,601 | 48,325 | 1.481x [1.438, 1.497] | 1.471x [1.468, 1.499] | 1.003x [0.983, 1.027] | 0.99 / 0.99 / 0.99 |
| N=1 c=32 | keepalive | 46,666 | 46,211 | 87,761 | 1.880x [1.849, 1.934] | 1.899x [1.855, 2.085] | 1.006x [0.979, 1.109] | 1.00 / 1.00 / 1.00 |

One syscall fewer per request (`tools/lobo-syscalls`, same job:
`statx` 2 → 1, keepalive 6.31 vs nginx 6.13, close 12.41 vs 10.13)
read as **+2.1% on the close cell and +2.7% on the keepalive cell**
at N=4, inside the bands predicted before the dispatch (+1.5% [0, 3]
and +3.5% [1.5, 5.5]); the N=1 cells +0.3% and +0.6% (the keepalive
one under its +3% [1, 5] band). The earlier ~3.5% per call was three
calls on the 28k class; one call on the 77k class is ~2–3%. NOT MET
on both shapes. What the count leaves: 6.31 calls against 6.13 and
1.82x slower on keepalive — the gap on this cell is not in the
number of calls (`docs/PROFILE.md`, lobo#9's addendum: a third of the
request is the string runtime, the rest the kernel's per-call cost
and the transmit path nginx pays too). macOS, the same two trees,
indicative (load 6.18, refused): warm ÷ pin N=18 close 0.993x
[0.977, 0.998], N=18 keepalive 1.035x [0.965, 1.306], N=1 close
0.997x, N=1 keepalive 1.025x — the same sign on keepalive, noise on
close.

### 2026-09-10 · linux x86-64 · the CI runner (ubuntu-latest, 4 cpus) · lobo#9: the v0.2.9 pin, ONE tree · **VALID** · **NOT MET on both shapes** (close 1.255x, keepalive 1.718x)

The pin moved (wolf 0.2.8 → 0.2.9, lupin 0.1.27 → 0.1.29; nothing on
the request path — the lobo#9 CHANGELOG entry classes the train) and
the linux standing was re-taken as a single-tree set, run 34504504973
(`parity=true`, plus the profile and count legs in the same job),
load 1.99, lobo `9a24fde` (0.1.0+dev at wolf 0.2.9 pin 4c60946),
nginx 1.30.4, 5 pairs × `ab -t 5`, c=32 over 4 generators. nginx's
own close rate names the VM class: **25.2k**, the slowest class the
series met (its control run read 25.6k; the earlier rows sat on the 28–29k
class), so the ratio and not the rate is the number:

| cell | shape | lobo req/s | nginx req/s | nginx ÷ lobo median [min, max] | lobo cores | nginx cores | ab max |
|---|---|---|---|---|---|---|---|
| **N=4 c=32** | close | 20,086 | 25,214 | **1.255x** [1.245, 1.262] | 1.96 | 1.57 | 0.71 |
| **N=4 c=32** | keepalive | 49,711 | 85,423 | **1.718x** [1.704, 1.752] | 2.87 | 2.46 | 0.71 |
| N=1 c=32 | close | 11,979 | 14,925 | 1.246x [1.229, 1.296] | 1.00 | 0.99 | 0.41 |
| N=1 c=32 | keepalive | 19,332 | 34,415 | 1.771x [1.658, 1.883] | 1.00 | 1.00 | 0.41 |

PREDICTED before the dispatch (the CHANGELOG entry): close 1.26x
[1.22, 1.32], keepalive 1.65x [1.58, 1.75] on the 28–29k class;
measured 1.255x and 1.718x on a slower class, both inside the
bands, the keepalive cell at the band's top edge — the pin carries
nothing, and a slower VM widens the keepalive cell (the earlier series
read 1.78–2.09x on keepalive across classes). The generators sat at
0.71 cores on the N=4 cells, under the 0.90 ceiling and the highest
this ledger has recorded on the runner (a slow VM class costs ab
too). NOT MET on both shapes; W8's linux standing is unchanged by
the pin. The count leg and the profile leg of the same run are in
`docs/PROFILE.md` (lobo#9's addendum).

### 2026-09-10 · macOS arm64 · the M5 Pro laptop (18 cpus) · lobo#9: the v0.2.9 pin · **REFUSED** (load 5.31; indicative, not a result)

The box carried the user's daemons all day (the Photos indexer,
per the orchestrator) and no window was confirmed, so the pin's
macOS set is indicative by the rule: lobo `9a24fde` at wolf 0.2.9,
nginx 1.30.4, 16:50Z, load(1m) 5.31 at the start, 5 pairs × `ab -t
5`, c=32 over 4 generators, refused by the tool on load only (exit
3; the oracle held, nothing failed, ab at 0.36 cores):

| cell | shape | lobo req/s | nginx req/s | nginx ÷ lobo median [min, max] | lobo cores | nginx cores |
|---|---|---|---|---|---|---|
| N=18 c=32 | close | 20,595 | 21,306 | 1.032x [1.002, 1.091] | 5.52 | 3.79 |
| N=18 c=32 | keepalive | 106,929 | 118,550 | 1.066x [0.995, 1.169] | 9.77 | 11.53 |
| N=1 c=32 | close | 32,734 | 33,078 | 0.995x [0.943, 1.125] | 0.77 | 0.59 |
| N=1 c=32 | keepalive | 55,174 | 87,068 | 1.522x [1.477, 2.970] | 0.96 | 0.97 |

Read for shape only: lobo#7's VALID standing (close 1.033x, keepalive
1.072x, N=1 close 0.985x, N=1 keepalive 1.474x) to the hundredth on
every cell, on a box three times as loaded — the pin moves nothing
here either. The macOS standing remains lobo#7's (MET on both shapes);
a VALID set at 0.2.9 is owed to the ledger by the next lane that
gets a quiet window.

### 2026-09-09 · macOS arm64 · the M5 Pro laptop (18 cpus) · lobo#7: THE QUIET SET · **VALID (3 of 4)** · **MET on both shapes** (close 1.033x, keepalive 1.072x)

The set this ledger has owed since `94af3b4`. The box went quiet at
20:20Z — the first time in three waves — and four sets were taken at
trunk `d0a1e67` (lobo 0.1.0+dev, wolf 0.2.8 pin 5c729e8, nginx
1.30.4), load(1m) read and recorded before each, the box let back
down to under 3.0 between them. THREE were VALID and one was
REFUSED by the tool on the gating cell's oracle spread; the refused
set is named below and is not averaged into anything:

| set | load(1m) at start | N=18 close | N=18 keepalive | N=1 close | N=1 keepalive | verdict |
|---|---|---|---|---|---|---|
| 1 · 20:32Z | **1.83** | **1.033x** [1.026, 1.074] · 21,476 vs 22,183 | **1.071x** [1.052, 1.093] · 114,063 vs 122,499 | 0.985x [0.965, 1.042] | 1.474x [1.437, 1.517] | **VALID** |
| 2 · 20:38Z | **2.71** | **1.032x** [1.010, 1.077] · 21,508 vs 22,206 | **1.084x** [1.066, 1.090] · 112,123 vs 121,937 | 0.989x [0.959, 0.998] | 1.483x [1.469, 1.529] | **VALID** |
| 3 · 20:43Z | **2.65** | **1.056x** [1.014, 1.060] · 21,173 vs 22,352 | **1.072x** [1.069, 1.075] · 113,241 vs 121,333 | 0.964x [0.909, 1.051] | 1.431x [1.338, 1.928] | **VALID** |
| 4 · 20:49Z | 2.81 | 1.009x [0.908, 1.114] | 1.064x [1.027, 1.160] | 0.986x | 1.482x | **REFUSED** — nginx N=18 close spread 1.168 > 1.15 |

Cores (Σ cpu ÷ wall over the server's tree, `ps(1)`), the three
valid sets: N=18 close lobo 6.04–6.10 against nginx 4.15–4.26; N=18
keepalive lobo 9.93–10.37 against nginx **12.46–12.62**; N=1 both
shapes lobo 0.78–0.99, nginx 0.58–0.97. Every generator sat at
0.26–0.38 cores, far under the 0.90 ceiling; nothing failed on any
run of any set.

**The standing, from the VALID rows only.** Median of the three set
medians, with the across-set range and the per-pair envelope beside it:

| cell | shape | nginx ÷ lobo (median of 3 sets) | across-set range | per-pair envelope | bar | verdict |
|---|---|---|---|---|---|---|
| **N=18 c=32** | close | **1.033x** | [1.032, 1.056] | [1.010, 1.077] | 1.10 | **MET** |
| **N=18 c=32** | keepalive | **1.072x** | [1.071, 1.084] | [1.052, 1.093] | 1.10 | **MET** |
| N=1 c=32 | close | 0.985x | [0.964, 0.989] | [0.909, 1.051] | — | (does not gate) |
| N=1 c=32 | keepalive | 1.474x | [1.431, 1.483] | [1.338, 1.928] | — | (does not gate) |

**W8 is MET on macOS arm64, on both shapes**: close 1.033x is 6.1%
inside the 1.10 bar, keepalive 1.072x is 2.5% inside it. Three
independent sets agree to ±1.2% (close) and ±0.6% (keepalive), which
is tighter than the bar's own margin on the keepalive cell — the
verdict does not rest on one set landing well.

Read against every macOS row below it, the finding is that **the load
was the whole story on this host.** lobo's N=18 keepalive rate is
113k req/s here against ~85k in the two earlier indicative sets on
a box at load 5–11, while nginx's own number moved only 115k → 122k;
the keepalive gap that read 2.76x (`94af3b4`, load 2.55), 1.62x (the
baseline) and 1.36–1.39x (the pin and gather rows) is **1.07x**
when nobody else is on the box. Nothing in lobo changed between
the earlier macOS sets and these — trunk `d0a1e67` is a docs commit,
and the last source commit under it is `0f2aa93`. The prior
macOS numbers were a measurement of the other lanes, which is
precisely what the quiet-rig rule was written to refuse, and it
refused them.

Two things on this table are new and are not the bar's business:
on the keepalive gating cell lobo reaches 1.07x while burning
**fewer** cores than nginx (10.2 against 12.5), the first cell in
this ledger where it is nearer on both axes at once; and at N=1 on
the close shape lobo is **faster** than nginx (0.985x median, 34.4k
against 34.0k), the first sub-1.0 cell the informative row has held.
The N=1 keepalive cell remains the one place this host is 1.47x
adrift, and it is the per-request read/serve cost with no
distribution in the way — the number a profile leg should take next.

**W8 overall is NOT met**, because W8 is both hosts and linux is not
met: the linux rows read close 1.258x and keepalive 1.652x on the CI
runner's VM class. macOS is met; linux is the gap, and the keepalive
cell there is the larger half of it.

*The oracle had to be rebuilt to take these sets.* The pinned
nginx binary was absent from this box (`tests/differential/bin/` is
gitignored and the machine's copy was gone; the cached source tree
under the shared scratchpad had been emptied by a disk reclaim), and
`tools/lobo-parity` refused every set by name — `REFUSED — pinned
nginx missing`, exit 1 — until it was restored. It was rebuilt by
`docs/DIFFERENTIAL.md`'s one-time recipe at the pinned version, the
tarball's SHA-256 verified against `tests/differential/NGINX-PIN`
(`4261dc9…a08b`, exact match) and `bin/nginx -v` reading
`nginx/1.30.4`. The build was `make -j6` and cost the box under a
minute at load 2.3; the sets began from load 1.83.

### 2026-09-09 · linux x86-64 · the CI runner (ubuntu-latest, 4 cpus) · TWO TREES ON ONE VM · **VALID** · the gather read (lobo#6 closed)

The instrument an earlier entry said nobody had: `tools/lobo-parity` with
`LOBO_REF` (and `ci.yml`'s `ref_tree`) builds two lobos beside each
other with the same staged toolchain and runs THREE fresh servers per
pair on one VM — this tree, the reference, nginx, the two lobos
alternating their order pair by pair — so the delta this ÷ ref is a
same-box statistic with its own min and max, read against that VM's
own nginx. Run 34355608599 (`parity=true ref_tree=965ddda`),
load 1.81, 5 pairs × `ab -t 5`, c=32 over 4 generators, nginx 1.30.4;
`gather` is trunk `7c99905` (`net_writev`), `copy` is the
throwaway branch `965ddda` (the same tree with the earlier
byte-by-byte copy back on the plaintext small arm), both at wolf
0.2.8:

| cell | shape | gather req/s | copy req/s | nginx req/s | nginx ÷ gather median [min, max] | nginx ÷ copy | **gather ÷ copy** median [min, max] | gather / copy / nginx cores |
|---|---|---|---|---|---|---|---|---|
| **N=4 c=32** | close | 21,924 | 21,696 | 28,337 | **1.301x** [1.282, 1.315] | 1.310x [1.286, 1.334] | **1.005x** [1.003, 1.017] | 2.00 / 2.01 / 1.60 |
| **N=4 c=32** | keepalive | 53,509 | 52,708 | 97,812 | **1.820x** [1.809, 1.876] | 1.857x [1.843, 1.900] | **1.020x** [1.001, 1.034] | 2.95 / 2.95 / 2.43 |
| N=1 c=32 | close | 13,255 | 13,206 | 18,984 | 1.433x [1.424, 1.553] | 1.447x [1.399, 1.520] | 0.998x [0.977, 1.031] | 1.00 / 1.00 / 0.99 |
| N=1 c=32 | keepalive | 23,571 | 23,063 | 43,651 | 1.846x [1.820, 1.881] | 1.872x [1.825, 1.926] | 1.014x [0.971, 1.058] | 1.00 / 1.00 / 1.00 |

The delta's own pair spread on the gating cells is ±1.5%: this
instrument reads to ~2% where the six-VM series spread 13%. The
gather is +0.5% (close) and +2.0% (keepalive) over the copy on this
host, within noise at N=1 — not the ~10% worse lobo#6 was filed on
(two VM classes, as the correction said) and not the +10–15%
this sprint predicted from macOS's refused N=1 cells. The number is
the PARITY leg's; the profile leg (`tools/lobo-profile`, `strace -c`
on the one serving process under the close shape, same run) confirms
the shape without a rate: 10,972 `writev` where the copy has 11,065
`sendto`, every other count per request identical. Beside the earlier
series: this VM's nginx close 28.3k is the pin run's class, and the
ratio 1.301x is that run's 1.300x to a thousandth. NOT MET on both
shapes; W8's linux standing is unchanged by a lane that built an
instrument and moved two path stats.

### 2026-09-09 · linux x86-64 · the CI runner (ubuntu-latest, 4 cpus) · `fs_fstat` ÷ the gather, ONE VM · **VALID** · **NOT MET on both shapes** (close 1.258x, keepalive 1.652x)

The same instrument, run 34362397588 (`parity=true ref_tree=7c99905`),
load 1.95, nginx close 28,860 (the same VM class as the row above),
`fstat` = `0f2aa93` (open first, kind/size/mtime off the handle,
every arm reads through it), `gather` = trunk `7c99905`:

| cell | shape | fstat req/s | gather req/s | nginx req/s | nginx ÷ fstat median [min, max] | nginx ÷ gather | **fstat ÷ gather** median [min, max] | fstat / gather / nginx cores |
|---|---|---|---|---|---|---|---|---|
| **N=4 c=32** | close | 22,956 | 22,094 | 28,860 | **1.258x** [1.240, 1.277] | 1.306x [1.288, 1.326] | **1.038x** [1.036, 1.041] | 1.94 / 2.00 / 1.60 |
| **N=4 c=32** | keepalive | 59,626 | 53,985 | 98,291 | **1.652x** [1.638, 1.671] | 1.832x [1.806, 1.846] | **1.105x** [1.094, 1.111] | 2.86 / 2.95 / 2.43 |
| N=1 c=32 | close | 14,277 | 13,286 | 19,190 | 1.347x [1.304, 1.396] | 1.434x [1.401, 1.487] | 1.090x [1.023, 1.100] | 1.00 / 1.00 / 0.99 |
| N=1 c=32 | keepalive | 26,887 | 23,318 | 42,806 | 1.601x [1.576, 1.633] | 1.841x [1.779, 1.883] | 1.129x [1.127, 1.171] | 1.00 / 1.00 / 1.00 |

Three syscalls fewer per file request (`strace -c`, same run: `statx`
4 → 2, `read` 2 → 1, ~15.3 → ~12.2 calls per request) read as
**+3.8% on the close cell and +10.5% on the keepalive cell** at
N=4, +9–13% at N=1, every delta's spread under ±2%. The earlier "within
noise" does NOT hold on the syscall-first runtime on linux: with
the reactor trips gone, three kernel entries are a tenth of a
keepalive request. Above this sprint's prediction (~1.03x) by the
same reasoning error as lobo#6's, in the other direction — a
syscall on this VM costs more of a request than a macOS `sample`
leaf share suggested. W8's linux cells move 1.301x → 1.258x and
1.820x → 1.652x on this VM class; NOT MET on both, the keepalive
cell still the larger gap.

### 2026-09-09 · macOS arm64 · the M5 Pro laptop (18 cpus) · two-tree sets · **ALL REFUSED** (load 7.8–8.2; indicative, not a result)

The same two-tree tool on this box, `LOBO_THIS`/`LOBO_REF` naming
two scratch worktrees' binaries, taken under the other lanes'
gauntlets with no window announced (the orchestrator said the floor
had not moved). The N=1 cells refused on their own spread as ever:

| trees (this ÷ ref) | load(1m) | N=18 close | N=18 keepalive | this ÷ ref N=18 close | this ÷ ref N=18 keepalive | N=1 close (refused) | N=1 keepalive (refused) |
|---|---|---|---|---|---|---|---|
| gather `7c99905` ÷ copy `965ddda` | 7.81 | 0.991x · 20,085 vs nginx 19,403 | 1.375x · 85,599 vs 115,830 | **0.989x** [0.976, 1.036] | **0.999x** [0.986, 1.095] | 0.998x [0.491, 1.109] | 1.126x [0.618, 1.176] |
| fstat (`fs_fstat` on the small and streamed arms) ÷ gather `7c99905` | 9.77 | 1.008x · 11,781 vs nginx 11,723 | 1.145x · 58,502 vs 69,980 | **1.016x** [0.998, 1.026] | 1.102x [0.628, 1.544] | 0.980x [0.920, 1.019] | 1.082x [1.002, 1.104] |

Read for shape only: the gather is nothing at eighteen hands here
(the earlier reading, again), and the fstat arm is +1.6% on the close
cell with a tight spread and unreadable on the keepalive cell (the
box was at load 9.8 with nginx's own numbers swinging 2x between
pairs). The linux rows above are the result; these say the two hosts
do not disagree.

### 2026-09-09 · macOS arm64 · the M5 Pro laptop (18 cpus) · the baseline window · **REFUSED at the bound** (the box never quieted; one indicative set)

The first deliverable of this series was a QUIET set at trunk `1318cfe`
before any code moved. The window was announced to the orchestrator
at 03:38Z, the other lanes held their gauntlets, and a waiter polled
`uptime` for load(1m) < 3.0 for fifty minutes (03:38–04:28Z, the
bound stated in the announcement). It never saw it: the one-minute
load read 4.98, 11.37, 8.48, 7.07, 5.41, 4.09, 6.14, 5.06, 7.74,
8.00, 7.08 … 4.81 at the bound, and the residents were not lanes —
`mediaanalysisd` (the user's photo indexer, 15–123% cpu for the
whole window) and `XprotectService` (root, ~50%) — plus one sibling
lane's `cargo xtask ci` the orchestrator named. The quiet baseline
is therefore REFUSED, W8 stays UNMEASURED on macOS, and no macOS
number in this series is a result. ONE indicative set was taken
at the bound (04:29Z, load 3.92 at the start, rising to 20 as the
other lanes' gauntlets resumed during it), so the two hosts' series
can be read side by side; the tool refused it on load and on
nginx's N=18 keepalive spread (1.278). lobo 0.1.0+dev at wolf 0.2.6
pin 398e5f5, nginx 1.30.4 (a log kept outside the repository):

| cell | shape | lobo req/s | nginx req/s | nginx ÷ lobo median [min, max] | lobo cores | nginx cores | ab max | load(1m) during |
|---|---|---|---|---|---|---|---|---|
| N=18 c=32 | close | 19,093 | 20,919 | 1.096x [0.937, 1.183] | 6.24 | 3.28 | 0.34 | 3.92 → 20.3 |
| N=18 c=32 | keepalive | 60,950 | 113,353 | 1.623x [1.508, 1.971] | 8.57 | 9.38 | 0.34 | 3.92 → 20.3 |
| N=1 c=32 (REFUSED) | close | 12,083 | 28,110 | 2.271x [1.833, 2.990] | 0.85 | 0.60 | 0.27 | 16.8 → 8.4 |
| N=1 c=32 (REFUSED) | keepalive | 21,513 | 68,406 | 3.180x [2.450, 4.585] | 0.94 | 0.93 | 0.27 | 16.8 → 8.4 |

Read beside the four earlier refused sets (close 1.067x, keepalive
1.637x at loads 4.2–9.8): the same shape, on a box that has not
been quiet for two sprints. The orchestrator's call at the bound
was no further window that night; the series' items 2–4 are measured on
the linux runner, and the macOS rows below are indicative by the
same rule.

### 2026-09-09 · linux x86-64 · the CI runner (ubuntu-latest, 4 cpus) · the series, one VALID set per step · **NOT MET on both shapes**

Each set a `parity=true` dispatch of `ci.yml` on the series' branch at
the named commit, 5 pairs × `ab -t 5`, c=32 over 4 generators,
nginx 1.30.4; the pin is named per row because it is what row two
changes:

| commit (change) | pin | run | load | N=4 close | N=4 keepalive | N=1 close | N=1 keepalive |
|---|---|---|---|---|---|---|---|
| `1318cfe` (trunk, the baseline) | wolf 0.2.6 (398e5f5) | 34307802770 | 1.97 | **1.981x** [1.962, 2.028] · 14,380 vs 28,783 | **3.178x** [2.954, 3.496] · 30,361 vs 97,902 | 2.917x · 6,545 vs 18,999 | 4.475x · 9,558 vs 42,625 |
| `8859ac9` (the pin: #257 syscall-first, #254 TCP_NODELAY default) | wolf 0.2.7+dev.bd7caff | 34311866103 | 1.99 | **1.300x** [1.290, 1.310] · 21,879 vs 28,454 | **1.862x** [1.852, 1.870] · 52,818 vs 98,529 | 1.464x · 13,150 vs 19,208 | 1.821x · 23,748 vs 43,052 |
| `a61faee` (one gathered write; `tcp_nodelay` served) | wolf 0.2.7+dev.bd7caff | 34316912557 | 1.91 | **1.413x** [1.396, 1.421] · 53,768 vs 75,387 | **1.929x** [1.892, 1.943] · 118,854 vs 229,209 | 1.510x · 31,097 vs 46,548 | 2.081x · 42,871 vs 89,191 |
| `a61faee` (the same, a second dispatch) | wolf 0.2.7+dev.bd7caff | 34317432651 | 1.79 | **1.439x** [1.436, 1.450] · 39,205 vs 56,515 | **2.086x** [2.056, 2.117] · 85,193 vs 178,211 | 1.649x (cell refused) | 2.318x (cell refused) |
| `8859ac9` (the pin again — a CONTROL dispatched after the gather's two, throwaway branch) | wolf 0.2.7+dev.bd7caff | 34318089358 | 1.92 | **1.296x** [1.283, 1.313] · 19,661 vs 25,612 | **1.928x** [1.860, 1.991] · 45,136 vs 87,368 | 1.317x · 11,480 vs 15,072 | 2.023x · 16,956 vs 35,176 |
| `56fa6b2` (the re-pin at the v0.2.8 TAG; the gather tree, lobo's source unchanged) | wolf 0.2.8 (5c729e8) | 34321060660 | 1.88 | **1.273x** [1.245, 1.303] · 35,472 vs 45,342 | **1.784x** [1.754, 1.860] · 90,675 vs 163,157 | 1.485x · 21,342 vs 31,676 | 1.870x · 35,358 vs 66,868 |

Six VALID sets on six runner VMs whose own nginx close rate ran
25.6k–75.4k req/s. Read in the order they were taken, the gather's
first two runs (1.41x, 1.44x on the two fastest VMs) sat ~10% above
the pin's two (1.300x, 1.296x), and the entry filed that as lobo#6;
the re-pin at the v0.2.8 tag — the same lobo source, nine wolf-lang
commits that touch nothing on the request path — then read 1.273x
on a 45k VM, the best close ratio of the series. So the honest
statement is the one made then: the ratio is a same-box statistic,
and across this runner's VMs it spreads 1.27x–1.44x on close and
1.78x–2.09x on keepalive with NO change to lobo, wider than any
delta the gather could carry (a 2 µs byte loop against one list and
one syscall). No linux delta for the gather is readable off this
runner, in either direction; lobo#6 stands as the instrument that
would read one (a profile leg on linux, which nobody has run),
downgraded from a regression to an unknown. The macOS N=1 cells
(+13–16% with the gather, indicative) are the only per-request
number this sprint has for it.

lobo's cores on the N=4 close cell went 2.39 → 2.01 at the pin
(the winner's path stopped parking) while its req/s rose 52%;
keepalive held at 3.0–3.2 cores and rose 74%. nginx's own numbers
held within 2% across the series. NOT MET on both shapes, and the
keepalive cell is now the larger gap on this host for the first
time since the stall: what remains there is the accept path's
share of nothing (this is the read/serve shape) — it is the
request itself, `open` + stat + the syscalls, side by side with
nginx's `open_file_cache`-less request at ~2x.

### 2026-09-09 · macOS arm64 · the M5 Pro laptop (18 cpus) · the series, one INDICATIVE set per step · **ALL REFUSED** (load 3.9–7.5 at the start, 14–20 during)

Not results (the first section of the ledger says why); recorded
so the two hosts' series read side by side. `tools/lobo-parity`
under the refusal scope, 5 pairs × `ab -t 5`, c=32 over 4
generators, nginx 1.30.4, the load beside every row:

| commit (change) | pin | load(1m) start → peak | N=18 close | N=18 keepalive | lobo / nginx cores (close · keepalive) | N=1 close | N=1 keepalive |
|---|---|---|---|---|---|---|---|
| `1318cfe` (trunk, the baseline) | 0.2.6 | 3.92 → 20.3 | 1.096x [0.937, 1.183] · 19,093 vs 20,919 | 1.623x [1.508, 1.971] · 60,950 vs 113,353 | 6.24/3.28 · 8.57/9.38 | 2.271x (cell refused) | 3.180x (cell refused) |
| `8859ac9` (the pin) | 0.2.7+dev.bd7caff | 7.53 → 14.7 | **1.010x** [0.998, 1.043] · 19,829 vs 20,210 | **1.355x** [1.322, 1.385] · 85,375 vs 117,096 | 5.35/3.40 · 10.23/11.12 | 1.039x (cell refused) | 1.775x (cell refused) |
| `a61faee` (one gathered write; `tcp_nodelay` served) | 0.2.7+dev.bd7caff | 7.43 → 16.0 | **1.014x** [0.982, 1.025] · 20,100 vs 20,497 | **1.369x** [1.352, 1.404] · 84,154 vs 115,005 | 5.37/3.51 · 10.67/11.18 | 0.987x (cell refused) · 31,321 vs 31,165 | 1.627x (cell refused) · 50,842 vs 80,576 |
| `56fa6b2` (the re-pin at the v0.2.8 TAG) | 0.2.8 (5c729e8) | 5.26 → 14.3 | **1.016x** [0.804, 1.035] · 20,781 vs 20,496 | **1.387x** [1.363, 1.458] · 85,373 vs 118,260 | 5.23/3.46 · 10.34/11.69 | 1.044x · 31,469 vs 32,394 | 1.664x · 52,104 vs 82,012 |

Read against the refused baseline: the pin took the N=18 keepalive
cell 1.62x → 1.36x and N=1 keepalive 3.18x → 1.78x; the gather
moved the N=1 cells (keepalive lobo +16%, close +13% — the copy's
share of a single hand's request) and the N=18 cells not at all
(1.355x → 1.369x, within the pair spread); the re-pin at the tag
moved nothing (1.387x / 1.016x, the same source): at eighteen hands on
this box lobo answers ~85k keepalive req/s at ~10.5 cores against
nginx's ~115k at ~11.2 either way, so what separates them there is
not the copy. Indicative, every row; a quiet set is owed.

### 2026-09-09 · macOS arm64 · the M5 Pro laptop (18 cpus) · four sets, one per change · **ALL REFUSED** (load 4.2–9.8; indicative, not a result)

Not results; recorded, as `94af3b4`'s refused sets were, so the two
hosts' series can be read side by side. The box carried other
lanes' work for the whole sprint (a four-core fuzzer, a VM, a
`rustc`, wolf-lang#262's own lobo bench, `mediaanalysisd`); the quiet-box
waiter never saw load(1m) under 2.8 in two hours, and the sets were
taken at the loads shown. The first set was also refused on nginx's
N=18 keepalive spread (1.526); in the other three the oracle held
on both gating cells (spreads under 1.15) and only the load rule
refused. `tools/lobo-parity` under the refusal scope; 5 pairs ×
`ab -t 5`, c=32 over 4 generators, lobo 0.1.0+dev at wolf 0.2.6 pin
398e5f5, nginx 1.30.4:

| commit (change) | load(1m) | N=18 close | N=18 keepalive | lobo / nginx cores (keepalive) | N=1 close | N=1 keepalive |
|---|---|---|---|---|---|---|
| `023ec64` (trunk, the baseline) | 7.24 | 1.105x [1.048, 1.229] · 17,232 vs 19,043 | 2.550x [2.370, 2.737] · 44,864 vs 110,366 | 9.98 / 8.91 | 2.875x (cell refused) | 3.083x (cell refused) |
| `092dbf8` (one buffer, one write) | 4.19 | 1.085x [1.029, 1.097] · 18,606 vs 20,179 | **1.990x** [1.986, 2.044] · 61,082 vs 121,715 | 12.09 / 11.82 | 2.018x (cell refused) | 3.240x (cell refused) |
| `2c393b3` (three stats, not four) | 9.84 | 1.079x [1.057, 1.113] · 18,417 vs 19,891 | 2.007x [1.917, 2.053] · 60,996 vs 123,422 | 11.09 / 11.00 | 1.890x (cell refused) | 3.369x (cell refused) |
| `0e36225` (the signal poll on a budget) | 8.25 | **1.067x** [1.064, 1.076] · 18,962 vs 20,200 | **1.637x** [1.602, 1.695] · 75,482 vs 123,477 | 11.66 / 11.53 | 1.934x | 3.259x |

Against `94af3b4`'s quiet set (close 1.151x, keepalive 2.761x): the
keepalive cell on this host reads 1.64x after the three changes,
the close cell 1.07x, on a loaded box. A quiet-box set is owed
before either number is a result.

### 2026-09-09 · linux x86-64 · the CI runner (ubuntu-latest, 4 cpus) · four VALID sets, one per change · **NOT MET on both shapes** (keepalive 110.7x → 3.26x)

The series, each set a `parity=true` dispatch of `ci.yml` on
its branch at the named commit, 5 pairs × `ab -t 5`, c=32 over 4
generators, lobo 0.1.0+dev at wolf 0.2.6 pin 398e5f5, nginx 1.30.4.
Every set VALID (load under 2.0 after the settle loop, generators
at 0.69–0.73 cores, oracle spreads under 1.15, nothing failed). The
runner is a shared VM and the fourth set landed on a faster host
(nginx's own close went 25.9k → 36.9k req/s between the third and
fourth), which is the reason the statistic is a same-box ratio:

| commit (change) | run | load | N=4 close | N=4 keepalive | N=1 close | N=1 keepalive |
|---|---|---|---|---|---|---|
| `023ec64` (trunk, the baseline) | 34294755111 | 1.91 | **2.267x** [2.203, 2.298] · 11,127 vs 25,221 | **110.7x** [110.1, 111.2] · **781** vs 86,329 | 3.410x | 44.1x |
| `092dbf8` (one buffer, one write) | 34296065145 | 1.90 | **1.971x** [1.941, 1.985] · 12,891 vs 25,281 | **3.315x** [3.215, 3.503] · 26,189 vs 86,903 | 2.695x | 4.525x |
| `2c393b3` (three stats, not four) | 34296624364 | 1.85 | **1.952x** [1.925, 1.983] · 13,253 vs 25,890 | **3.297x** [3.066, 3.522] · 27,102 vs 89,083 | 2.684x | 4.519x |
| `0e36225` (the signal poll on a budget) | 34297057715 | 1.71 | **2.038x** [1.939, 2.156] · 18,224 vs 36,935 | **3.258x** [3.183, 3.525] · 39,190 vs 127,701 | 2.968x | 4.419x |

lobo's cores on the N=4 keepalive cell went 0.18 (the stall: the
hands were idle) → 3.13–3.14; on close 2.52 → 2.35–2.45; nginx's
held at 1.56–1.59 and 2.45–2.46. The keepalive row is a throughput
number for the first time on linux; what remains there is the
runtime's reactor round-trip (wolf-lang#257) and, on the close
shape, the accept path.

### 2026-09-08 · macOS arm64 · the M5 Pro laptop (18 cpus) · QUIET BOX · **NOT MET on both shapes** (the set refused on the non-gating cell only)

Taken after the last sibling lane left the box: load(1m)
2.55 at the start, 5 pairs × `ab -t 5`, c=32 over 4 generators,
lobo 0.1.0+dev at wolf 0.2.6 pin 398e5f5, nginx 1.30.4
(a log kept outside the repository):

| cell | shape | lobo req/s | nginx req/s | nginx ÷ lobo median [min, max] | lobo cores | nginx cores | ab max |
|---|---|---|---|---|---|---|---|
| **N=18 c=32** | close | 18,126 | 20,869 | **1.151x** [1.128, 1.189] | 8.17 | 3.65 | 0.36 |
| **N=18 c=32** | keepalive | 44,622 | 121,942 | **2.761x** [2.652, 2.771] | 12.73 | 11.95 | 0.36 |
| N=1 c=32 | close | 13,102 | 31,788 | 2.419x [2.243, 2.645] | 0.95 | 0.64 | 0.30 |
| N=1 c=32 | keepalive | 17,704 | 69,902 | 3.991x [3.056, 4.018] | 0.99 | 0.94 | 0.30 |

The tool refused the set on one count: nginx's five N=1
keepalive numbers spread 1.298 max/min, on the non-gating cell, and
that is the single-process P-core/E-core swing this box has shown in
every set today. Both gating cells were stable (spreads under 1.15),
the generators were at 0.36 cores, nothing failed, the load was under
the rule. The verdict on the gating cells is therefore reported:
close 1.151x and keepalive 2.761x at N=18, NOT MET on macOS,
with the caveat that the tool's refusal scope (any cell vs the
gating cells) is a definition question the next series should settle BEFORE its
next set, in writing, and not by looking at this table. Read against
0.1.0's table: the close gap on this host narrowed from 1.50x to
1.15x with nothing changed in lobo (the old number was one
20,000-request run), and the keepalive gap is 2.76x, not 2.15x,
because the old nginx number was `ab`'s ceiling.

### 2026-09-08 · linux x86-64 · the CI runner (ubuntu-latest, 4 cpus) · **VALID** · **NOT MET on both shapes**

`ci.yml` run 34251691870 (workflow_dispatch, `parity=true`), load(1m)
1.89 after the settle loop, 5 pairs × `ab -t 5`, c=32 over 4
generators, lobo 0.1.0+dev at wolf 0.2.6 pin 398e5f5, nginx 1.30.4:

| cell | shape | lobo req/s | nginx req/s | nginx ÷ lobo median [min, max] | lobo cores | nginx cores |
|---|---|---|---|---|---|---|
| **N=4 c=32** | close | 11,067 | 25,031 | **2.269x** [2.198, 2.339] | 2.52 | 1.56 |
| **N=4 c=32** | keepalive | **781** | 86,528 | **110.9x** [110.0, 112.7] | 0.2 | — |
| N=1 c=32 | close | 4,461 | 15,006 | 3.394x [3.258, 3.584] | 0.99 | 0.99 |
| N=1 c=32 | keepalive | 781 | 34,445 | 44.1x [43.5, 44.8] | 0.17 | — |

The keepalive row measures a stall: 781
req/s over 32 connections is one request per 41 ms per connection,
which is linux's 40 ms delayed ACK meeting Nagle on lobo's two-write
response (lobo#3, wolf-lang#254). The cores column on this host is
the first-run `ps` whole-second reading; later sets read `/proc`. The
FIRST linux set (run 34250530750, one generator) was REFUSED on load
3.01 at start and `ab` at 1.00–1.04 cores, and its lobo keepalive
number was the same 780; its nginx close number (13,394) was the
single generator's ceiling, not nginx's: with four generators nginx
answers 25,031 on the same cell, and the close gap on linux is
2.27x, not the 1.26x the refused set had suggested. That is what the
generator rule is for.

### 2026-09-08 · macOS arm64 · the M5 Pro laptop (18 cpus) · **REFUSED** (one generator; the oracle unstable at N=1) · TAKEN UNDER SIBLING-LANE LOAD

Not a result; recorded because it is the first set ever taken against
the bar and the refusal is the bar working. load(1m) 2.52, 5 pairs ×
`ab -t 5 -c 32`, ONE generator:

| cell | shape | lobo | nginx | median [min, max] | lobo cores | nginx cores | ab max |
|---|---|---|---|---|---|---|---|
| N=18 c=32 | close | 19,426 | 20,993 | 1.167x [1.063, 1.270] | 7.40 | 3.26 | 0.93 |
| N=18 c=32 | keepalive | 43,927 | 112,100 | 2.533x [2.212, 3.480] | 12.48 | 8.46 | **0.93** |
| N=1 c=32 | close | 9,191 | 28,691 | 3.049x [2.250, 5.117] | 0.86 | 0.71 | 0.84 |
| N=1 c=32 | keepalive | 10,463 | 39,813 | 3.874x [2.422, 6.083] | 0.82 | 0.80 | 0.84 |

Refused on: `ab` at 0.93 cores on the N=18 keepalive runs (the
generator was the ceiling; nginx's 112k is `ab`'s number); nginx's
five N=18 close runs spread 1.215 max/min; nginx's N=1 runs spread
1.52 (close) and 2.05 (keepalive). Single-worker numbers on this box
swing 2x run to run (20.7k → 31.4k close; 28.6k → 58.7k keepalive),
which looks like the scheduler landing one process on an efficiency
core or a performance core, and is a host fact the N=1 cell will
have to live with here (the bar does not gate on N=1).

### 2026-09-08 · macOS arm64 · the M5 Pro laptop (18 cpus) · **REFUSED** (load 4.35; four generators) · TAKEN UNDER SIBLING-LANE LOAD

The k=4 set, armed behind a waiter for load < 2.9 that a sibling
lane's corpus loop never let clear; taken after a bounded wait at
load(1m) 4.35 so the sprint would at least have the shape of the
number, and refused by the tool on that load and on nginx's
spread (N=18 close 1.204, N=1 keepalive 1.819). Indicative, not a
result:

| cell | shape | lobo | nginx | median [min, max] | lobo cores | nginx cores | ab max |
|---|---|---|---|---|---|---|---|
| N=18 c=32 | close | 18,210 | 18,515 | **1.017x** [0.941, 1.099] | 7.59 | 3.21 | 0.33 |
| N=18 c=32 | keepalive | 43,205 | 117,023 | **2.593x** [2.587, 2.866] | 10.82 | 11.06 | 0.33 |
| N=1 c=32 | close | 11,628 | 27,925 | 2.373x [2.181, 2.502] | 0.91 | 0.65 | 0.30 |
| N=1 c=32 | keepalive | 16,123 | 58,744 | 3.734x [2.413, 3.927] | 0.95 | 0.90 | 0.30 |

Two things this refused set still says, to be confirmed on a quiet
box: with the generator out of the way nginx's keepalive at eighteen
workers is ~117k on this box (the 0.1.0 table's 83k was `ab`'s
ceiling), so the macOS keepalive gap is ~2.6x, not 2.15x; and on the
close shape at eighteen hands lobo and nginx are within noise of each
other here (1.02x, min 0.94) at 2.4x nginx's cpu, which the herd
(`docs/PROFILE.md`) accounts for. A valid macOS set needs a box
nobody else is using; the tool refuses until it gets one.

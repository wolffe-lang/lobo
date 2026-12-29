# Architecture — the module map, measured against the tree

lobo is a from-parts wolf program: zero dependencies, net/fs/process
via the language's builtin tiers. The pinned nginx under
`tests/differential/` is test infrastructure. One directory = one
module; every module's public surface is a checked-in `.wolfi`
snapshot beside it (the many-hands rule: internals are yours,
surfaces are contracts; see `tools/lobo-interface` and CONTRIBUTING.md).

Everything below is read off the tree, not intended for it: the
modules are `find src -name '*.lu'`, the arrows are the `use` lines,
and no arrow here is a plan. Re-read at **lobo#11** (lobo#4's second
item, whose first pass wrote this page at `94af3b4` against v0.1.0); the
sprint that moves a module or an arrow re-reads it again.

## The modules

Thirteen, plus `src/main.lu`. `src/root.wolfi` names the twelve `main`
imports; `budget` is the thirteenth and is reached through `serve`.

| module | what it owns | landed |
| --- | --- | --- |
| `config/` | nginx.conf: lexer, parser, include graph, directive tables, the load-time lints, and `-T`'s provenance | `874a1f6` |
| `http/` | request/response types and the RFC 9112 MUST-checklist HTTP/1.1 parser | `003f3cc` |
| `serve/` | listeners, connection lifecycle, static serving, the per-connection step the poll loop drives | `003f3cc` |
| `proxy/` | upstream pools, `proxy_pass`, hop-by-hop header discipline | `2d71d0e` |
| `shell/` | the CLI grammar, the text builders, the pid lifecycle, the control channel and the reload verbs | `327130e` |
| `tls/` | what travels on the fd: TLS records framed from buffers, ClientHello parse, the server flight as a state machine fed what arrives, a row's handshake or session as bytes (`std.x.tls` owns the schedule) | `fa4f42d`, lobo#142 |
| `conn/` | THE SEAM — a connection read/written/deadlined/closed without knowing whether bytes are in the clear or inside TLS 1.3 records; a TLS row's handshake step | `fa4f42d`, lobo#142 |
| `acme/` | the RFC 8555 client: DER writers, Ed25519 keys, PEM both ways, the atomic store, and the issuance flow | `8fa6be6` |
| `dryrun/` | what a config would DO with a request — matched server, matched location with a why-it-lost trace, effective directives with provenance. Offline, no sockets, no fs | `6ec1806` |
| `obs/` | logging: the format compiler, the variable table, the oracle-pinned escapers, the JSON doors, bounded sinks | `f283537` |
| `metrics/` | the counter registry, the cardinality fence, the Prometheus text exposition. PURE: no io, fs, net or clock | `e6c3920` |
| `resolver/` | async upstream DNS: a stub client over TCP the one poll loop multiplexes, plus the TTL cache `resolver … valid=` names | `121a93c` |
| `budget/` | the proc boundary the region cap needs — a budgeted request's regioned work runs inside `spawn proc` here, and the join maps the exit reason for `serve` | `ffd2288` |

`src/main.lu` is not thin. It is the largest single file in the tree
(~3,700 lines, against `serve/serve.lu`'s ~2,650 and
`proxy/proxy.lu`'s ~2,000) because it owns the things that cannot
live in a module: the ONE poll loop that multiplexes the http
listener, the control channel, the signal forwarder's pipe and every
open connection; the per-generation drain bookkeeping `cbf52e7` made
watchable; the prefork master and its per-worker control endpoints
(the many-hands work — D7 kept inside every process); and the two-phase
`/metrics` render. The CLI grammar it dispatches over is `shell/`'s.

D7 in one sentence, as lobo#11 (lobo#8) left it: the serving loop is
spawn-free, and the ONE proc beside it is `sig_forwarder`, parked in
`os_signal_wait` for the process's life so that a signal is
READINESS on a socket the loop already waits on rather than something
the loop has to go and ask about. It holds two ints and a socket and
touches no server state.

lobo#56 (lobo#46) adds the second sentence: a large plaintext body
(over 64 KiB) leaves in a STREAM beside the loop — `budget.stream_open`
spawns one proc that writes the chunks and then reports one line down a
second loopback self-pipe whose read end is in the same wait set. Until lobo#56 the body was written inside the
step, so a slow client held the whole loop while its download started
(3 to 8 s on a 64 KB/s client of a 1.3 MB file; until the write budget
on a client that stopped reading). wolf leaves no spawn-free way to
step a slow writer — readiness is READ readiness only, and a write
drains whole or fails with the bytes it sent unknown — so the proc is
the honest shape. The stream is ONE proc holding ints and two
sockets; the loop owns the row's bookkeeping and never touches the
socket while the stream does. A TLS row keeps the inline write: its
session seals the records, and a stream writes the descriptor in the
clear, so a TLS response larger than a write slice is still written on
the loop under the write deadline (lobo#142's named residue). A parked proc holds a thread of the runtime's pool (two,
measured at 0.2.29), so the loop counts its streams against
`stream_room` and past it writes a budgeted small body without its
capped proc rather than wait in that proc's join; a stream past it
still leaves the loop. The room was `cpus / 2 - 2` at the 0.2.22 pin
(wolf-lang#570); at 0.2.24, which fixed the pool's retire rule,
it became `3·max(cpus, 2) - 2` against a measured `4·max(cpus, 2) - 2`
(lobo#59, `tests/serve/stream_cap_e2e.lu`), and past `4·max(cpus, 2) - 1`
streams a new one's body waited for a worker. wolf 0.2.29 (wolf-lang#716,
wolf-lang#713) grows the pool a worker per parked task, so that last
limit is gone (lobo#83, `tests/serve/parked_downloads_e2e.lu`: red built
with 0.2.28, green with 0.2.29); the room stays as lobo's own margin,
for the host that refuses the runtime another thread. What bounds the
streams now is `worker_connections`, applied since lobo#86 (lobo#84),
and behind it the host: two descriptors and two threads each (README,
Limits).

lobo#98 (lobo#81) adds the third: a proxied EXCHANGE leaves the loop too.
Through 0.1.4 `proxy.run` ran inside the step, so an upstream that
accepted and never answered held the whole process for
`proxy_read_timeout` (lobo#77: 48 of 49 static GETs timed out beside it;
0 of 250, and the process still running 15 s after `-s stop`).
The exchange is connect, write, read and relay under deadlines, with
peer failover and an https leg whose handshake is several blocking
reads, so the loop does not multiplex it (the resolver's shape, which
re-serves its request from the top, would need a state machine per leg
and would still write the relay inside the loop): the step PREPARES it
(`proxy.prepare`: the plan's refusals, the trust anchors, the peers
through the resolver, the upstream request per peer) and hands its job
back as text, and the loop gives it to a proc of its EXCHANGE POOL
(lobo#107, lobo#100: `proxy.job_loop`, an idle proc, else a new one; lobo#98
started one proc per exchange, and the socket, the spawn and the task's
end were half the proxied throughput with one client in turn). Nothing
a loop region owns may cross into a proc that outlives its spawner
(`[conc.proc.arg]`), so the job crosses as BYTES, down the proc's JOB
SOCKET — a loopback connection the loop made to its own job listener
(made once at start, beside the stream pipe, never in the wait set)
when it made the proc, kept across its exchanges; the proc answers the
client, writes its account back on the same socket — with the access
record the loop sent as its tail, so the loop keeps only ints for the
row — reports the stream line, and waits for its next job. A proc idle
five seconds leaves (`q`), and so do the idle ones when an accept is
refused for want of a descriptor. The request is logged and counted
when the line arrives, at its end, as nginx logs it. Where no job
socket can be made (the host refuses either half of the pair, out of
descriptors), the exchange is REFUSED, not run in the step: the client
gets nginx's `500 Internal Server Error` (what nginx answers when it
cannot make the upstream socket), the connection is closed, an owed
body is never read, and an `[alert]` line names the job socket pair
`while connecting to upstream` (lobo#148). A host that refuses the job
listener at start leaves no proc to make, so every proxied request is
refused that way until a restart, said at start.
`tests/serve/proxy_pair_refused_e2e.lu` reads the pinned nginx at its
limit first and holds lobo to it. A proxied
request counts two connections against `worker_connections` while its
exchange is out (nginx's count). `spawn proc proxy.job_loop(…)` does
not compile at this pin (wolf-lang#655), so main spawns a one-line
trampoline. lobo#103 (lobo#99): while an exchange waits on its upstream —
the head, a length- or close-delimited body, and since lobo#107 (lobo#104)
the https leg's first flight and each record — it waits with
`net_wait` over the upstream AND its client (the loop has the client's
row out of its wait set, so the proc is its only reader), and a client
that closes or half-closes ends the exchange at once (499, the upstream
closed), as nginx's `proxy_ignore_client_abort off`; bytes from the
client meanwhile, a pipelined request, stop the watch and go back with
the account, and the loop answers them next. A std.x.tls.client
read that meets a post-handshake message waits for the next record
inside std, unwatched. Every such wait has the proc's job socket in its
set too: `net_wait` is a poll, which a kill cannot reach, so a
drain past `worker_shutdown_timeout` stops an exchange with one byte
there (the upstream closed, nothing written, the client closed by the
loop), and kills the proc as it kills a stream only when the byte has
not landed in 100 ms (a write parked on a client that does not read),
then closes the upstream descriptor the proc noted open.

A request BODY that its route does not use stays out of the loop as
well. Every route but `proxy_pass` answers without the body: a file, a
redirect, a 405, an error. Such a request is answered as soon as its
head is in, before its body arrives, as nginx answers it, and the row
then discards the body as it comes. A fixed length is a count; a
chunked body is the few ints of its frame (`serve.discard_scan`, the
grammar `http.decode_chunked` reads). The bytes are read as bytes and
dropped, so no byte of the body is kept anywhere. A row discarding a
body is stepped only when its socket has bytes, waits `read_timeout`
(60 s) between them, and is never closed to make room. The discard is
bounded by `client_max_body_size` (for a chunked body: its data,
extensions and trailers). A malformed chunk frame ends the connection,
as nginx ends it. An answer that closes the connection waits for the
body's end before it closes, so the close does not reset the connection
under the answer. Once the body is over, the bytes after it are the
next request. The access line is written when the request is answered.
A body that its request is refused for, a 413 over
`client_max_body_size` or a 503 over `memory_budget`, may still be on its
way when the answer is written. The row then lingers
(`serve.linger_state`): what comes is read and dropped beside the loop, and
the connection closes after 200 ms without a byte, 800 ms in all or 16 KiB,
whichever is first. At most half of a worker's connections linger at once;
past that a refused one closes at once. `tests/serve/refusal_wait_e2e.lu`
times other clients while such connections are open.
`tests/serve/body_discard_e2e.lu` runs these flows against the pinned
nginx and lobo, and `tools/lobo-membudget`'s `flat, discarded bodies`
row holds the memory flat across 64 bodies arriving at once.

A body that a `proxy_pass` route does use is not waited for on the
loop either (lobo#142). When it has not all come with its head, the
step makes the exchange's job as for any proxied request, with the
body OWED: the bytes that came with the head, how the body is framed,
the limits the loop's own read applies, and the loop's 400, 413 and
503 pages (`proxy.owe`). Each peer's upstream request is then a head
left open, without the client's `Content-Length`. The exchange reads
the body first, before it connects, as nginx does with
`proxy_request_buffering on`, in the loop's order and under its
limits: `client_max_body_size` (413), the memory budget (503 at site
`body-chunked`, its event written by the loop from the account), a
malformed chunk frame (400), and `read_timeout` between two reads
(408, nothing sent; a client that closes is logged 400, as nginx logs
it). It reads bytes, so a read that ends inside a code point is no
failure; the body must be UTF-8 once whole. A length body is held
once, as the pieces its reads returned, and never joined: each read
asks for no more than the body still owes and no more than 4 KiB (so
the pieces are of one size, and do not spread the allocator's free
space as pieces of every size did), the pieces are checked as
UTF-8 across their joins (`http.utf8_parts`), and the exchange sends
the head, with the one `Content-Length` `proxy.build_upstream` would
write, and the pieces behind it in one gathered write
(`net_writev_head`). A chunked body is gathered in one buffer and
decoded, as the loop's read decodes it. Then the exchange goes on as
before. What followed the body in its reads goes
back with the account as the next request's start, in front of
anything the client sent while the exchange waited. The account adds
the body's bytes as framed (the generation's `mem-hw`), and a refusal,
which is logged with no upstream. The job's text is unchanged for a
request whose body came whole. Where no job socket can be made the
exchange is refused before the body is read (lobo#148, above).
`tests/serve/proxy_body_wait_e2e.lu` and
`tests/serve/proxy_body_idle_e2e.lu` run these flows against the
pinned nginx and lobo, `tests/serve/proxy_body_refusal_e2e.lu` holds
the refusals to the loop's own, and `tools/lobo-membudget`'s `cost,
proxied uploads` row holds what one upload holds at its peak under
three times its body, and `late, proxied uploads` the high water's rise
under 4 MB over a hundred drives of 64 proxied bodies arriving at once,
after a hundred that warm it: nothing kept past the warm-up (a correct
read's high water still steps now and then, and no single run gates
that). `tests/proxy/owed_read_size.lu` holds the 4 KiB read itself,
through `proxy.owed_pieces`, the size of each piece a read kept.

The readiness set is made before `main`. Through wolf 0.2.30 the
runtime made it at the first call that parked, and asserted on the
descriptors it asked for. The loop itself never parks (`net_wait` is a
poll), so lobo's first park was the first stream's first write to a
slow client, whenever that came; one that came with the process at its
descriptor limit ended the process (lobo#90). lobo#86 parked once, for a
millisecond, on its own pipe before serving. From wolf 0.2.31 (wolf-lang#760,
`[os.net.reactor]`) the runtime makes the set, and the signal hub,
before `main` in a program that reaches a park; a host that refuses
either ends the program before any line of lobo runs, with one line on
stderr and exit 71. lobo#93 retired the park (lobo#92;
`tests/serve/park_at_limit_e2e.lu`, `tests/shell/start_at_limit_e2e.lu`).

lobo#70 adds two more. The LOOP starts each stream and keeps its proc
and its file in a slot (lobo#62): a stream parked in a write to a slow
client can be ended only by a kill — a write budget armed afterwards
rules the next write, not the parked one — and a killed proc runs no
further code, so the file is the loop's to close; each stream's line
carries an id the loop minted, so a late line is never read as
another stream's. And the ACME renewal daemon is a proc beside the
loop too (lobo#65, `acme.daemon_start`): every CA transaction blocks
its caller up to its deadline (5 s plain, 15 s TLS), and until lobo#70
the loop was that caller. The daemon owns the issuance flow and
reports `acme issued` / `acme failed <why>` down the stream pipe; it
exists only under `cert auto` and takes one place in `stream_room`.

lobo#71 (lobo#66) gives the loop its memory discipline. Through lobo#70
everything the loop built landed in a region that lives as long as
the process and was never freed. Now there are four lifetimes, all in
`serve_main`: `life`, a region made once, where a call that must grow
one of the loop's tables is aimed (`in life { … }`) and where only
bounded things land; `memo`, around a run of passes, which holds the
head-and-date memo and is let go once it passes 1 MiB (the memo
starts empty again; a miss builds what it would have answered);
`pass`, one pass of the loop; and `step`, one connection step, whose
result is copied out (`copy region step { … }`, packed first by
`serve.step_pack`, because the copy costs a call per string). What
the loop keeps from pass to pass is stored IN PLACE: the connection
table is compacted by index every pass, a generation's counts are
index stores, a connection's unserved bytes are bytes in a buffer
from a pool. A step READS the memo table and the resolver and hands
back what it would have stored (`serve.MemoUpd`; a resolver's cursor
step by index, any other change as the whole table), because a store
from inside a region into a table that outlives it is E1010.
`docs/BUDGET.md` lists what may still grow and what bounds each;
`tools/lobo-membudget` holds the result as three hard rows.

lobo#73 (lobo#67) puts a second table in `memo`: the FILE MEMO. A static
file cost four file calls a request (open, fstat, read, close); a
small file's bytes are now kept beside the identity `fs_stat` answered
for its path, and a request for a kept file makes one call, a stat by
path, and answers from the table when every identity word matches
(device, inode, size, modification time and status-change time to the
nanosecond) and takes the old path otherwise. A file is admitted only
when it has been unchanged for three seconds, because one stat record
can stand for two contents written inside one timestamp tick; the
fill reads through a descriptor between two stats that must agree.
The table is direct-mapped, 256 slots of at most 32 KiB a file,
inside the memo region's 1 MiB; a path is admitted on its second miss
in a row and displaces another at most once a second; the whole table
goes when the region does and at every reload that takes. Only the
plain shape is served from it: GET or HEAD, no Range, plaintext, no
memory budget. The rules, and the three limits they lean on (one
clock for the file's timestamps and the process; a filesystem that
keeps a status-change time; a file rewritten through a shared `mmap`,
whose times the kernel moves late), are the block comment over
`file_memo_max` in
`src/serve/serve.lu`; `tests/serve/file_memo.lu` holds the table's
states and `tests/serve/file_memo_e2e.lu` seven ways a file changes
between two requests, on both tiers, beside the oracle.

lobo#71 (lobo#69) also gives the renewal daemon ONE owner: the single
process, or hand 1 under `worker_processes N`. The other hands serve
the http-01 challenge as before and take a new certificate up from
the store, whose chain they look at once a second.

## Who calls whom

Read from the `use` lines, both directions:

```
main    → acme config dryrun http metrics obs proxy resolver serve
          shell tls                (everything but budget and conn)
serve   → budget config conn http metrics obs proxy resolver
proxy   → config http resolver
dryrun  → config http proxy
conn    → config tls
http    → config
shell   → config
tls     → config
acme budget config metrics obs resolver → nobody in lobo
```

Six modules call no other lobo module: `acme`, `budget`, `config`,
`metrics`, `obs` and `resolver`. `config` is the one of those every
layer above reads.

Two arrows the `830eb55` map predicted and the tree does not have. `proxy`
does not call `obs`: it is not "called by everyone", it is called by
`main` and `serve`. And `serve` does not call `tls`; it calls `conn`,
which is the seam holding. `serve → {http, proxy, obs, resolver}` from
the old page is right as far as it goes and short by `budget`, `config`,
`conn` and `metrics`.

`metrics` stays two-phase for the reason the `830eb55` page gave, and that
reason survives the re-read: `serve` calls `metrics` only for the two
endpoint PATH constants, never for a number — the exposition cannot
reach into a serving module and a serving module cannot render one.
`src/metrics/metrics.lu`'s header and the seam in `serve` both say so.

A dependency arrow not in this list is a contract change: record it in
the sprint file as well as in the code, and re-read this page when you
do.

## Where the detail lives

| page | for |
| --- | --- |
| [CONTROL.md](CONTROL.md) | the control channel: transports, verbs, auth |
| [DRAIN.md](DRAIN.md) | reload, drain and the signal/verb split |
| [WORKERS.md](WORKERS.md) | prefork, the master, accept distribution |
| [RESOLVER.md](RESOLVER.md) | the DNS stub client and its cache |
| [BUDGET.md](BUDGET.md) | the region cap and its proc boundary |
| [LOGGING.md](LOGGING.md) · [log-variables.md](log-variables.md) | `obs` |
| [metrics.md](metrics.md) | the registry, generated |
| [directives.md](directives.md) | the config surface, generated |
| [DRYRUN.md](DRYRUN.md) · [DIFFERENTIAL.md](DIFFERENTIAL.md) | what lobo promises against nginx |
| [PARITY.md](PARITY.md) · [PROFILE.md](PROFILE.md) | the performance pair: PARITY sets the bar, PROFILE says what stands in the way |
| [REPLAY.md](REPLAY.md) | a concurrency schedule replayed from an artifact |
| [GETTING-STARTED.md](GETTING-STARTED.md) | the learner path against an unpacked release archive |

Three of those pages are GENERATED and are never hand-edited —
`directives.md` from `src/config/table.lu` (`tools/lobo-directives`),
`metrics.md` from `metrics.registry` (`tools/lobo-metricsdoc`), and
`log-variables.md` from `obs.var_table` (`tools/lobo-logvars`).

## Test infrastructure (not part of the server)

`tests/` mirrors `src/` — one directory per module (`acme config
dryrun http metrics obs proxy replay resolver serve shell tls`) — plus
four that belong to nobody's module:

```
tests/rig/           the harness, in wolf, all of it loopback:
  httpc/             client module (exchange, exchange_once,
                     split_reply, has_header)
  echosrv/           rig-private one-exchange server (NOT serve/'s
                     territory)
  acmeca/            a test CA the ACME flow issues against
  dnssrv/            a stub DNS server the resolver resolves against
  rigback/           a backend the proxy proxies to
  *.lu               drivers: freeport, diffsend, holdconn, memdrive,
                     nowms, reloadhold, resolvedrive, …
tests/differential/  the pinned-nginx differential (docs/DIFFERENTIAL.md)
tests/config-corpus/ forty nginx.confs, 32 of them real (INDEX.md: the
                     source, licence and verdict of each, and the
                     blocked-directive table)
tests/cve-corpus/    the historical-CVE corpus
tools/               the gauntlet and thirty-odd single-purpose tools
                     beside it (sh + jq; the tests themselves are wolf)
```

Every test is loopback-only, port 0 (or OS-chosen), deadline on every
read, and writes its scratch under `target/` — the repo root is not a
scratch directory, and since lobo#11 (lobo#2) the gauntlet's census step
fails RED, by name, on a run that leaves a file in the tree.
The gauntlet (`tools/lobo-gauntlet`) is green before any commit.

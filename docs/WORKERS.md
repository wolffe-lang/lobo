# Many hands

nginx's `worker_processes N` is the directive that makes one server
use N cores: a master binds the listening sockets, forks N workers,
and the kernel hands each new connection to whichever worker accepts
it first. This page is the CONTRACT for lobo's version of that
directive under the many-hands plan, prefork through `os.process`. Each hand keeps its
poll-based serving loop. Large-body streams and proxied exchanges now run
beside that loop in wolf procs; the task layer is involved there, not in
the master's process-spawn protocol.

`3a9462d` built the machinery and MEASURED that the cores stayed idle:
wolf had no `SO_REUSEPORT` and no descriptor inheritance, so N hands
were one server and N-1 standbys, and the loop time-sliced with
deadlines instead of waiting on readiness. Three issues came out of
that page (wolf-lang#233, #234, #235) and one of them was #127's
customer report.

At `c893226` all three landed and lobo consumed them. The
master binds the listeners and hands them down; every hand accepts on
the same socket; `auto` asks the host how many cores it has; and the
serving loop blocks on one `net_wait` instead of a deadline per
socket. What follows states what carries, what each host does
(MEASURED, with the probes), what the master does, the one upstream
thing that is still in the way, and the numbers.

## The directive

```nginx
worker_processes 4;      # four hands
worker_processes auto;   # one per cpu — where the host will say how many
worker_processes 1;      # the default: one process, the single-process lobo, untouched
```

Main context, one argument, nginx's grammar and nginx's `-t`
diagnostic (`"worker_processes" directive invalid value` for a word
that is neither a number nor `auto`, probed against nginx/1.30.4).
One named delta in the reader: `0` serves as 1 (nginx accepts a master
with no hands, which serves nothing).

`auto` reads `os_cpus()` (`[os.cpus]`, wolf-lang#233, landed at the
`c893226` pin), and the number it answers is schedulable cores, not
installed ones: it honours a cgroup cpu quota and a cpu affinity
mask. A container given two cpus of quota on a sixty-four-core host
answers 2, where `3a9462d`'s reader counted `processor` rows in
`/proc/cpuinfo` and answered 64, starting sixty-two hands that would
never get a core between them. So the retirement of that reader is a
bug fix, not a shortening. `3a9462d`'s macOS notice retires: the call
answers there (`hw.ncpu`), on linux, and on windows
(`GetSystemInfo`). A host that cannot answer at all is the `io` row,
and lobo says so and runs one worker, which is a different sentence
from "this host has one core"; the issue was filed to keep the two
apart.

With `worker_processes 1` (or none) NOTHING on this page happens:
the process that ran `lobo serve` is the server, as it was,
byte for byte in every log line and status fact.

## The processes

With N >= 2, the process that ran `lobo serve` is the master:

- it loads and validates the config, refuses a second master (the
  stale-pid check), writes the pid file, binds the config's `control`
  endpoint, and arms signal reception;
- it binds the http and TLS listeners (`c893226`; since lobo#80 every
  distinct `listen` address of every server, not the first of each kind), nginx's shape, and
  reachable at this pin for the first time. It never ACCEPTS on them:
  they are not in its wait set. It holds them for its whole life,
  because a REPLACEMENT hand has to inherit the same socket;
- it starts N hands through `os_spawn_with` (`[os.proc.inherit]`):
  this same executable, `serve -p <prefix> -c <conf> --worker i
  --worker-control 127.0.0.1:<port> --inherit K`, with the
  listeners in the inherit set. The child receives them as descriptors
  3, 4, … in the order given (plaintext first, then TLS), and
  that numbering is the contract, so the master never learns a
  descriptor number and a hand is told only how many rode down. Three
  internal flags, none of them on the usage page: an operator never
  types any of them. (`c893226` passed a fourth, `--hands N`, so a hand
  could compute its accept TURN; the turn retired at `04e0840` and the flag
  with it, since a free-for-all hand has no reason to know how many
  siblings it has). lobo#80 adds three more, for the same reasons:
  `--generation G --generation-id H`, the master's generation and its
  config id, so a REPLACEMENT starts at the generation its siblings are
  at (found running lobo on PAX: through 0.1.3 it came back at 1), and says
  so in a `warn` line when the file on disk is no longer generation
  G's — nginx's master hands a new worker its own copy of the config,
  lobo's hands read the file (a named delta; `reload` makes them one
  again); and `--listeners P1,P2|T1,T2`, every listener of every
  server in descriptor order (plaintext, then TLS), so a hand adopts
  each as what it is whatever the file says by now (found running lobo
  on PAX: through 0.1.3 the set was one plaintext and one TLS listener);
- it supervises them (below) and fans every verb out.

A hand is `serve_main`, today's one poll loop, with four
differences: it never touches the pid file, its control endpoint is
the one the master chose, every line it logs ends in `worker=N`, and
its listeners are adopted (`net_adopt_listener(3)`), never bound.

No secret crosses the argv: a hand reads the config's `token <file>`
itself, so its endpoint is authorized as the master's is.

Ownership at close is `[os.proc.inherit]`'s: both processes hold
their own descriptor for the same socket, so the master closing its
copy does not disturb a hand, and a hand's `net_close` closes only its
own. What an adopted `AF_UNIX` listener does NOT do is unlink its
path: the process that BOUND a path owns it, which for an inherited
listener is the master.
## The listener, per host — measured, not assumed

The language offers two shapes for making N processes accept on one
port, and lobo measured both on this box rather than reading the
manual.

`net_listen_with(addr, reuse_port, backlog)` (`[os.net.listen.
opts]`, wolf-lang#234) is a `SO_REUSEPORT` group: N separate sockets
on one address. What the kernel does with the group is the host's, and
`tests/serve/reuse_port_posture.lu` asks it directly: three members,
thirty dials, `net_wait` over the set to see which member the kernel
woke:

```
reuse_port: 0/0/30 of 30 — ONE SOCKET TOOK ALL — the newest bound
member (macOS): a prefork built on reuse_port is one server and N-1
idle sockets
```

On windows the option is `unsupported`, refused by name rather than
aliased to `SO_REUSEADDR`, whose delivery promises nothing. On linux
the file RUNS on the CI runner and asserts the same guarantee, but
what it prints there is not visible: the corpus runner does not echo
a test's stdout, only its verdict, so linux's delivery policy in this
page is upstream's own measurement (`[os.net.listen.opts]`: a 4-tuple
hash, every hand accepts), not lobo's. lobo does not take this shape
BY DEFAULT. On macOS it would be `3a9462d`'s posture with a different
cause; on linux it would work, and a server that picks its
architecture per host is a server with two architectures.

**lobo#15 (lobo#5): the shape is the operator's to ask for, in nginx's
own words — `listen ADDR reuseport;`** (nginx's flag, nginx's default:
off). With it the master binds NOTHING for that listener (a group
member that never accepts would swallow its hash share of the
connections) and spawns the hands with an empty inherit set; every
hand binds its OWN member with `net_listen_with(addr, true, 0)`
(`bind_listener` in `src/main.lu`), arms the same 5 ms accept budget
(never spent: a member's queue is never raced) and serves; a
replacement hand binds a fresh member. The kernel then wakes ONE hand
per connection instead of all N, which is the herd's whole cost
(`docs/PROFILE.md`, the lobo#15 addendum: the candidate measured alone
against the inherited socket on one VM). What the flag buys per host
is what it buys nginx: linux distributes by 4-tuple hash; macOS hands
every SYN to the newest bound member (so N hands are one server and
N-1 idle members, exactly as this page measured — the flag is honored
there as nginx honors it, documented, never detected); a host whose
runtime refuses the option BY NAME (windows, `[os.net.listen.opts]`
`unsupported` — `docs/platforms.md` says why the alias to
`SO_REUSEADDR` is refused) gets the bind WITHOUT it, one notice per
hand, and the hands fall to `3a9462d`'s bind-and-stand-by posture behind
one holder. The trade is nginx's too: a hand that dies takes the
connections queued on its own member with it (the shared queue loses
none), so the kill-9 window in this shape is the queue's depth, not a
request. `tests/shell/reuseport_e2e.lu` is the witness: two hands,
two members, every connection of a run reaches SOME member (the split
is printed, never asserted — it is the host's), a stopped hand is
replaced by one that binds for itself. Measured on the CI runner
(lobo#15, one VM, the flagged tree ÷ the inherited socket): N=4 close
**1.044x** the req/s, `accept4` 1.09 → 1.00, the reactor's rows to
zero, 10.29 → 9.76 syscalls a connection; keepalive 1.016x; the
parity ledger carries both numbers.

`os_spawn_with` + `net_adopt_listener` (`[os.proc.inherit]`,
wolf-lang#235) is the shape lobo ships: ONE socket, N processes
accepting on it, which is nginx's own arrangement and the one that
distributes on both serving hosts. The witness is the whole
server: `tools/lobo-prefork` fires 90 connection-per-request GETs at a
master with three hands and reads each hand's own accept counter off
`lobo status`:

```
lobo-prefork: ok — 90 connections reached ALL THREE hands
              (rows with accepted>0: 3; counts: 36/29/26)
```

That is the `04e0840` head: free-for-all, with the accept turn deleted.
`c893226` read 28/32/31 through the turn on the same rig; the split
survives the deletion, which is the thing that had to be re-checked,
because the turn assigned slices by ordinal and the kernel does not.

It is a gauntlet step, so CI asserts it on linux too, in the
same run, on the runner's own kernel, at the `04e0840` head:

```
corpus: 253/253 lane-runs green
lobo-prefork: ok — 90 connections reached ALL THREE hands
              (rows with accepted>0: 3; counts: 26/34/31)
lobo-prefork: ok — the quiet server: one GET, served (body: HANDS-GEN-A)
lobo-prefork: ok — …and after 2 s of silence every hand still answers
              its OWN control endpoint (3/3 — a #242 park leaves the
              losers mute)
lobo-prefork: ok — the service did not blink across the crash
              (gap: 1 ms, MEASURED …)
lobo-prefork: GREEN — 38/38
```

Two hosts, two kernels: 36/29/26 on macOS and 26/34/31 on linux,
free-for-all, and the quiet server holds on both. The runner's split is
not a fixed shape and is not asserted as one (a second CI run over the
same three hands read 34/25/32): the kernel picks, and what the step
asserts is that every hand is picked.

Since lobo#123 (lobo#119) the step no longer asserts that every hand is
picked. With one socket and three accepters, which process takes a
connection is the kernel's choice. `accept` promises no waiter a share,
and the old row read as a regression when one hand got none: twice in
six full prefork steps on a shared Linux host, at trunk and at a branch
alike, each time with that hand answering its own control endpoint. The
step now asserts what lobo does control, two ways:

- **`[distribution-sum]`:** the 90 connections are each accepted once.
  The three counters move by exactly 90, and the split is printed, not
  asserted.
- **`[distribution-directed]`:** each hand accepts from the shared
  socket when it is the only accepter awake. Its two siblings are
  stopped (SIGSTOP), so the kernel can only wake this one. One GET goes
  out. This hand must serve it, and its own `accepted=` must move by
  one. Then the siblings continue (SIGCONT).

That is a directed connection per hand, which no split can give. The
counts behind the change, and the run that went red for another reason,
are in lobo#123. The DISTRIBUTION and
the #242 observable are measured on both; the `req/s` table below is
macOS only, because the bench is not a gauntlet step (a
number depends on the box) and no CI job runs it. The linux numbers
are unmeasured and are not extrapolated anywhere on this page.


Windows: `os_spawn_with` with an EMPTY inherit set serves there,
and `net_adopt_listener` is `unsupported`, refused under that name,
because a `SOCKET` is not a small stable number a parent can hand over
by position. lobo's fallback is automatic and says so: a spawn that
answers `unsupported` drops to `os_spawn` with no descriptors and the
hand binds and stands by, which is `3a9462d`'s posture kept alive for
this reason. Still CLAIMED rather than measured; lobo has no windows
lane.

## The accept, free-for-all — and the turn that used to be here

Readiness is not exclusivity, and one connection wakes every hand.
`net_wait` says a socket CAN be accepted without blocking; with N
hands on ONE inherited listener, one SYN wakes all N and exactly one
wins the take. That is the thundering herd, and `net_wait` is behaving
as specified: `[os.net.wait]` is level-triggered and reports what
it saw. It is the thing a program that shares a listener owes the
kernel.

What lobo does about it, since `04e0840`, is nothing, and that is the
design. Every hand keeps both listeners in its wait set on every
pass. A hand that loses the race calls `net_accept` on a queue a
sibling has already emptied, and from its side that is
indistinguishable from the connection never having arrived, so the
call waits again against the budget the listener already carries
and answers `timeout` when it runs out (`[os.net.accept]`). The budget
is `arm_accept`'s 5 ms, armed once at acquisition. A lost race costs
5 ms and nothing else.

It was not always nothing. At the `c893226` pin `net_accept` awaited
readiness with the socket's deadline and then ran a *blocking*
`accept(2)`: the deadline governed only the wait, so a losing hand
parked in the syscall until the next connection arrived: alive at
0.0% CPU, answering no control verb, running no timer, and reaped by
its own master as unreachable. On a busy server the next connection is
microseconds away and nothing is visible; on a quiet one the hand is
stuck. That is an upstream defect, and this repo filed it with its
measurement (wolf-lang#242), found the way this repo finds things:
`worker_processes 2`, one GET, and one hand never spoke again.
Isolated three ways: the non-blocking ask (`net_wait(fds, 0)`) does
not park, the blocking one does, and removing the connection handles
from the wait set does not help, so it is the listener.

`c893226` shipped nginx's own answer meanwhile: hands took 10 ms TURNS off
the wall clock (`shell.accept_turn`, `accept_wait_ms`,
`accept_slice_ms`, and a `--hands N` flag on the hand's argv), so
exactly one hand held the listener at any instant and there was no
race to lose. wolf-lang#244 closed #242 and `04e0840` deleted all of it: 84
lines of pure surface (`src/shell/shell.lu` net −106 with the
plumbing), four guard sites in the loop, one flag, one test section.
What the deletion bought is in the measurement below, and it
is bigger than the accept path alone, because the turn also capped
every hand's `net_wait` budget at the turn boundary: a hand serving
keepalive connections was woken by the ROUND, not by its sockets.

A turn drains, and so does a free-for-all. Up to 64 accepts a
pass, each after the first guarded by a zero-deadline `net_wait` on
the listener alone, the ask that cannot block. That shape is older
than the turn and outlives it: it keeps the common case one
syscall wide. The difference is that a sibling can now empty the queue
between the ask and the take, which is the race `[os.net.accept]`
bounds.

The check that replaced the turn is `tools/lobo-prefork`'s quiet
server (a gauntlet step, so CI runs it on linux too): three hands,
one GET, then two seconds of silence, and every hand must still
answer its own control endpoint with no replacement. That is the
observable #242 broke, asserted at the level lobo cares about.

## Supervision

The master learns of a hand's end from the hand (lobo#155). Each pass
first calls `os_wait_poll`, a wait that never blocks, on the master's
own children only (one `waitpid` with `WNOHANG|WUNTRACED` per child it
started, never "any child"), and reaps every hand it reports ended. A
stop is no end, a child that is not a hand is ignored, and a host that
refuses the wait leaves the probe below to decide, as it did alone
before. The probe could not tell this case: a connect to a port is
answered by whatever listens there, and two probes made back to back
could give two hands one port, so a hand that lost the bind and exited
was answered for by its sibling and never replaced. The master also no
longer makes that case: a probe whose port its table holds (a living
hand's, one just given, a slot's dead predecessor's) is held open
while the next is made, at most 8, all released before the answer.

It still probes each hand's control endpoint, for a hand that is alive
but cannot be reached, with a CONNECT and no round trip: a live-but-busy
hand still completes the handshake from its backlog, so the probe
never parks on a hand serving a long connection. **Every dial the
master makes to a hand is bounded** (lobo#158): the probe, the fan-out
of a verb and the status gather each give the connect D = 250 ms. The
rule that set D, fixed before it was measured: the larger of 250 ms and
ten times the largest connect measured to a hand under load, rounded up
to 50 ms; the largest measured was 0.24 ms, so the floor decides. Before
the bound, a connect to a hand whose queue was full waited for the
kernel's own limit, about 133 s on Linux, and the master's loop with it.
The unix arm is not bounded yet: the toolchain has no bounded unix dial
at this pin, and Linux puts no limit of its own on one. Until it has, a
running hand that hangs behind a full unix queue still holds the master
on Linux; a stopped one does not, because it is never dialed (below).

**A stopped hand is left alone** (lobo#158), as nginx leaves one. A
hand stopped by a signal (SIGSTOP and its kin) is reported by the wait,
once, and marked at once. A hand stopped under a debugger is not
reported by the wait (a tracing stop goes to the tracer), so on Linux a
probe that fails reads the hand's state from `/proc/<pid>/stat`: `T`
or `t` marks it. A marked hand is not probed, not sent a verb and not
gathered for status, so its queue never fills from the master, and it
is never replaced. On Linux each pass reads its state, and once it is
no longer `T` or `t` the hand has continued; elsewhere a `ping` every
2 s, bounded at both ends by D, says so. The log has both moments:
`worker-stopped worker=N by=signal|trace` and `worker-continued
worker=N` (docs/DRAIN.md's table). **A difference between hosts:**
where the master cannot read a hand's state (macOS, and any host whose
`/proc` it cannot read), a probe that fails cannot tell a debugger's
stop from a hang, so it is reported (`status` shows the hand
`unreachable`) and never replaces the hand; only the wait's report of
its end does, which is nginx's behaviour everywhere. On Linux a hand
that is running and does not accept is still replaced as below. The
decision is one function, `shell.hand_verdict`. The rule for the rest:

- a hand is probed at most every 200 ms. The probe is a
  fresh TCP connection every time (there is no channel between a
  master and its hands; nginx has a socketpair, and #235's inherited
  descriptor is what would give lobo one), so probing every pass is
  N connections per pass, each leaving the master's side in
  TIME_WAIT. That is ephemeral-port pressure the master creates for
  itself, and a transient `connect` failure on a HEALTHY hand reads as
  silence: three of them reap a hand that was serving fine, which an
  e2e run did before the interval existed. 200 ms is the rate a
  supervisor needs, because since `c893226` a dead hand costs no
  availability at all (its siblings are already accepting) and the
  probe governs how fast the slot is REFILLED, not how fast service
  returns;
- a hand gets a 3 s start grace; after that, three consecutive
  failed probes of a hand that is running (on Linux, its state is not
  `T`, `t` or `Z`) is "gone";
- gone → `os_kill` (harmless on a corpse), `os_wait` (the reap), the
  `worker-exited` event with the master's reason (`unreachable`) and
  what the reap answered. A hand the wait found ended is logged as it
  ended instead: `reason=exit code=C`, or `reason=signal code=-1` for
  a crash or a kill, as docs/DRAIN.md's table defines them. Either
  way the same tail follows: a fresh hand in the same slot, inheriting the SAME
  listeners so it comes back `serving`, with a fresh endpoint and
  `restarts` bumped: `worker-started … restarts=1`. A hand that died
  inside a second of starting is replaced after a 250 ms pause, so a
  config that kills every hand at once cannot spin the master;
- **since lobo#112 (0.1.6, lobo#110), a replacement first checks the
  executable's startup identity.** The master takes one `fs_stat` of
  `os_exe()` at start: device, inode, size and mtime (nanoseconds where
  answered). Before every later spawn, including a retry of a failed
  initial spawn, it follows the same path and compares. A different
  identity, or an unreadable/missing/non-file path, refuses the spawn
  with one `[emerg]` line: `replacement refused: binary identity
  changed`, `startup=[…] current=[…]`, and `restart lobo, or control
  upgrade when it exists`. That slot is retired for the master's
  lifetime, not retried on every pass; every surviving hand keeps
  serving. `status` retains the configured `workers: N`, with the
  vacant row `unreachable`, `pid=-1` and no restart increment. Restarts
  are not exported by `/metrics` at this pin, so the log is the refusal
  count (one line per refused slot). The initial cohort is not guarded;
  failure to capture its identity refuses startup before any hand.
  An identical copy at a new inode is also different: strict identity,
  not byte equivalence. Linux and macOS answer device/inode; where
  they are unavailable (windows's `fs_stat` have bits), SHA-256 of
  the file's contents substitutes for the pair, with size and mtime
  still compared. A symlink is followed, as exec follows it. This is
  a package-replacement guard, not protection against an untrusted
  writer racing between stat and exec (there is no atomic check/exec
  API here). **Named delta:** nginx forks its old master image and
  restores the count after an install; lobo execs a path and refuses
  when that path changed. Stop and restart lobo after installing to
  restore its count. Reload does not reset the identity and `control
  upgrade` remains unimplemented. Witnesses:
  `tests/shell/binary_identity_e2e.lu` and
  `tests/differential/binary_identity.py` (linux, inside a container);
- under `quit` or `stop` (and SIGTERM, which is `stop`), a gone hand
  is reaped and NOT replaced, nor is a vacant slot filled: no worker
  is started once the master has begun to stop, as nginx's master
  starts none once it is terminating or quitting. Under `quit` the
  master exits once every hand is gone; under `stop` it ends the rest
  at the shutdown. Before lobo#165, a hand whose end the master's wait
  reported in the same pass that handled `stop` was replaced, and the
  shutdown killed the replacement. The decision is
  `shell.slot_action`; witnesses: `tests/shell/slot_action.lu` (every
  case) and the admission drive's `shutdown` mode, which forces a
  hand's end and the stop into one pass from outside;
- a hand left alone as stopped, or whose control endpoint refuses a
  dial before a command is sent, is owed `reload`, `reopen` and `quit`.
  The master sends each missed verb once, in that order, after a
  successful probe or when the hand continues. A rejection or a missing
  reply after a possible send is not retried. The original control reply
  counts only immediate acknowledgements. Orders are not carried over
  to a replacement worker. `stop` kills a stopped hand with the rest
  at shutdown (SIGKILL ends a stopped process), and `quit` waits until
  it continues and drains, or until `stop`;
- a SIGKILLed master leaves its hands serving (nginx's workers
  notice a dead master through their socketpair channel; lobo's have
  none at this pin; a named delta, and #235's descriptor is what would
  close it). `kill -TERM` at the master is the orderly path:
  TERMINATE is `stop`, and `stop` fans out first.

What a crash costs now: `3a9462d` measured a 78 ms FAILOVER window
here, where the serving hand died, the port came free, and a standby's
next retry took it. `c893226` has nothing to fail over, since every
survivor already holds the same socket, so `tools/lobo-prefork`
measures a REQUEST instead of a failover, and prints it beside the
clock driver's own cost:

```
lobo-prefork: ok — the service did not blink across the crash
              (gap: 43 ms, MEASURED — minus the clock driver's own
              385 ms; an earlier run measured 78 ms of FAILOVER here, this one
              measures a request)
```
## The verbs fan out

Every verb the master takes reaches the hands over their endpoints,
in ordinal order (docs/CONTROL.md is the verb page):

| verb at the master | what the master does | what each hand does |
|---|---|---|
| `reload` | parses FIRST (D2: a rejected config reaches no hand and the reply names the generation that kept serving), advances its own configuration generation, then sends `reload` to hand 1, then hand 2, … | the `cbf52e7` in-process swap: a new generation serves, the old one DRAINS in place and retires — per process, watchable on that hand's own stanza |
| `quit` | fans out, then waits for every hand to go, reaps each, exits 0 | drains and exits |
| `stop` | fans out, gives each hand a moment, kills what is left | stops fast |
| `reopen` | fans out; cycles its own error log | cycles its outputs |
| `status` | folds every hand's stanza into a row (below) | answers its own stanza (with two extra lines) |
| `ping`, `upgrade` | answers itself | — |

The reply names the fan-out: `reload complete (generation 2)
workers=3/3`. The prefix is `e1c9d31`'s, so every script and every
differential row that reads it still reads it; the suffix is the
count of hands that took the verb.

Rolling replacement is still NOT what a lobo reload does, and the
reason changed. nginx's reload STARTS new workers on the new config
and tells the old ones to finish; the new workers accept on the
inherited socket, so no connection is refused. `3a9462d` could not do that
at all, because a socket could not be handed to a new process. `c893226`
can: the master holds the listeners and `os_spawn_with` hands them to
any child it starts, which is what the supervision path already
does when it REPLACES a hand. What stops lobo doing it for `reload` is
no longer the language; it is that the in-place generational drain
is a better answer for the same money, since an operator
watches generation 1 drain beside generation 2 on the SAME hand's
stanza, with no process churn and no window at all, and row 2 of the
control differential (zero refusals across a reload) is a row lobo
keeps either way. The hands are therefore LONG-LIVED and reload in
place, one after another; `worker-started`/`worker-exited` stay the
supervision's events, never a reload's. The sprint that wants nginx's
literal shape now has the surface for it; it should say why it wants
it.

`upgrade` is now reachable. The pair the binary swap needs, spawning
the new binary with the listeners in its inherit set and letting it
adopt them by position, is the pair this page is built on. The verb
still answers "not implemented" (docs/CONTROL.md), but the sentence
under it changed: it is unclaimed work, not an unavailable one.

## Status: a row per hand

`lobo status` (through the pid file, to the master):

```
lobo status
current generation: 2
quitting: false
events: 11
live-region-bytes: 196608
workers: 3
worker 1: serving control=127.0.0.1:52360 generation=2 live=0 accepted=28 events=9 live-region-bytes=65536 budget-503s=0 restarts=1
worker 2: serving control=127.0.0.1:52357 generation=2 live=1 accepted=32 events=14 live-region-bytes=65536 budget-503s=1 restarts=0
worker 3: serving control=127.0.0.1:52358 generation=2 live=0 accepted=31 events=9 live-region-bytes=65536 budget-503s=0 restarts=0
```

`accepted=` is `c893226`'s field and the sprint's instrument.
It sits after `live=` in the master's row and is APPENDED as a third
head line to a hand's own stanza; every earlier fact keeps its name
and its value, and both readers key on `field=` rather than on
position (`shell.stanza_int`, `stanza_field_sum`), so nothing that
read a `3a9462d` row stops reading one. With every hand
accepting on one socket, the only way to SEE the kernel distributing
the work is to ask each hand what it took, so an operator reads
distribution off `lobo status` the way this page's numbers were read,
and a lopsided column is a signal. A hand's
own stanza carries it too, as a third head line after `worker:` and
`listening:`.

- the head is `status_head_text`'s, with the master's numbers:
  `current generation` is the master's configuration generation,
  `events` its own seq top, `live-region-bytes` the SUM over the
  hands; `workers:` is appended (every earlier fact keeps its place);
- one row per hand: `serving` (holds every listener the config asks
  for; under `c893226` that is every hand), `standby` (waiting for one
  another hand holds: the windows fallback, and a hand whose adopt was
  refused), `unreachable` (answered nothing), or `stopped` (left alone
  as stopped, lobo#158: the master does not dial it, so its row is the
  master's own and its generation and counters read -1); its endpoint, so an
  operator can
  address ONE hand (`printf 'status\n' | nc 127.0.0.1 52357` is
  what the rig does); its current generation; `live` summed over its
  generations; its own `events` (seq is per PROCESS; docs/REPLAY.md);
  its region bytes; its budget refusals; how many times the master
  has replaced it.

The JSON twin (`--format json`, schema 1, additive): the master's
object carries `"workers_configured":N`, an EMPTY `"generations":[]`
(a master holds no generation table; the array stays so a schema-1
reader never branches) and a `"workers":[…]` array of objects with
the row's facts (`live_region_bytes`, `budget_503s`, the generation
objects' spellings).

A hand's OWN stanza is `e1c9d31`'s plus three head lines (`worker: N`,
`listening: true|false` and `accepted: K`) and, in JSON, three
members ahead of `generations`. The single process prints none of
them.

## Logs: the trailing `worker=` field

A hand stamps ` worker=N` on the END of every line it emits:
vocabulary events after their `seq`, prose notices at their end:

```
lobo: [notice] signal-received sig=reload verb=reload source=control seq=8 worker=2
lobo: [notice] generation-draining gen=1 held=1 seq=9 worker=2
lobo: [notice] listener 127.0.0.1:8080 acquired (port 8080) — serving worker=2
```

Appended, nothing renamed: every prefix pin from `003f3cc` to `e1c9d31` still
matches (the `e1c9d31` line is a PREFIX of the `3a9462d` line, asserted in
`tests/shell/worker_surface.lu`), the JSON door types it as a number
member through the same k=v decode, and the master's own lines carry
no field at all; they are the single-process shape, byte for byte
(`tools/lobo-prefork` greps both). N hands appending to one
`error_log` file (`O_APPEND`, line-granular, nginx's own posture)
stay separable by it. Access logs are untouched: nginx's have no
worker id, and neither do lobo's.

Two events join the frozen vocabulary (docs/DRAIN.md's table), the
master's: `worker-started worker=N restarts=R` and `worker-exited
worker=N reason=exit|signal|unreachable code=C`.

## The meter and the cap are per hand; `lobo status` is the fold

`memory_budget` admits a REQUEST; the region cap (`c2b9655`, the cap envelope)
bounds a body proc. Both live inside the process that serves the
request, so under `worker_processes N` they are per hand: a
budget of 64k is 64k in each of N processes, never 64k across them,
and so is `live_region_bytes()`, the runtime's per-process ledger.
The master's `live-region-bytes:` is the sum over the hands' readings
(a snapshot, one fetch per hand, on the control path); each row
carries its own. `tools/lobo-prefork` witnesses it: a 24 KiB file
under `memory_budget 4k` is 503 on the hand that served it, that
hand's row reads `budget-503s=1`, its siblings' read 0.

`/metrics` is served by whichever hand takes the scrape, and
since `c893226` that is a random hand, because every hand accepts. It
reports THAT process's counters plus the gauge `lobo_worker_id`
naming which, so a scrape says whose numbers it is and a
scraper can tell two scrapes apart. It is not yet the SERVICE's
numbers, and that is the open decision `3a9462d` named for the day this
one arrived: a master-served aggregation, or a `worker` label on every
series. The numbers to decide it with are now in hand and they argue
for the aggregation: a `worker` label multiplies the 61-series
exposition by N (18 hands on this box is 1,098 series for one server)
and the cardinality fence in docs/metrics.md exists to stop that,
while the master already folds `live-region-bytes` and
`accepted` over the hands on the control path and could fold the rest
the same way. Routed, with the reasoning, rather than built in the
sprint that could finally see it.

## The measurement

`tools/lobo-prefork-bench [N] [requests] [concurrency]`, not a
gauntlet gate (a number depends on the box), runs lobo at
`worker_processes 1` and `N`, then the pinned nginx at the same two,
same 1 KiB file, same `ab -n 20000 -c 32`, in two shapes (a connection
per request; `-k` keepalive), and reads cores-used as Σ cpu time over
the process tree ÷ wall time off `ps(1)`.

`04e0840` re-ran it as an A/B in one session, because the run-to-run
noise on this box is larger than some of the movements it had to
report: the SAME source at the same pin, built twice, once at the
commit before the deletion (the accept turn intact) and once after,
and both benched back to back on 2026-09-06 (macOS 15 arm64, 18 cpus,
N = 18). `c893226`'s own table, taken 2026-09-04, is in the last column.

| server | shape | with the turn | **free-for-all** | cores (turn → free) | `c893226`'s run |
|---|---|---|---|---|---|
| lobo worker_processes 1 | close | 13,203.76 | **13,508.27** | 0.65 → 0.69 | 11,277.81 |
| lobo worker_processes 1 | keepalive | 10,264.27 | **9,501.84** | 0.58 → 0.58 | 10,324.18 |
| lobo worker_processes 18 | close | 13,557.26 | **16,120.62** | 0.84 → **3.08** | 12,329.98 |
| lobo worker_processes 18 | keepalive | 9,554.14 | **38,960.68** | 0.65 → **4.54** | 9,934.98 |
| nginx worker_processes 1 | close | 27,656.32 | 27,731.17 | 0.48 → 0.45 | 23,488.10 |
| nginx worker_processes 1 | keepalive | 52,501.16 | 52,424.36 | 0.53 → 0.53 | 42,654.38 |
| nginx worker_processes 18 | close | 21,720.20 | 19,553.11 | 1.63 → 1.36 | 19,223.75 |
| nginx worker_processes 18 | keepalive | 72,960.48 | 86,432.66 | 1.95 → 2.04 | 83,831.08 |

(nginx's rows are the control: the oracle moved by up to 18% between
the two halves of one session, which is the scale of noise here and
why the lobo movements worth reading are the ones measured in
multiples.)

And the direct A/B, the shape `c893226` used for its 11,622-vs-17,347
estimate: three hands, `ab -n 6000 -c 32`, connection per request,
three runs of each binary, alternating nothing else:

| build | runs | median |
|---|---|---|
| with the accept turn | 13,417 · 12,866 · 12,863 | **12,866 req/s** |
| free-for-all | 25,470 · 23,663 · 21,443 | **23,663 req/s** |

1.84x, against the 1.49x the fix was predicted to be worth. The
prediction was made on the accept path alone; the measurement found
more, and the extra is named below.

Four readings:

1. The deletion is worth more than the accept path. At three hands
the close shape nearly doubles (1.84x), and at eighteen the KEEPALIVE
shape goes from 9,554 to 38,961 req/s, 4.1x, on a load that
contains almost no accepting at all. The cause is
`shell.accept_wait_ms`, the turn's other half, not the thundering
herd. It capped the
hand's WHOLE `net_wait` budget at the turn boundary, so a hand serving
thirty-two established keepalive connections woke on the ROUND rather
than on its own sockets, and stopped waiting on them at every slice
edge. The accept turn was throttling the serving path to keep the
accept path correct, and nothing in `c893226` could see that, because with
the turn there was no other posture to compare against.

2. `worker_processes N` is finally N-ish. The cores-used column is
the plainest reading: 0.84 → 3.08 on close and 0.65 → 4.54 on
keepalive at N=18. `3a9462d` could not put a connection on a second
process; `c893226` put them on all of them but let only one accept at a
time; `04e0840` lets them all work at once. Eighteen hands is still not
eighteen times (the 1 KiB static file and the loopback client are the
ceiling, and `ab -c 32` offers 32 connections to 18 processes) but
the shape of the curve changed sign.

3. One process did not move, and that is the control. 13,204 →
13,508 close and 10,264 → 9,502 keepalive: inside the noise, both
ways. `accept_turn(worker, hands, now)` returned `true` immediately
for `hands <= 1`, so a single-process lobo never paid for the turn and
gains nothing from its removal. Any movement in the N=1 rows would
have meant the deletion changed something it should not have.

4. lobo is within sight of the oracle on this shape now. Three
hands free-for-all serve 23,663 req/s against the pinned nginx's
27,731 at one worker and 19,553 at eighteen, so on the
connection-per-request shape this box's lobo now serves MORE than this
box's nginx at the same eighteen workers. The keepalive shape is where
the gap is real and stays real: 38,961 against 86,433. That gap is
W8's, not this sprint's.

The gates, in the order this campaign found them:

| gate | `3a9462d` | `c893226` | `04e0840` |
|---|---|---|---|
| the loop had no readiness surface (#127) | **the front gate**: 0.01 cores, one accept per pass | **gone** — 300x on the close shape | — |
| the kernel distributed nothing (#234/#235) | filed, unlanded | **gone** — 28/32/31 over three hands | still even free-for-all: 36/29/26 |
| `net_accept` parks after its readiness wait (#242) | not reachable — one hand held the listener | **the front gate**: the accept turn is the workaround and it caps N at one hand's accept rate | **gone** — the turn is deleted, 1.84x at three hands and 4.1x on keepalive at eighteen |

Idle cost is unchanged and was re-measured to say so. `c893226`'s own
A/B (the same binary built twice with only the wait swapped, 120 s
idle holding one keepalive connection) reported 0.32 s of cpu the `3a9462d`
way against 0.26 s, about 19% and not upstream's 37x, because lobo's
idle loop was asleep in a timer rather than busy. The turn's deletion
does not touch that: an idle hand with no connections waits the same
25 ms budget it always did, and now waits it on its own sockets
instead of on the round.

## Witnesses

- `tests/config/worker_processes.lu`, the directive on all three
  lanes: the reader's table, the oracle's `-t` diagnostic, and
  `auto`'s 0 sentinel (the RESOLVER left this surface at `c893226`; it is
  `os_cpus()` in main's `serve` arm now, and the count is the
  runner's, so what is asserted is a relation, never a value).
- `tests/shell/reuseport_e2e.lu`, `listen … reuseport` end to
  end: two hands on two members, the sum of the accepts moves by the
  run, a stopped hand's replacement binds its own member.
- `tests/serve/reuse_port_posture.lu`, why lobo does not take
  `reuse_port` by default, measured on the host that runs the file: a live
  three-member group, thirty dials, and which member the kernel woke
  printed as the finding. Asserts only what `[os.net.listen.opts]`
  promises everywhere (the group binds; every dial is accepted by
  SOME member; the survivor takes the rest after the others close).
  native + checked; lupin 0.1.25 predates wolf-lang#240.
- `tests/shell/worker_surface.lu`, the pure surface: the hand's argv
  and the args builder `os_spawn_with` wants (no shell, one value per
  element, the three internal flags), the two events, the trailing
  field (the `e1c9d31` line is a prefix of the `3a9462d` line, which is a prefix
  of nothing new; `accepted:` is a stanza head, not a log field), the
  master's rows and readers, and the accept turn's DELETION:
  `--hands` takes the ordinary unknown-option road, and `--inherit`,
  the one internal flag that outlived it, still refuses by name when
  it rides alone.
- `tests/shell/prefork_e2e.lu`, the real binary with
  `worker_processes 2`: both hands serving on the inherited listener,
  a GET served, each hand's own stanza (`worker: N`, `listening:
  true`, `accepted: K`), the distribution asserted (60 connections
  move the counter on BOTH hands), a hand told `stop` directly with
  the survivor serving on and the replacement coming back SERVING
  (`restarts=1`), `reload … workers=2/2` with every row at generation
  2, `quit` exiting 0 with the hands gone.
- `tools/lobo-prefork`, a gauntlet step, 38/38: three hands all
  serving and none standing by, 90 connections reaching all three
  (the counts printed), a REAL `kill -9` with the service not
  blinking, the master's `worker-exited reason=signal code=-1` /
  `worker-started restarts=1` and the replacement SERVING, the rolling
  reload's drain watched on whichever hand took the held connection
  (`c893226` cannot assume; the kernel picks), the per-hand budget, the
  log shapes both ways, `kill -TERM` at the master stopping the tree.
- `tools/lobo-prefork-bench`: the table above, re-runnable.

## What the master keeps, and what a hand is told

- **The master's memory** (found running lobo on PAX). Through 0.1.3 every
  supervision pass rebuilt two lists per hand and built its wait set,
  its probes' endpoints and its log lines in the master's root region,
  never freed: +340 KB a minute at four idle hands on wolf 0.2.27,
  +259 KB on 0.2.28 (`rss-t2{7,8}idle/`). A pass
  now runs in `region pass`, the hand table is stored in place (a
  hand's endpoint kept as its port; a `unix:` sibling's path is
  derived), and a reload's model and log output are built under
  `in life`, bounded by the reloads, as the hands have done since lobo#71.
  Measured: 0 KB over 300 s idle; `tools/lobo-membudget`'s master row
  (60 s, bound 64 KB) read 392 KB at trunk and 0 after.
- **A hand's pid.** The master's `status` rows carry `pid=` for each
  hand (`os_proc_pid` of its spawn handle), and the pid file holds the
  master's (docs/CONTROL.md).

## A master with no `control` directive, and signals by name

- **A master hears signals whether or not it has a control listener.**
  Through lobo#80 the master built its wait set, and waited at all, only
  when the configuration had a `control` directive. Without one it
  never waited on its signal forwarder: it used a whole core and
  answered no signal (measured at `af0fa41` with `worker_processes 2`:
  500 cpu ticks in 5 s idle, nothing after `kill -HUP` or `kill
  -TERM`; `logs/nomaster-t28.log`,
  `nomaster-t29.log`). The forwarder's read end is in the wait set
  either way now: 0 ticks idle, a HUP fans `reload` out to every hand
  and a TERM stops the tree (`nomaster-wip.log`;
  `tests/shell/signal_send_e2e.lu` step 3).
- **`-s` reaches such a master by signal** (docs/CONTROL.md): the pid
  file holds the master's `os_pid()`, and `lobo -s reload` sends
  RELOAD to it. The master still tells its hands over their own
  endpoints, which a hand has with or without the directive; a reply
  is how the master counts `workers=k/n`.
- **Meanings are named.** RELOAD, TERMINATE, QUIT and USER (`reopen`,
  new) are `std.signal`'s functions; the forwarder's teardown probe is
  UPGRADE, by name. No bit and no host signal number is written in
  `src/` or `tests/`, and the gauntlet's `signal names` step holds it.
- **What a parked download costs a hand** (README, Limits): since wolf
  0.2.29 a hand serves as many as its descriptors and the host's
  threads allow, where it stopped at `4·max(cpus, 2) - 1`.

## `worker_connections` is each hand's own (lobo#84)

- **The limit is per process**, as nginx's is per worker: each hand
  holds `worker_connections - listeners - 1` client connections
  (nginx counts a worker's listening sockets and its channel to the
  master; a hand has the same listeners and its own endpoint to the
  master). `worker_processes 4` with the default 512 and one `listen`
  serves 2,040 clients. Measured on the oracle: 14 at 16 with one
  worker, 28 with two.
- **What a hand does at it:** idle connections are closed to make
  room, an eighth at a time. With none idle, a full hand on an inherited
  shared listener leaves the client listeners out of its wait for
  20 ms before taking and refusing a connection. A sibling with room
  can take it instead. Control, signals and established connections
  remain in the wait. When every hand is full, queued refusals share
  one pause: its expired permit carries across bounded HTTP bursts and
  every ready listener, including TLS and extra listeners. Only an
  immediate probe finding every eligible queue empty re-arms it.
  Descriptor-failure backoff always takes precedence. Single serving
  workers (including one-hand masters) and `reuseport` listeners keep
  immediate refusal. Sharing is the master's actual group and inherit
  set, not a worker's re-read configuration; TLS pause eligibility uses
  TLS's existing connection count, without changing its accounting.
  Each hand logs its own lines, with its `worker=N` field.
- **Connection metrics are per hand:** `lobo_connections_refused_total`
  counts new clients closed for lack of a slot;
  `lobo_connections_evicted_total` counts idle clients closed to make
  room; `lobo_accept_failures_total` counts failed client or control
  accepts by `reason="emfile|enfile|other"`. A scrape reads one hand,
  identified by `lobo_worker_id`, never a master-wide sum. The counters
  survive reloads and reset with the process; see `docs/metrics.md`.
- **The descriptor limit is each hand's too**, inherited from the
  master. The master prints nginx's start warning once
  (`N worker_connections exceed open file resource limit: M`); each
  hand holds its own two descriptors in reserve and answers the
  master's fan-out at its limit (docs/CONTROL.md).
- **A reload applies the new value to the running hands** (a named
  delta: nginx starts new workers under the new configuration and
  retires the old ones with theirs). The listening sockets are the
  ones bound at start, so the count they take does not move.
- **`worker_rlimit_nofile` is still refused by name.** nginx sets each
  worker's descriptor limit with it; wolf has no call that sets a
  resource limit, and a directive that parsed and did nothing is what
  lobo#84 was. Set the limit where lobo is started.


## The hands drop to `user`; the master keeps root (lobo#96)

nginx's master, started as root, keeps root and runs its workers as the
`user` directive's user and group. lobo does the same since lobo#98, with
`std.process.set_ids` (wolf 0.2.30+, wolf-lang#747): one
call that sets the supplementary groups, the group ids and the user ids
in that order and reads them back, so a hand is wholly the user or the
call fails.

- **Who.** Root with a `user` line starts a master and its hands even
  under `worker_processes 1` (one hand): nginx has a master unless
  `master_process off`, which lobo refuses by name. The master binds the
  listeners — a port below 1024 is fine — and never drops. Not root,
  `user` is nginx's `[warn]` and nothing changes.
- **When.** A hand drops after it has adopted its listeners, bound its
  control endpoint and read its certificates and keys, and before the
  first log line it writes or the first connection it serves.
- **To whom.** The user by name from `/etc/passwd`; the group named by
  the second argument, else the group NAMED like the user (nginx's
  rule); the supplementary groups are that group and every group that
  lists the user as a member (`std.os.users.groups_of`). Measured
  against the pinned nginx as root in a container (lobo#98
  §2): `user lw lwx;` gives `Uid: 1500 ×4`, `Gid: 1600 ×4`, `Groups:
  1600`, and `user lw;` gives `Gid: 1500 ×4`, `Groups: 1500 1600`, the
  same lines from lobo's hands as from nginx's workers
  (`tools/lobo-user`, a gauntlet step).
- **The logs.** The hands are not root, so the master makes every log
  file the configuration names and gives it to the user (the owner; the
  group stays) before the first hand starts and again before a reopen
  reaches the hands — nginx's order at reopen ("Controlling nginx": the
  master re-opens the files and gives them to the workers' user, then
  the workers re-open them). nginx leaves them root's until the first
  reopen because its forked workers inherit the master's descriptors;
  lobo's hands are exec'd and open their own, so it gives them at start
  too (a named delta).
- **When it fails.** An account that does not exist is refused at
  `-t`, at start and at a reload, in nginx's words (`getpwnam("x")
  failed in <file>:<line>`, `getgrnam`). A hand whose drop fails ends
  with exit 2 and the master does not respawn it (`worker N exited with
  fatal code 2 and cannot be respawned`, nginx's line). The drop is
  linux's at this pin (`set_ids` answers `unsupported` elsewhere), so
  root with `user` on macOS is refused by name.
- **Named deltas.** Root with NO `user` line kept lobo's one root
  process and said so in one `[warn]`; nginx drops to its default
  `nobody nobody` (lobo#103 retires this one: below). A hand reads a
  reload's files as the user, so a
  reload whose configuration or key only root may read is refused by
  every hand: the master answers `reload complete (generation 2)
  workers=0/2` and the hands keep serving the generation they had
  (measured, `ev/reload96-h96.log`).
- **The upstream trust file.** The workers' user must be able to read each
  `proxy_ssl_trusted_certificate` file (mode 0644 is enough, in a directory
  that user may enter): a worker reads it at its start, still as root, and
  again at a reload, as the user.

That quoted reply is historical. In unreleased 0.1.6, fewer than N
worker acknowledgements produce `reload incomplete (generation M)
workers=K/N: …` and the control CLI exits 1, not 0. The master has already
advanced; this is not rollback or generation reconciliation. Workers may
still serve older configurations, including after their next successful
reload has advanced their own generation counters. Master-to-worker
configuration/key transfer remains lobo#101; `tools/lobo-user` holds the
truthful reply and the surviving workers' behavior.

## Root with no `user` line drops to nginx's default

The `user` default was a ruling asked at audit; the recommendation,
"match nginx", with the warning kept where `nobody` does not exist, is
what lobo does since lobo#103. nginx documents its default as `user nobody
nobody;`. As root with no `user` line its workers take ids by a rule
measured on the pinned 1.30.4 as root in containers
(lobo#103), never read from its source:

- the names are resolved when nginx starts, through the host's name
  service: `nobody` renumbered to 99:99 gives `Uid: 99`, `Gid: 99`;
- the GROUP is the build's: the oracle built on arch asks for the group
  `nobody`; CI's, built on ubuntu (which has no such group and `nogroup`
  at 65534), starts there with `Gid: 65534`;
- with no such account, or no such group, nginx refuses to start:
  `[emerg] getpwnam("nobody") failed` (`getgrnam`), where the name
  service has none (an arch host's `systemd` module answers `nobody`
  with no line in `/etc/passwd`, and nginx then drops to its 65534);
- the supplementary groups are the gid and every group listing
  `nobody` as a member.

lobo is one binary for every linux, so it takes the account named
`nobody` and the group named `nobody`, else `nogroup` — on each
distribution what that distribution's nginx takes — off `/etc/passwd`
and `/etc/group` (`config.default_ids`, pure, held row by row in
`tests/config/user_directive.lu`). So root with no `user` line is a
master that keeps root and its hands (one with `worker_processes 1`)
drop exactly as a `user` line's do (above): the logs are given to the
user, a root-only file is 403, port 80 still answers. On ubuntu 24.04
and arch alike that is `Uid: 65534 ×4`, `Gid: 65534 ×4`, `Groups:
65534`, the same lines as nginx's worker in the same container
(`tools/lobo-user` rows 6–9, against the oracle where it runs). lobo
prints nothing about it, as nginx, and keeps root with one `[warn]`
where it cannot follow (named deltas):

- **No account named `nobody`** (or no group for it): nginx refuses to
  start; lobo keeps root and says so — a root deployment in a minimal
  image that served before keeps serving. lobo reads the files only, so
  a `nobody` only the name service answers is not seen.
- **A host that cannot drop** (macOS: `set_ids` is linux's at this pin).
- **`cert auto`**: hand 1 owns the renewal and writes lobo's own
  certificate store, which a drop has not been verified against
  (lobo#102); nginx has no `cert auto`.

**`user root;`** keeps root in the hands, as it keeps nginx's workers
root: the way to say 0.1.4's posture in the configuration.

What changes for an operator who ran lobo as root with no `user` line
(every root deployment of 0.1.0–0.1.4, which refused `user` as root):
the hands are not root, so a file only root may read is no longer
served (403), the log files become the user's, and a reload whose
configuration or key only root may read is refused by every hand
(lobo#101, above), where it took before.


## The exchange pool (lobo#107; remeasured at lobo#113)

On the normal exchange path, a proxied request does not wait inside the
serving loop. The loop prepares
its exchange and sends its job to an idle proc of the pool; when none is
idle it makes a proc and a loopback job connection. The proc reports the
account before its completion line, then waits for another job on the
same connection. There is no new job socket or wolf proc per steady-state
request. This design landed in lobo#107, not lobo#113.

- If the job listener or job pair cannot be made, the existing named
  inline fallback remains. This is not a promise of nonblocking connect
  under resource failure.
- The job crosses as owned bytes. A view into the serving pass's region
  cannot be lent to a proc that may outlive that pass.
- Two job-socket descriptors stay with each idle proc for up to five
  seconds after its last exchange. Idle entries leave earlier when an
  accept is refused for lack of a descriptor.
- An exchange that ends without a report is noticed by its proc's exit
  monitor, which the loop asks once a second about exchanges a second old
  or more. The client is closed, what the proc left open is closed, and
  the error log has an `[alert]` line. Nothing is written to the client,
  because what it was already sent is not known.
- A live proxied request still counts as two connections against
  `worker_connections`; the pool does not bypass that limit.
- A stop byte wakes an exchange's upstream wait. A client abort is watched
  too; the known TLS-record boundary is still documented in the parity
  ledger. The pool is not a nonblocking connect implementation:
  wolf-lang#835 and #836 remain open.
- Runtime threads are not wolf procs. A nearly constant Threads reading
  can hide repeated compensation-thread creation. lobo#113 observed 1,981
  distinct TIDs in a 20,000-request sample while Threads stayed 11–12;
  the sample misses short-lived threads and is a lower bound.

The memory witness is a fixed, sequential workload, not a claim about
all concurrent exchanges. See `docs/BUDGET.md` for the CPU-counted census
and `docs/PROFILE.md` for the request cost.

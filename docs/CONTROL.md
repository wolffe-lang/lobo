# The server takes orders

A running nginx takes orders from `kill(2)`: `nginx -s reload` looks up
the pid in the pid file and sends `SIGHUP`, and the KERNEL does the
authorizing: you may signal that process if you own it. Since lobo#83
(wolf 0.2.29: `os_pid`, `os_signal_send`) lobo takes orders that way
too: with no `control` directive, `lobo -s stop|quit|reload|reopen`
signals the pid in the pid file. A signal cannot answer, and on windows
`RELOAD` and `UPGRADE` have no analog at all ([os.signal.platform]):
nothing outside the process can raise them. So lobo also has a control
endpoint, a loopback listener a running server takes verbs on, which
`e1c9d31` widened from a reload pipe into the server's order desk. Through
lobo#80 the endpoint was the only door: the pin had no getpid and no
signal send (wolf-lang#126).

This page is the CONTRACT for that surface. docs/DRAIN.md owns what a
reload DOES (the generation table, the status stanza, the frozen log
vocabulary); this page owns how an operator asks for it.

## The directive

```nginx
control unix:/run/lobo/control.sock;           # a uid boundary
control 127.0.0.1:9001;                        # loopback, no secret
control 127.0.0.1:9001 token /etc/lobo/ctl;    # loopback + a shared secret
control 9001;                                  # a bare port is a LOOPBACK bind
```

Main context, one to three arguments, off by default: no `control`
directive means no listener. It is lobo-NATIVE (nginx's `-t` rejects
the name) and the second arm is spelled `token <file>`; a `control`
with a keyword and no file, or a keyword that is not `token`, is a
named `-t` error (`config.control_check`), never a silently ignored
one.

The pid file holds the master's pid, `<pid>\n`, nginx's own format
(lobo#80, found running lobo on PAX), so `kill -HUP "$(cat logs/lobo.pid)"`
reaches a running lobo as it reaches nginx. The pid is `os_pid()`
(lobo#83, wolf 0.2.29; at lobo#80's pin there was no such builtin and lobo
read `Tgid:` from `/proc/self/status`, or asked a child shell for
`$PPID` where there is no `/proc`). The start notice names the pid.
With a `control` directive, `lobo -s`, `lobo status`, `lobo control`
and the next start's stale-pid check CONNECT to the endpoint; they
derive it from the configuration they already read (the `control`
address, resolved under `-p`), so only an endpoint the configuration
cannot name — `control 127.0.0.1:0`, whose port is the kernel's —
rides a second line of the file. Every reader also takes 0.1.3's
endpoint-only file. Through 0.1.3 the file held the endpoint and no
pid, so a signal needed the pid from the shell that started lobo
(`$!`).

The master's `status` rows carry each worker's pid (`pid=`, from the
spawn handle: `os_proc_pid`, wolf 0.2.27), for an operator who signals
one worker.

**A relative `unix:` path lives under the prefix** (lobo#54), as
every relative path nginx reads does (`pid`, the logs, `-c`; the
pinned oracle's `pid` is measured doing so in the differential's row
5) and as lobo's `pid` and token file always did. `control
unix:logs/control.sock;` under `-p /srv/site` binds
`/srv/site/logs/control.sock`, whatever folder lobo was started from.
Every client reads the address as CONFIGURED (`unix:logs/control.sock`,
from the configuration since lobo#80; from the pid file before)
and resolves it under its own `-p`, exactly as the server
did to bind it, so `lobo -p /srv/site -c /srv/site/conf/nginx.conf
status` answers from any folder — including against a server started
in its prefix with the default `-p .`. Until lobo#56 the path was bound
and dialled against the current folder: from anywhere but the prefix
every verb answered "not responding", and a server started elsewhere
could not bind at all. The socket path is the prefix's spelling plus
the configured one, never longer; mind sun_path (about a hundred
bytes: 104 on macOS, 108 on linux) under a deep absolute `-p` —
startup names the length when it does not fit.

## The listener, per host — measured, not assumed

Two transports since `c893226`, and the `unix:` one is the recommended
default where the host has it.

At `e1c9d31` wolf had NO unix-domain socket on any host: every spelling
answered a bare `io`, so a program could not even tell "this host has
no unix sockets" from "that path is wrong". That sprint shipped
loopback TCP everywhere and filed wolf-lang#227. The surface landed
at the `c893226` pin (`[os.net.unix]`, wolf-lang#236; `std.net.unix` wraps it in
wolf-std) and the `control` directive gains the address form the
filing asked for:

```nginx
control unix:/run/lobo/control.sock;
```

`unix:<path>` is nginx's own spelling (`listen unix:/path`), so an
operator who knows nginx knows this one. The path is used as written.

Why it is the recommended form: a socket in the filesystem
namespace is how haproxy's `stats socket`, systemd and nginx-plus's
api authorize an operator, with file permissions as the boundary. A
loopback port is not a uid boundary: every local user on the host can
dial 127.0.0.1, which is why `e1c9d31` grew the token arm.
With a unix endpoint in a directory the operator owns, the token is
optional; it stays for the TCP form and for a host with no unix
family.

The rows, and what lobo does with each (`bind_control` in main;
`[os.net.unix]`'s vocabulary, each row refused under its own name,
which is what the filing asked for):

| row at bind | lobo |
|---|---|
| `unsupported` | **refuses at startup, by name**: "this host has no unix-domain sockets, so `control unix:…` cannot be served … use a loopback address with the token arm instead". windows at this pin |
| `exists` | **takes over a stale socket; refuses everything else, and does not clobber it** (lobo#94). A SOCKET at the path that refuses a dial (nobody listens on it), whose pid file names no live process (`kill(pid, 0)` answers no such process; no pid file, or this process's own pid, names none), is removed with one line, `[warn] removing stale control socket "<path>" (no lobo answers on it)`, and bound — the rule lobo and nginx both apply to a stale pid file. A live lobo answers its own socket, so its path is never taken; an ordinary file, a directory, a link, or a socket whose pid file names a live process is refused: "something already exists at …". Remove it yourself if you know which. The pinned nginx refuses every existing path at `listen unix:` (`bind() … failed (98: Address already in use)`, measured at lobo#98) — it has no control socket to compare |
| `not_found` | the directory on the way to the path does not exist |
| `denied` | the caller may not create it there |

Cleanup is the binder's. `net_close` of a unix LISTENER unlinks
its path, so an orderly `stop`/`quit` leaves nothing behind, and
since lobo#98 (lobo#94) so does a start that fails after its bind: it
takes back what it made in reverse (the pid file, the control socket,
the listeners) before it exits 1 — through 0.1.4 a start whose pid
file write failed (lobo#93: at `ulimit -n 11`) left the socket, and every
later start refused on it. A SIGKILLed master still leaves the socket
file; the next start's stale-pid check and the stale-socket rule above
take it over when nobody answers on it. A hand's endpoint is the master's to clean: the master NAMES
those paths (below), so it removes a dead one before starting a
replacement, the one case `[os.net.unix]` says a program may unlink
unconditionally.

Under `worker_processes N`, the hands' endpoints follow the
master's. A unix master gives hand *i* the sibling path
`<master>.w<i>` (`/run/lobo/control.sock.w2`), so every hand's order
desk inherits the directory's permissions and a hand's endpoint is a
uid boundary too. That was `3a9462d`'s residue and it closes here: under
a TCP master the hands still get loopback ports, the same
non-boundary the master has.

std is not in this path. lobo calls the builtins (`net_listen_unix`,
`net_connect_unix`) directly. `std.net.unix` exists and is good, but
std wraps neither `net_listen_with` nor `net_adopt_listener`
(wolf-std#6, still open), so the many-hands listener path has
no std tier at this pin, and using std for one half of the control
channel and a builtin for the other would be two seams where this
repo has always had one.
The day #6 lands, these call sites move to `std.net`'s spellings with
no behavioral change.

## The verbs

One line in, one line out (`status` answers a multi-line stanza read to
close). Every verb is reachable three ways: over the wire, through
`lobo -s <verb>` for nginx's four words, and through `lobo control
<verb>` for all seven.

| verb | what it does | signal twin | reply |
|---|---|---|---|
| `reload` | re-parse the config, freeze a new generation, drain the old one | `SIGHUP` (RELOAD) | `reload complete (generation N)` / `reload rejected: …; keeping generation N` / `reload incomplete (generation N) workers=K/M: …` |
| `quit` | graceful: stop accepting, drain, exit | `SIGQUIT` (QUIT) | `quit: draining then exiting (generation N)` |
| `stop` | fast shutdown | `SIGTERM` (TERMINATE) | `stop: shutting down (generation N)` |
| `reopen` | cycle the log outputs | `SIGUSR1` (USER; lobo#83, a meaning since wolf 0.2.29) | `reopen: log outputs cycled (generation N)` |
| `status` (`status json`) | the `cbf52e7` drain stanza, human or schema-1 JSON | — | the stanza |
| `upgrade` | the binary-swap verb — **unclaimed at this pin**, and dispatched so it can say so | — (see below) | `upgrade: not implemented at this pin — … when it lands it lands HERE` |
| `ping` | liveness | — | `pong` |

`lobo -s` still takes nginx's four words (`stop`, `quit`, `reload`,
`reopen`), and that parity is probed against the oracle in
`tools/lobo-shell`, so `status`, `upgrade` and `ping` ride the
lobo-native `lobo control <verb>` subcommand instead of a widened `-s`.
A rejected or incomplete reload, an unknown verb, an `unauthorized`
answer and `upgrade`'s named refusal are all exit 1. This verdict applies
to the control endpoint, not the signal-only path described below.

**A master that does not answer is exit 1 too** (lobo#47). The
client waits 2000 ms for the reply; an endpoint that takes the line
and answers nothing in that time gets

```
lobo: [error] the master at unix:/srv/site/logs/control.sock did not answer within 2000 ms (it is running but busy or stalled; the command was sent and may still take effect)
```

on stderr, nothing on stdout, and exit 1, for `lobo status`, `lobo
control <verb>` and `lobo -s <verb>` alike. Until lobo#56 that silence
read as an empty reply: a blank line and exit 0, so `lobo status |
grep …` could not tell "no answer" from "no match". A peer that closes
without a byte is `control channel error`, exit 1.

**The server reads an order beside its serving loop** (lobo#72). An
accepted control connection waits in a slot until its whole line, up to
its newline, the peer's close or 4,096 bytes, has arrived, and the loop
reads it only when its bytes are there, so a control connection never
delays the clients. The line has 2000 ms from the accept. When that time
is spent, the server dispatches what arrived (an incomplete verb is
answered `unknown verb`, or `unauthorized` where a token is configured)
and closes the connection. Orders are read one at a time: the next
control connection is accepted when the slot is free. A master reads its
own orders the same way. `tests/shell/control_drip_e2e.lu` and
`tests/shell/control_flood_e2e.lu` hold this against the binary.

Why `upgrade` exists before it works: it is the one verb the
endpoint reaches that no signal does. On unix, UPGRADE's bit is lobo's
own probe — through lobo#10 the poll the serve loop self-raised to bound
its signal wait, and since lobo#11 (lobo#8) the single raise that retires
the parked signal forwarder at shutdown — so a real outside `SIGUSR2`
is indistinguishable from the probe and is ignored (the `cd8f865`
residue). On windows there is no external RELOAD or UPGRADE at all. Naming the verb
here puts the binary swap at this endpoint when it lands, and the
reply says so instead of answering `unknown verb`.

## `-s` with no `control` directive: a signal to the pid

With no `control` directive, `lobo -s stop|quit|reload|reopen` does
what nginx's does: it reads the pid from the pid file and sends the
verb's signal (`stop` TERMINATE, `quit` QUIT, `reload` RELOAD, `reopen`
USER; on unix `SIGTERM`, `SIGQUIT`, `SIGHUP`, `SIGUSR1`). It prints
nothing and exits 0 once the signal is sent. A signal carries no
reply: a reload the master rejects is in the master's error log, as
nginx's is, and the exit code does not say so. A configuration with a
`control` directive keeps the endpoint, whose reply does.

The pid file's two failures have nginx's shape (measured against the
pinned oracle, which prints `invalid PID number "…" in "<file>"` and
`kill(<pid>, <n>) failed (3: No such process)`, each exit 1):

```
lobo: [error] invalid PID number "unix:logs/control.sock" in "logs/lobo.pid"
lobo: [alert] kill(4194000, 1) failed (no such process: a stale pid file, or no lobo is running there)
```

The number after the pid is the host's for the meaning, asked of the
runtime (`os_signal_number`); lobo's source names meanings and writes
no bit and no host signal number ([os.signal.set.stable];
`tools/lobo-gauntlet`'s `signal names` step holds that).

`lobo status` and `lobo control <verb>` need a connection and refuse
without the directive:

```
lobo: [error] no "control" directive in nginx.conf: `status` and
`control <verb>` need the control endpoint (a reply needs a
connection), so add `control unix:logs/control.sock;` and restart —
`-s stop|quit|reload|reopen` reach a running lobo without one, by a
signal to the pid in its pid file
```

A master with `worker_processes` above 1 and no `control` directive
hears the signal and fans the verb out to its workers. Through lobo#80 it
did not: with no control listener its loop never waited on the signal
forwarder, so it used a whole core and answered no signal (measured at
`af0fa41`, built with wolf 0.2.28 and 0.2.29 alike).
`tests/shell/signal_send_e2e.lu` holds all of this against the binary.
Since lobo#123 (lobo#91) `tools/lobo-signal` also measures such a master
directly, with two hands and no `control` directive. Over a 3 s idle
window its own cpu time must stay at or under a tenth of a cpu. It
reads user plus system time from `/proc/<pid>/stat` on linux and from
`ps` on macOS. A real `kill -HUP` must then make both hands activate
generation 2, and a real `kill -TERM` must end the tree within 8 s.
Every step has a bound, so a deaf master fails the row rather than
hanging it.

## Out of descriptors: the reserve (lobo#84)

A control connection needs a descriptor like any other, and through
0.1.3 a lobo at its descriptor limit did not answer `lobo status`:
the accept failed, nothing was logged, and the loop went round on the
listener that stayed ready (measured at trunk `1d23471`, one process
under `ulimit -n 32` with 40 idle connections: `status` unanswered
after 2000 ms, 293 cpu ticks in 4.5 s).

A serving process now holds two descriptors it does not use
(`/dev/null`, or the configuration file where the host has no such
device; a start that could open neither says so at `warn`):

- before a control accept, lobo asks the host for a descriptor and
  gives it straight back. When there is none, the first reserve is
  closed and the order's connection takes its place. The order is
  answered, its connection is closed, and the reserve is taken back
  before a client can take the descriptor. The question comes before
  the accept because what a failed accept costs is the host's: linux
  leaves the connection queued to be taken again, and macOS drops it
  (measured in CI: with the reserve let go only after the failure,
  `status` got no reply there);
- a `reload` or a `reopen` is given the second while it runs (a
  reload reads the configuration and its certificates one file at a
  time; both open log files). It is taken back at the next pass, or
  as soon as the host has a descriptor again.

So `status`, `reload`, `reopen`, `quit` and `stop` answer with the
process at its limit, over the endpoint and by signal.
`tests/shell/control_exhausted_e2e.lu` holds it: a lobo under
`ulimit -n 64` (the limit is that process's own), 100 idle
connections, `status` inside 1000 ms, a `reload` that takes, a `stop`
that is answered. At trunk the test is red at its `status`.

nginx has no control endpoint; its orders are signals, which need no
descriptor. What the two servers do with their CLIENTS out of
descriptors is the same, and is in README (Limits) and
docs/LOGGING.md.

Not covered: an order that needs more than one descriptor at a time
beyond its connection (a reload whose new configuration opens several
log outputs has one descriptor for them until more return); and the
master of
`worker_processes N`, which holds a handful of descriptors whatever
its hands hold and has no reserve of its own.

## A verb and a signal are the same code path

Both triggers reach ONE dispatch in the serve loop, and ONE emission
site stamps the vocabulary event, so the log a control reload writes is
the log a `SIGHUP` writes. `f283537`'s vocabulary gains no event and no new
key: `signal-received` grows a trailing `source` field
(appended, nothing renamed, every earlier prefix pin still matches),
and `source` is the only difference.

Measured, from one server reloaded twice, once over the endpoint and
once by a real `kill -HUP`:

```
lobo: [notice] signal-received sig=reload verb=reload source=control seq=8
lobo: [notice] generation-draining gen=2 held=0 seq=9
lobo: [notice] generation-loaded gen=3 id=18ab24c71d9f8610 seq=10
lobo: [notice] generation-activated gen=3 seq=11
lobo: [notice] generation-retired gen=2 drained=0 aborted=0 age-ms=0 seq=12

lobo: [notice] signal-received sig=reload verb=reload source=signal seq=13
lobo: [notice] generation-draining gen=3 held=0 seq=14
lobo: [notice] generation-loaded gen=4 id=18ab24c71d9f8610 seq=15
lobo: [notice] generation-activated gen=4 seq=16
lobo: [notice] generation-retired gen=3 drained=0 aborted=0 age-ms=0 seq=17
```

`tools/lobo-signal` asserts this with a diff: it extracts both
five-line blocks, normalizes the generation numbers, the seq stamps,
the content hash and the age, and requires exactly one differing line;
then it normalizes `source` too and requires the blocks to be
byte-identical.

`status`, `ping` and `upgrade` have no signal twin, and `reopen`
(whose twin is `SIGUSR1` since lobo#83) stamps none on either door: these
four emit NO vocabulary event, so `sig`'s value set stays the frozen
`reload|terminate|quit`, and a verb that changes no generation writes no
generation event. An unauthorized line emits no event either; the
refusal is a prose notice at `warn`
(`lobo: [warn] control: unauthorized command rejected`), so the seq
stream stays the stream of decisions the loop took.

## Under `worker_processes N`: the verbs fan out

With N >= 2 hands (docs/WORKERS.md) the endpoint above is the
MASTER's, and every verb it takes reaches each hand over that hand's
own loopback endpoint, in ordinal order: `reload` is parsed by the
master first (D2 holds: a rejected config reaches no hand) and then
rolled through the hands one at a time, each swapping and draining
in place; `quit`/`stop`/`reopen` fan out; `status` folds a row per
hand. The replies keep `e1c9d31`'s prefixes and gain a suffix naming the
fan-out (`reload complete (generation 2) workers=3/3`), so every
script and every control-differential row that reads the prefix
still reads it. A hand's endpoint is an order desk too: it is
printed in its status row, it is authorized by the same `token
<file>` (each hand reads the file itself; no secret crosses an
argv), and a verb sent to ONE hand acts on that hand alone, which
is how the witness stops a serving hand and watches a standby take
the listener.

If the master accepts the configuration but fewer than N workers accept
the reload, it instead answers `reload incomplete (generation M)
workers=K/N: …`; `lobo -s reload` over the endpoint and `lobo control
reload` exit 1. For example, every dropped worker can reject a file only
root may read even though the root master validated it. This is **not a
rollback**: the master has advanced and workers may still serve older
configurations. Inspect their individual generations with `lobo status`.
Reading configuration and keys in the master and passing the parsed
result to workers, including generation reconciliation, remains lobo#101.
`tools/lobo-user` checks the root-only rejection, continued old-worker
serving, full success and restored-readability acknowledgements.

A hand left alone as stopped (lobo#158, docs/WORKERS.md) is not sent a
verb: `reload`, `reopen` and `quit` count it as not acknowledged (so a
reload answers `reload incomplete … workers=K/N`), and each it missed
is sent to it once when it continues. Its `status` row reads `stopped`,
written by the master with no dial, its generation and counters -1. The
master's dial to each hand is bounded by 250 ms, and the command line's
dial to the master by the client's deadline (2000 ms), so `lobo status`
against a master that does not accept says it did not answer within
that time instead of waiting on the kernel.

## Authorization

Two arms, and the posture of each.

Arm 1, the loopback bind (always). The listener binds 127.0.0.1
and nothing else, forever; a bare port in the directive becomes a
loopback bind. A TCP address that is not loopback (anything but
127.0.0.0/8, `localhost` or `[::1]`) is refused by name, by `-t` and at
start: `"control" address "0.0.0.0:9001" is not a loopback address in
…`. This keeps the endpoint off the network. It does NOT keep it away
from other users of the same host.

Arm 2, the token file (opt-in). `control <addr> token <file>` arms
a shared secret. The wire line becomes `<secret> <verb>`; a line without
it, or with the wrong one, is answered `unauthorized`, dispatches
nothing, and changes nothing.

- lobo READS the token file and never writes one. The obvious
  design, generating a secret at startup with `os_random` and writing
  it out, is unavailable: std has no file-permission surface at this
  pin (no chmod, no create-with-mode, no umask query; wolf-std#5), so
  a token lobo generated would land at whatever the umask says,
  commonly world-readable. The operator creates the file with the mode
  they want; lobo reads its first line.
- A config that names a token file lobo cannot read refuses at
  startup, saying which of missing, unreadable or empty it was. That
  keeps an endpoint from arming auth that does nothing.
- `ping` is exempt. It is the liveness probe `-s` and the startup
  stale-pid check use; it reveals nothing but existence; and gating it
  would let a rotated token make a LIVE master look dead, which would
  have the next start replace a running server's pid file.
- The startup notice says which arm is live: `control 127.0.0.1:9001
  (auth: loopback + token)` or `(auth: loopback only)`.

The token is not a transport secret. It crosses loopback in clear,
and anyone who can read the token file can use it. It is a
*local user* boundary standing in for the file-permission boundary a
unix socket would give, and it is only as good as the mode the operator
put on that file. Since wolf-lang#227 landed the socket IS the
boundary and this arm becomes the windows fallback.

## The nginx differential

`tools/lobo-control-differential` (a gauntlet step) runs the pinned
oracle beside lobo, drives the same reload script at both, and measures
the same things. Four rows CARRY:

| row | measurement | both servers |
|---|---|---|
| 1. config re-read | edit the root, reload, request again | the new root serves new connections |
| 2. the listener survives | 20 connects after the reload | zero refusals (nginx keeps the socket across the fork; lobo reuses the live fd) |
| 3. old connections never get the NEW config | a keepalive connection held across the reload | neither server answers from the new generation |
| 4a. a bad config is refused | reload an unparseable config | both keep serving the previous config |
| 4b. …and says so | the `-s reload` exit code | non-zero on both |

Five rows are NAMED DELTAS, printed with their reason:

| delta | nginx | lobo | why |
|---|---|---|---|
| **D1 transport** | `kill(pid, SIGHUP)`; the kernel authorizes (same uid), the pid file is not a secret | with a `control` directive: a unix socket where the host has one, else a loopback TCP endpoint with an optional token. With none: `kill(pid, …)` as nginx | the endpoint answers and a signal cannot (D2); there is no external RELOAD on windows; through lobo#80 the pin had no getpid/kill-by-pid (#126). The differential's rows are taken over the endpoint |
| **D2 who parses** | the CLIENT parses the config and exits 1 with the `[emerg]`; the master is never signalled | the MASTER parses and answers the verdict on the wire, naming the generation that kept serving | lobo's trigger carries a reply socket; nginx's is a signal, which cannot answer |
| **D3 narration** | the old workers drain in the dark (zero drain events in the error log) | six events per reload — `generation-draining`/`-loaded`/`-activated`/`-retired` — plus `lobo status` | docs/DRAIN.md's whole subject |
| **D4 idle keepalive at reload** | the old worker closes its IDLE keepalive connections once it finishes shutting down | the draining generation HOLDS them until they close, or `worker_shutdown_timeout` aborts them | lobo is the more forgiving of the two: a client written against nginx keeps working, a client written against lobo may not survive nginx |
| **D5 binary identity (0.1.6)** | after the executable path is replaced, forks a dead worker's replacement from the master's old image | refuses the replacement once at `[emerg]`, retires the vacant slot and keeps survivors serving; restart to restore the count | lobo execs its path, not a fork of the master. Strict startup identity prevents mixed-version workers; `upgrade` remains unimplemented. `tests/differential/binary_identity.py` measures nginx's row (a byte-appended copy), `tests/shell/binary_identity_e2e.lu` holds lobo's refusal and unchanged-path control |

Row 3 tolerates either behavior because D4 is real; it asserts the
invariant a client depends on: an already-open connection is never
served the new config.

What is NOT compared: nginx's `-s reopen` and `-s quit` semantics
are already pinned elsewhere (`tools/lobo-signal`, the drain suite);
binary upgrade (`kill -USR2`) has no lobo side to compare yet; and
nginx's windows service control has no lobo side at all.

## Windows

lobo's CI is linux; the local gauntlet runs on linux and macOS. Nothing
on this page about windows is MEASURED by lobo; it is CLAIMED from
[os.signal.platform]'s normative table and stated as such in
docs/DRAIN.md, which holds the promise lobo makes there:

> On windows, `lobo -s reload` reaches a running lobo over its `control`
> endpoint or not at all.

On unix a config with no `control` directive is reached by signal
since lobo#83 (above); on windows the runtime answers `unsupported` to
the send and `-s` says so. `upgrade` got its place
at the same time. A windows-native lobo job is out of scope
here (the release tier still refuses on windows by name at this pin,
pending upstream) and is an open decision.

## Witnesses

- `tests/shell/control_verbs.lu`: the PURE surface on all three lanes:
  the directive's two arms, the wire line, the authorization rule, the
  verb set, the verb→meaning map, and the one event builder's two
  sources.
- `tests/shell/control_e2e.lu`: the real binary with a real token file:
  reload/reopen/stop over the channel, the routing swap, listener
  survival, and the four auth cases (right secret, no secret, wrong
  secret, `ping` exempt) with a status read proving the refused verbs
  changed nothing; `upgrade` answering with its own name.
- `tools/lobo-signal`: the two doors' event blocks diffed line by line.
- `tools/lobo-control-differential`: the rows above, against the pinned
  oracle.
- `tools/lobo-shell`: `-s` keeps four words; the no-`control`
  refusal names the directive; an invented `control` verb is refused
  before any socket is touched.
- `tests/shell/control_silent_e2e.lu` (lobo#47): a desk that
  takes the line and never answers — `status`, `control ping` and
  `-s reload` each exit 1 after the 2000 ms deadline and name it.
- `tests/shell/control_prefix_e2e.lu` (lobo#54): `control
  unix:logs/c.sock;` under an absolute `-p`, the server started in its
  prefix and then from another folder; the socket lives under the
  prefix, the pid file records the configured address, and `status`,
  `-s reload` and `-s stop` answer from other folders.

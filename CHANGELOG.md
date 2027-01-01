# Changelog

## Unreleased

**An answer takes fewer instructions.** A small static answer takes about 15
percent fewer than in 0.1.10, a proxied one about 11 percent fewer (one run
on Linux x86-64: 19,773 and 16,783; 117,118 and 103,873). This counts
instructions; it says nothing about requests a second.

- With one server block, lobo reads an ordinary request head in a shorter
  way. Every other head goes to the full parser, which alone refuses
  requests (lobo#217).
- lobo works out a proxied route when the configuration loads, no longer for
  each request. Names are still looked up while the server runs (lobo#218).

For those three changes (#216–#218), no answer and no setting changes. The
functions that read a number now bound it themselves as well (lobo#216).

**Some certificates were sent with two wrong bytes.** When the base64 of a
certificate ends in a single `=`, which is so for about one in three, lobo
read its last two bytes wrong. It served such a certificate with a signature
that does not hold, so clients refused the connection, and `lobo -t` said
nothing. Every release from 0.1.0 to 0.1.10 does this. To see whether a
certificate is one of them, look at the line before each
`-----END CERTIFICATE-----`.

**An https upstream no longer makes the server grow.** For each request it
passed to an https upstream, lobo read the whole
`proxy_ssl_trusted_certificate` file again and did not give that memory back,
so the process grew by about the size of the file each time. This was measured
in 0.1.10; every release so far reads the file this way.

- lobo now reads the file at start and at a reload. **After replacing it, run
  `lobo -s reload`**: until now a new file applied to the next request.
- A reload whose file does not read or holds no certificate is refused with an
  error line that names the file, and the server goes on with what it had. A
  start with such a file says so once; the requests are answered 502, as
  before.
- Under a lobo started as root the workers' user must be able to read the
  file: a worker that cannot refuses the reload, and the answer is
  `reload incomplete`.
- Two small reads, of a few hundred bytes at most, did the same and are
  repaired with it: the token of a certificate challenge and the state of a
  stopped worker. These do not need an https upstream.

**A large configuration takes far less memory, at start and at a reload.**
What lobo takes to work out a configuration's id now grows with the size of the
file, no longer with its square, and is given back at once. The ids are the
same as before. A reload keeps one copy of the configuration where it kept
three (lobo#213). Resident memory with one worker, on Linux x86-64, release
builds just before and after this change:

| `location` blocks | | before | now |
|---:|---|---:|---:|
| 1,500 | at start | 261 MiB | 14 MiB |
| 1,500 | after three reloads | 1,042 MiB | 20 MiB |
| 3,000 | at start | 1,014 MiB | 24 MiB |
| 3,000 | after one reload | 2,043 MiB | 28 MiB |

**A reload still does not give that one copy back.** With 600 such blocks each
reload keeps 0.7 to 0.8 MiB, and more with a larger file. Only a restart frees it.

**Plaintext and HTTPS proxied responses stream in bounded memory.** Large and
binary answers pass through without holding the whole body in memory, an
HTTP/1.1 client is no longer shown a broken upstream answer as complete (an
HTTP/1.0 client already streaming an unframed answer of 16,384 bytes or more
receives `Connection: close` with no length and sees a connection close on
truncation, as HTTP/1.0 cannot frame an unknown length), and a client that
stops reading is dropped after 60 s.

- Plaintext and HTTPS (`https://`) upstream responses stream in 64 KiB chunks
  and TLS records after a 16,384-byte pre-header buffer, with a 65,536-byte
  cumulative limit across interim and final response heads.
- Proxied bodies pass raw bytes through without UTF-8 checks, so non-UTF-8
  and binary answers succeed regardless of size.
- Upstream read timeouts and connection resets end close-delimited responses
  as broken answers (`504`/`502` before headers; for HTTP/1.1 clients after
  headers, an abrupt close without a final chunk; for HTTP/1.0 clients already
  streaming a close-delimited or chunked answer of 16,384 bytes or more, the
  connection closes after the bytes already sent, with no length header).
- Close-delimited responses of 16,384 bytes or more stream chunked to HTTP/1.1
  clients so keep-alive connections stay open, and lobo emits its own `HTTP/1.1`
  status line even for `HTTP/1.0` upstreams.
- Chunked upstream responses are decoded for `HTTP/1.0` clients (honouring
  `Connection: keep-alive` when complete under 16,384 bytes), and responses to
  `HEAD`, `204`, and `304` drop any body an upstream sends.
- HTTPS upstreams skip zero-length TLS 1.3 application-data records (RFC 8446
  section 5.1) without treating them as end-of-stream, and fail an answer after
  more than 64 consecutive empty records with no payload between them.

## 0.1.10 — 2026-12-31 — on Linux, a client that disconnects early no longer ends the server; built with wolf 0.2.49

**On Linux, upgrade from every release from 0.1.1 to 0.1.9:** a client
that sends several requests on one connection and leaves without reading
could end the server. lobo#214 has the details.

The eleventh release, with one repair. **On Linux, a client that sent several
requests on one connection and left without reading the answers could end
the process that served it.** With one worker, the default, that process is
the whole server and nothing restarts it, unless lobo 0.1.5 or later was
started as root: it then keeps a master above the worker, and the master
starts another. Every release from 0.1.1 to 0.1.9 has this fault on Linux;
macOS is not affected. **Upgrade every lobo on Linux.**

The fault was in the runtime library of wolf (wolf-lang#1530), and wolf
0.2.49 repairs it. The binary is built with that version, where 0.1.9 was
built with 0.2.47. lobo's own code is 0.1.9's: no setting, message, default
or answer of its own changes.

### Upgrading from 0.1.9

1. Install 0.1.10 (below) or unpack the archive over a copy of your
   prefix. `lobo -v` must print `lobo/0.1.10`.
2. Test your configuration with the new binary:
   `lobo -t -c conf/lobo.conf`. It gives the answer that 0.1.9 gave.
3. Stop the old server and start the new one:
   `lobo -s stop -c conf/lobo.conf`, then `lobo -c conf/lobo.conf
   serve`. A reload keeps the running binary.

From 0.1.8 or earlier, read "Upgrading from 0.1.8" under 0.1.9 first: some
settings that those releases ignored now stop the start.

### Install

```sh
brew trust wolffe-lang/wolf            # macOS arm64; once, before the tap
brew tap   wolffe-lang/wolf
brew install lobo
yay -S lobo-bin                        # Arch x86-64
```

or download the archive for your host, unpack it, and run it in place:

```sh
tar -xzf lobo-0.1.10-x86_64-unknown-linux-gnu.tar.gz   # macOS: lobo-0.1.10-aarch64-apple-darwin
cd lobo-0.1.10-x86_64-unknown-linux-gnu
./lobo -v
./lobo -t -c conf/lobo.conf
./lobo -c conf/lobo.conf serve      # then: curl -i http://127.0.0.1:8080/
```

The Linux archive needs glibc 2.34 or newer. `GETTING-STARTED.md` in the
archive is the learner path.

### `lobo -v`

```
lobo version: lobo/0.1.10 (built with wolf 0.2.49, pin 3ef6edd)
```

The pins: wolf 0.2.49 (`3ef6edd`; 0.1.9: 0.2.47, `14ed91f`), lupin 0.1.63
(`2becebc`) and wolf-std `20e8dab`, both unchanged.

### What changed

**A write to a client that has gone fails, and only that connection ends.**
lobo writes a head and a body in one call. On Linux that call raised a
signal, SIGPIPE, when an earlier answer had already met a closed connection,
and the signal ended the process. A client that sent one request and left did
not do it in our tests. Since 0.1.6 lobo passes a request to an application
by the same kind of call; an application that hung up never ended the server
in our tests. `tests/serve/hung_up_e2e.lu` tries clients and applications
that hang up, with one worker and with two.

**The compiler and the runtime library in the binary are wolf 0.2.49's.**
What else wolf changed between the two is in the
[0.2.48](https://github.com/wolffe-lang/wolf-lang/releases/tag/v0.2.48) and
[0.2.49](https://github.com/wolffe-lang/wolf-lang/releases/tag/v0.2.49)
release notes.

### Still known wrong or limited

Everything listed under 0.1.9 below still holds.

## 0.1.9 — 2026-12-31 — a setting that decides what a client may get and that lobo does not carry out stops the start; every other one without effect is named in a warning; built with wolf 0.2.47

**If you run 0.1.8 or earlier with your own configuration, read lobo#209
first:** some settings were accepted and ignored, so files meant to be
hidden could be served.

The tenth release, with one repair. **lobo no longer accepts a setting
that decides what a client may get and then ignores it.** Until now
`location ~ \.php$ { fastcgi_pass ...; }` sent the source text of a script,
and `location ~ /\. { return 404; }` served the hidden files it names;
neither `lobo -t` nor the start said a word. Such a setting now stops the
start by name. Every other setting that has no effect is named in a warning.

### Upgrading from 0.1.8

**Test your configuration with the new binary before you restart:**
`lobo -t -c conf/lobo.conf`. It fails, and a start or a reload is refused,
if the file holds one of these:

- `return`, `if`, `rewrite` or `fastcgi_pass`;
- a location with a regular expression, `location ~ ...` or
  `location ~* ...`;
- a location inside another location, or one whose modifier nginx does not
  know;
- `try_files`, except `try_files $uri $uri/ =404;` in a block without
  `proxy_pass`, which is what lobo does anyway.

lobo never carried these out. Do not only delete the line: what it was
meant to hide is then still served. `GETTING-STARTED.md`, "Bringing an nginx
configuration", says what to do for each. The stock configuration holds
none of them.

A reload to such a configuration is rejected, the reply and the error log
name the setting, and the server serves on with the old one.

Then the upgrade itself:

1. Install 0.1.9 (below) or unpack the archive over a copy of your
   prefix. `lobo -v` must print `lobo/0.1.9`.
2. Test your configuration with the new binary, as above, and read its
   warnings.
3. Stop the old server and start the new one:
   `lobo -s stop -c conf/lobo.conf`, then `lobo -c conf/lobo.conf
   serve`. A reload keeps the running binary.

### Install

```sh
brew trust wolffe-lang/wolf            # macOS arm64; once, before the tap
brew tap   wolffe-lang/wolf
brew install lobo
yay -S lobo-bin                        # Arch x86-64
```

or download the archive for your host, unpack it, and run it in place:

```sh
tar -xzf lobo-0.1.9-x86_64-unknown-linux-gnu.tar.gz   # macOS: lobo-0.1.9-aarch64-apple-darwin
cd lobo-0.1.9-x86_64-unknown-linux-gnu
./lobo -v
./lobo -t -c conf/lobo.conf
./lobo -c conf/lobo.conf serve      # then: curl -i http://127.0.0.1:8080/
```

The Linux archive needs glibc 2.34 or newer. `GETTING-STARTED.md` in the
archive is the learner path.

### `lobo -v`

```
lobo version: lobo/0.1.9 (built with wolf 0.2.47, pin 14ed91f)
```

The pins are 0.1.8's: wolf 0.2.47 (`14ed91f`), lupin 0.1.63 (`2becebc`)
and wolf-std `20e8dab`.

### What changed

**A setting that decides what a client may get is refused by name.** `deny`
already was. `lobo -t` names the setting, the file and the line and exits 1;
so do a start, with one worker or many, and a reload.

**A setting that has no effect is named once.** `keepalive_timeout`,
`add_header`, `gzip` and the others that `docs/directives.md` marks
`planned` give one warning each, by `lobo -t`, at a start and at a reload,
with the first place they stand in. `add_header` is among them: a header
such as `Strict-Transport-Security` is not sent. A value that asks for what
lobo does anyway, such as `gzip off`, gives none.

**A location's modifier needs no space behind it.** `location =/x` and
`location ^~/x/` are read as nginx reads them; lobo took them for paths
that no request has.

**A rejected reload says so in the error log**, with its reason.

`docs/directives.md` marks `default_type` as implemented, which it was.

### Still known wrong or limited

Everything listed under 0.1.8 below still holds. A `server_name` with a
regular expression is still only warned of: requests for it are answered by
its listener's default server.

## 0.1.8 — 2026-12-30 — every number lobo receives is bounded before it is used; a header value that holds a carriage return is refused; a line of a chunked body ends in CRLF only; the archives carry their third-party notices; built with wolf 0.2.47

**Upgrade from any earlier release.** 0.1.8 fixes three faults in 0.1.0
to 0.1.7. One request could end a worker, malformed or by the memory it
took, and one unfinished request body could stall a worker for a minute
or longer; these meet every lobo that untrusted clients can reach. In
0.1.6 and 0.1.7 a malformed upload could hide a second request; this
meets a lobo behind a proxy that accepts such a request and passes it on
unchanged, and not one that clients reach directly or that stands behind
nginx 1.30.4. There is no configuration workaround. lobo#208 has the
details.

The ninth release. **Every number lobo reads from a client, an upstream,
the ACME directory or its configuration is now checked before it is
used**, and one that does not fit has a defined answer. **A request with
a carriage return inside a header value is answered 400**; 0.1.7 accepted
it. **A line of a chunked body ends in CRLF and in nothing else**; 0.1.7
read past a lone line feed. Each archive carries the licence texts of the
code it contains. The toolchain, the command line and the configuration
format are 0.1.7's.

### Upgrading from 0.1.7

What an operator may notice:

- A request whose header line ends CR CR LF, or holds a carriage return
  anywhere inside a value, is answered 400 on every path, and the
  connection closes. nginx 1.30.4 serves such a request, except where
  the value is a `Host` that holds nothing else.
- A chunked request body with a lone line feed or carriage return in a
  chunk extension, in a trailer line, or in place of the final CRLF is
  malformed: 400 on a proxied path, the path's usual answer elsewhere, and
  the connection closes. nginx 1.30.4 refuses the same bodies.
- Three requests that 0.1.7 served are refused, and the connection closes; a
  client sees the status named here, as from nginx:
  - 501 for a `Transfer-Encoding` that is `chunked` only after Unicode case
    folding;
  - 400 for any `Transfer-Encoding` on an HTTP/1.0 request;
  - 400 for a NUL inside a header value.
  A client that is still sending when one of these answers comes may see
  its connection reset instead, as with any 400.
- `lobo -t` refuses a size, count, time, port or upstream parameter that
  does not fit in 64 bits, in nginx's words. A time of more than
  4611686018427387903 milliseconds is refused too; nginx takes twice
  that. A server started without `-t` reads such a value as the
  directive's default. A `large_client_header_buffers` whose count and
  size fit and whose product does not is refused at the start and at a
  reload too.
- An upstream response whose status code or `Content-Length` does not
  fit is a 502, after the next upstream server has been tried.
- An answer that an upstream breaks off is a 502, to the client and in the
  access log; 0.1.7 wrote the status 599.
- An upstream's 1xx responses are not sent on; the client gets the final one.
- A POST, LOCK or PATCH to which the first server of an upstream gives no
  answer is a 502; 0.1.7 sent it to the next server.

Known and not fixed in 0.1.8. Two limits stay: a slow reader can delay
other clients (lobo#166), and large chunked uploads to a proxied path are
costly in processor time. A HEAD request through `proxy_pass` is answered
502 when the upstream's answer names a `Content-Length`, and so is a 304
that names one.

Then the upgrade itself:

1. Install 0.1.8 (below) or unpack the archive over a copy of your
   prefix. `lobo -v` must print `lobo/0.1.8`.
2. Test your configuration with the new binary: `lobo -t -c
   conf/lobo.conf`.
3. Stop the old server and start the new one, soon after the install:
   `lobo -s stop -c conf/lobo.conf`, then `lobo -c conf/lobo.conf
   serve`. A reload keeps the running binary.

### Install

```sh
brew trust wolffe-lang/wolf            # macOS arm64; once, before the tap
brew tap   wolffe-lang/wolf
brew install lobo
yay -S lobo-bin                        # Arch x86-64
```

or download the archive for your host, unpack it, and run it in place:

```sh
tar -xzf lobo-0.1.8-x86_64-unknown-linux-gnu.tar.gz   # macOS: lobo-0.1.8-aarch64-apple-darwin
cd lobo-0.1.8-x86_64-unknown-linux-gnu
./lobo -v
./lobo -t -c conf/lobo.conf
./lobo -c conf/lobo.conf serve      # then: curl -i http://127.0.0.1:8080/
```

The Linux archive needs glibc 2.34 or newer. `GETTING-STARTED.md` in the
archive is the learner path.

### `lobo -v`

```
lobo version: lobo/0.1.8 (built with wolf 0.2.47, pin 14ed91f)
```

The pins are 0.1.7's: wolf 0.2.47 (`14ed91f`), lupin 0.1.63 (`2becebc`)
and wolf-std `20e8dab`.

### Numbers and header values

**Chunk sizes are bounded the same way everywhere.** Every reader of a
chunked body now counts a chunk size's digits before it converts them: at
most 15, as before.

**A field value that holds a CR is refused with 400.** A header line that
ends CR CR LF holds one; RFC 9110 section 5.5 has a recipient refuse such a
value or replace the byte. This applies to every field, on every
path. nginx serves such a request, so `docs/PARITY.md` lists the
difference.

**A line of a chunked body ends in CRLF only.** A lone LF or CR in a chunk
extension or a trailer line, or in place of the final CRLF, is a malformed
frame (RFC 9112 sections 2.2 and 7.1). The connection closes, a proxied
path's upstream is not asked, and nothing after the body is read as a
request. Extensions with quoted strings, and trailers, are read as before.

**A chunked body has ended when its frame says so.** The bytes that end a
body can also stand inside a chunk. lobo asks its frame reader, not the last
bytes received, and a body that goes on is read beside the serving loop like
any other.

**The rest of a refused body is dropped beside the serving loop.** After a
413 or a budget 503 lobo reads on for a moment, so that the client can read
its answer: until 200 ms pass without a byte, 800 ms in all, or 16 KiB. That
is now done like any other discard, and at most half of a worker's
connections do it at once. An unfinished body sent to the metrics endpoint
inside a proxied location is discarded the same way as elsewhere.

**A transfer coding's name is ASCII.** A `Transfer-Encoding` that equals
`chunked` only after Unicode case folding is another coding, and is answered
501 (RFC 9110 section 5.6.2).

**A `Transfer-Encoding` on HTTP/1.0 is refused with 400**, and the
connection closes. RFC 9112 section 6.1 has a recipient treat such framing
as faulty; nginx answers the same.

**A field value that holds a NUL is refused with 400**, on every path, as
one that holds a CR is (RFC 9110 section 5.5); nginx answers the same.

**Memory grows with what is received, not faster.** The content of a chunked
body, an answer read from an upstream, a log line with bytes to escape, a
path with dot segments and an answer from the ACME directory are each
collected once. A proxied answer of 32 MiB is relayed whole (lobo#204).

**Requests sent ahead are read as they are answered.** While a proxied
request waits, lobo takes one read, at most 4 KiB, of what its client sends
behind it, and the rest once those requests have been answered. The answers
and their order are as before. When a client that has sent further requests
closes, lobo notices it at the end of the exchange that is running; an
upstream that sends nothing ends that after `proxy_read_timeout`.

**What a client sends ahead stays with its connection when an exchange goes
to the next server.** When the first server of an upstream closes without an
answer and the next one gives it, the requests that came meanwhile are
answered after it, whole and in order.

**An upstream's answer that breaks off is a 502**, to the client and in the
access log. The next server is not asked, as before.

**A POST, a LOCK or a PATCH is sent to one server.** When some of such a
request was sent and the server gave no answer, the client gets a 502 and
the next server of the upstream is not asked, as nginx documents for its
default. A server that refuses the connection is still followed by the next.
Every other method goes to the next server as before.

**An interim response is not relayed as the answer.** lobo passes over an
upstream's 1xx responses and relays the final one (RFC 9110 section 15.2),
as nginx does by default. An upstream that ends after a 1xx has given no
answer, and neither has one that answers 101.

**A TLS handshake message has a longest length.** The fields of a ClientHello
leave it room for 131,396 bytes (RFC 8446 section 4.1.2). A message that
announces more is answered with a decode_error alert, and the connection
closes.

**Header buffers whose product does not fit are refused by name.** The count
and the size of `large_client_header_buffers` can each fit in 64 bits when
the two multiplied do not. `lobo -t` names such a pair, a start refuses it as
`-t` does, and a reload to it is rejected.

**The largest limits serve.** lobo serves under any `client_max_body_size`
and `memory_budget` that `lobo -t` accepts, up to the largest.

**A proxied exchange that ends without a report releases its client.** The
connection is closed within about two seconds, with an `[alert]` line.

**An upstream's Content-Length or status code that does not fit in 64 bits
is a 502.** The next upstream server is tried first, as after any response
lobo cannot read.

**A status code or `Retry-After` from the ACME directory that does not fit
in 64 bits fails that attempt**, and the next is scheduled as usual.

**`lobo -t` names a number that does not fit.** A size, count, time, port or
upstream parameter of more than 64 bits, and a time of more than
4611686018427387903 milliseconds, is an invalid value. A server
started without `-t` reads it as the directive's default.

### The archives carry third-party notices

**The archive says whose code it holds.** lobo contains wolf's runtime
library, and with it Rust's standard library and the crates inside that. Each
archive now ships `THIRD-PARTY-NOTICES` with their licence texts and, on
Linux, those of the C start files. `tools/lobo-dist` refuses an archive
without it.

### The hosts, and what is still known wrong or limited

The hosts are 0.1.7's: `x86_64-unknown-linux-gnu` and
`aarch64-apple-darwin` archives; windows and linux aarch64 not built.

- A proxied response is held in memory whole before it is sent on, at a few
  times its size.
- HEAD through `proxy_pass`, a 304 with a `Content-Length`, and large chunked
  uploads, as named above.
- Everything listed under 0.1.7 below still holds: memory over long
  keep-alive runs (lobo#184), slow readers (lobo#166), a reload of files
  only root may read, control connections over `unix:` endpoints,
  `cert auto` under `user` (lobo#102), a proxied exchange's CPU cost
  (lobo#100), per-server limits, logs and metrics (lobo#82), and the
  limits follow-ups (lobo#87).

## 0.1.7 — 2026-12-22 — the Linux archive starts on glibc 2.34; a server block's own body and header limits apply to it; a refused method keeps the connection; a starting worker gets the orders it missed; built with wolf 0.2.47

The eighth release. **The Linux x86-64 archive now needs glibc 2.34 or
newer** (Ubuntu 21.10 and later), where 0.1.3 to 0.1.6 needed 2.39, and
the release refuses an archive that needs more. **A server block's
own `client_max_body_size` and `large_client_header_buffers` now apply
to the requests routed to it**; 0.1.6 read both from the first server
block only. A 405 no longer closes a keep-alive connection, and a
worker that is still starting receives the `reload`, `reopen` or
`quit` it missed. The binary is built with wolf 0.2.47. The command
line and the configuration format are 0.1.6's. The sections after
`lobo -v` describe each change.

### Upgrading from 0.1.6

**A later server block's body and header limits now apply.** A request
is held to the `client_max_body_size` and `large_client_header_buffers`
of the server block its listener and host select, inherited from
`http` where that block sets none. 0.1.6 held every request to the
first server block's values and warned at `lobo -t` that a later
block's were not applied. A site whose later server blocks set lower
limits now answers 413 for a body over the limit, and 400 for a header
field or 414 for a request line over the buffers, where 0.1.6 served
the request. `lobo -t` no longer warns about these two directives.

Other changes an operator may notice:

- A 405 on a connection that permits keep-alive leaves the connection
  open, and a request pipelined after the refused one is answered.
- `lobo -s reload`, `reopen` and `quit` sent while a worker is still
  starting now reach that worker once it listens.

Then the upgrade itself:

1. Install 0.1.7 (below) or unpack the archive over a copy of your
   prefix. `lobo -v` must print `lobo/0.1.7`.
2. Test your configuration with the new binary: `lobo -t -c
   conf/lobo.conf`.
3. Stop the old server and start the new one, soon after the install:
   `lobo -s stop -c conf/lobo.conf`, then `lobo -c conf/lobo.conf
   serve`. A reload keeps the running binary, and a master refuses to
   start a replacement worker from a changed binary on disk, asking
   for a restart in one `[emerg]` line.

### Install

```sh
brew trust wolffe-lang/wolf            # macOS arm64; once, before the tap
brew tap   wolffe-lang/wolf
brew install lobo
yay -S lobo-bin                        # Arch x86-64
```

or download the archive for your host, unpack it, and run it in place:

```sh
tar -xzf lobo-0.1.7-x86_64-unknown-linux-gnu.tar.gz   # macOS: lobo-0.1.7-aarch64-apple-darwin
cd lobo-0.1.7-x86_64-unknown-linux-gnu
./lobo -v
./lobo -t -c conf/lobo.conf
./lobo -c conf/lobo.conf serve      # then: curl -i http://127.0.0.1:8080/
```

The Linux archive needs glibc 2.34 or newer (lobo#174, below).
`GETTING-STARTED.md` in the archive is the learner path. The release
workflow's last job downloads the published archive with no
credentials on a clean runner, checks its digest, runs `lobo -v`,
serves the stock page and compares the bytes; on macOS it then starts
the archive as root and checks its one `[warn]`.

### `lobo -v`

```
lobo version: lobo/0.1.7 (built with wolf 0.2.47, pin 14ed91f)
```

`wolf-toolchain.toml` pins wolf 0.2.47 (`14ed91f`), lupin 0.1.63
(`2becebc`) and wolf-std `20e8dab` (0.1.6: wolf 0.2.42, lupin 0.1.63,
wolf-std `d58f9e1`); the release workflow builds that toolchain from
source on each host, and the archive's `BUILD` file records it.

### The Linux archive starts on glibc 2.34 (lobo#174)

The 0.1.3 to 0.1.6 Linux archives need glibc 2.39 and do not start on
older systems. The wolf runtime referred to two `pidfd` functions that
the build host's glibc 2.39 provides, and those references became a
hard requirement of the binary (wolf-lang#1243). wolf 0.2.47 removes
them.

The release now builds the Linux archive on Ubuntu 24.04, the image
the CI gauntlet builds and measures on, instead of whichever image
`ubuntu-latest` names (0.1.6's was Ubuntu 26.04). `tools/lobo-dist`
reads every program in the archive and refuses the archive when any of
them needs a glibc symbol version newer than the floor declared in
`tools/GLIBC-FLOOR`, naming the program, the version and the floor.
Every pull request runs a check that keeps that file, the README's
sentence and the build image in agreement.

Measured on this release's tree: the archive's highest need is
GLIBC_2.34, a binding requirement carried by 13 symbols
(`__libc_start_main` and the thread and `dlsym` functions glibc 2.34
moved into libc). On Ubuntu 21.10 (glibc 2.34) the archive, run as an
unprivileged user, served the stock page as one process and as a
master with two workers, each on that system's C library. On Ubuntu
21.04 (glibc 2.33) the loader refused it before it ran:
``./lobo: /lib/x86_64-linux-gnu/libc.so.6: version `GLIBC_2.34' not
found (required by ./lobo)``. Systems with an older glibc, such as
Ubuntu 20.04, Debian 11 and RHEL 8, cannot run the archive. The
published 0.1.3 to 0.1.6 archives are not replaced.

### Request limits follow the selected server block (lobo#82, part)

`client_max_body_size` and `large_client_header_buffers` are now read
per server block, as nginx reads them. The parser reads a request's
head under the limits of its listener's default server until the line
that names its host, then under the limits of the server block that
host selects. A reload freezes the new values for new connections; a
connection still draining on the old generation keeps the values it
started with.
`memory_budget`, `tcp_nodelay`, `access_log` and `metrics` are still
read from the first server block only (`lobo -t` warns when a later
block sets one), and lobo#82 stays open for those, for a
regular-expression `server_name` and for listeners added at reload.

### A refused method no longer drops the next request (lobo#146)

A 405 on a connection that permits keep-alive no longer closes it.
The server finishes reading or discarding the rejected request's body
before it handles the next request on that connection. Explicit
connection closes and malformed body framing still end the connection.

### A worker still starting receives deferred control orders (lobo#169)

If a worker's control endpoint refuses the connection, the master now
keeps one pending `reload`, `reopen` or `quit` of each kind and sends
it once the worker is reachable. A worker still starting no longer
misses `quit` and leaves the master waiting for it indefinitely. The
command reply still shows the number that acknowledged immediately.

### Testing

- The corpus runner refuses to run as root, naming why: a lobo
  started as root drops its workers to `nobody`, and they cannot write
  what a test made as root. Corpus tests keep their scratch under
  `target/`, so a failed run leaves the tree clean (`CONTRIBUTING.md`).
- The binary identity test stops its server before it reports a
  failed row (lobo#157).
- The hosted Linux proxy benchmark runs in its own network namespace,
  away from the runner's own traffic, which had turned the nightly run
  red (lobo#176).

### The hosts, and what is still known wrong or limited

The hosts are 0.1.6's: `x86_64-unknown-linux-gnu` and
`aarch64-apple-darwin` archives; windows and linux aarch64 not built.

- The Linux archive needs glibc 2.34 or newer (lobo#174), above.
- Over 150,000 keep-alive requests a serving lobo's memory rises by
  84 KiB or more, where nginx's does not (lobo#184).
- A TLS response larger than a write slice, read slowly, still
  holds the serving loop until the client reads it or the write
  deadline passes (lobo#166).
- A reload of files only root may read is still refused by
  dropped workers. The master's reply says so and `lobo -s reload`
  exits 1, but the master does not roll back its generation or pass
  the files to the workers.
- Control connections over `unix:` endpoints are not bounded: a
  running worker that hangs behind a full unix queue still holds the
  master on Linux.
- `cert auto` under `user` is unverified (lobo#102); with no `user`
  line lobo keeps root for it.
- As in 0.1.6: a proxied exchange's CPU cost at four clients and more
  (lobo#100), the rest of per-server limits, logs and metrics
  (lobo#82), and the limits follow-ups (lobo#87).

## 0.1.6 — 2026-12-09 — a TLS handshake or request, a slow request body and a silent control connection no longer hold the serving loop; a stopped worker is left alone; a control endpoint must be on loopback; built with wolf 0.2.42

The seventh release. **If a `control` directive in your configuration
names an address that is not loopback, read the first section before
you upgrade**: that configuration no longer starts. One slow client no
longer delays the others when it is slow to finish a TLS handshake or
a request on a TLS connection, sends a request body slowly, or opens a
control connection and sends nothing. A worker stopped by a signal or a
debugger is left alone, the master's TCP connections to its workers
give up after 250 ms, and a worker that ends is replaced even when
another socket holds its port. The binary is built with wolf 0.2.42.
The command line is 0.1.5's; the configuration format is 0.1.5's apart
from the `control` address check. The sections after `lobo -v`
describe each change.

### Upgrading from 0.1.5

**A `control` directive whose TCP address is not loopback is
refused**, by `lobo -t` and at start: anything but 127.0.0.0/8,
`localhost` or `[::1]`, for example `0.0.0.0:9001`. 0.1.5 bound the
address as written, although docs/CONTROL.md has always said the
endpoint is loopback only. Use a loopback address (with the token arm
on a shared host) or `unix:<path>`. The directive's other `-t` errors,
a misspelt token arm or an empty path, now refuse a start too.

Other changes an operator may notice:

- `lobo -s reload` and `lobo control reload` exit 1 when a worker
  rejects the reload or does not acknowledge it, and the reply reads
  `reload incomplete (generation M) workers=K/N: …`. 0.1.5 answered
  `reload complete` and exited 0.
- A worker killed by a signal is logged `worker-exited … reason=signal
  code=-1`, as docs/DRAIN.md's table defines it; 0.1.5 logged
  `reason=unreachable`. The log has two new lines, `worker-stopped
  worker=N by=signal` (or `by=trace`) and `worker-continued worker=N`,
  and `lobo status` shows such a worker `stopped`.
- TLS connections count against `worker_connections` and are closed
  when idle after `keepalive_timeout`, as plaintext connections are. A
  site with many TLS clients may need a larger `worker_connections`.
- `/metrics` has three new counters: `lobo_connections_refused_total`,
  `lobo_connections_evicted_total` and
  `lobo_accept_failures_total{reason="emfile|enfile|other"}`.
- A proxied request whose exchange the host cannot give sockets (out
  of descriptors) is answered 500 and closed; 0.1.5 ran it on the
  serving loop.
- A request body that stops arriving is logged 408, and one whose
  client closes mid-body 400. 0.1.5 logged them with no status.
- A control command line has 2,000 ms from the connection's accept to
  arrive. `lobo status`, `lobo control` and `lobo -s` send their line
  at once and see no change.

Then the upgrade itself:

1. Install 0.1.6 (below) or unpack the archive over a copy of your
   prefix. `lobo -v` must print `lobo/0.1.6`.
2. Test your configuration with the new binary: `lobo -t -c
   conf/lobo.conf`. This is where a non-loopback `control` address is
   reported.
3. **Stop the old server and start the new one, soon after the
   install**: `lobo -s stop -c conf/lobo.conf`, then `lobo -c
   conf/lobo.conf serve`. A reload keeps the running binary, and a
   0.1.5 master that replaces a worker before the restart starts the
   replacement from the new binary on disk (0.1.5's known issue). From
   0.1.6 on, a master refuses that replacement and asks for a restart
   in one `[emerg]` line (below).

### Install

```sh
brew trust wolffe-lang/wolf            # macOS arm64; once, before the tap
brew tap   wolffe-lang/wolf
brew install lobo
yay -S lobo-bin                        # Arch x86-64
```

or download the archive for your host, unpack it, and run it in place:

```sh
tar -xzf lobo-0.1.6-x86_64-unknown-linux-gnu.tar.gz   # macOS: lobo-0.1.6-aarch64-apple-darwin
cd lobo-0.1.6-x86_64-unknown-linux-gnu
./lobo -v
./lobo -t -c conf/lobo.conf
./lobo -c conf/lobo.conf serve      # then: curl -i http://127.0.0.1:8080/
```

The Linux archive needs glibc 2.39 or newer, as 0.1.3 to 0.1.5 did
(lobo#174). `GETTING-STARTED.md` in the archive is the learner path.
The release workflow's last job downloads the published archive with
no credentials on a clean runner, checks its digest, runs `lobo -v`,
serves the stock page and compares the bytes; on macOS it then starts
the archive as root and checks its one `[warn]`.

### `lobo -v`

```
lobo version: lobo/0.1.6 (built with wolf 0.2.42, pin 95e4053)
```

`wolf-toolchain.toml` pins wolf 0.2.42 (`95e4053`), lupin 0.1.63
(`2becebc`) and wolf-std `d58f9e1` (0.1.5: 0.2.33, 0.1.54, `cceda63`);
the release workflow builds that toolchain from source on each host,
and the archive's `BUILD` file records it.

### No worker is started once the master is stopping (lobo#165)

A worker whose end the master noticed in the same moment it handled
`stop` (or SIGTERM) was replaced by a fresh worker, which the shutdown
then killed: a needless start and a `worker-started` line in the log
after the stop. The master now starts no worker once it is stopping,
as under `quit` and as nginx's master behaves; a slot whose worker
ended is left empty for the shutdown.

### A stopped worker is left alone, and the master's dials to its workers are bounded (lobo#158)

A worker that is stopped, by a signal or under a debugger, is now left
alone, as nginx leaves one. The master no longer probes it, sends it a
verb or asks it for its status, so its connection queue never fills
from the master and it is never killed and replaced. `lobo status`
shows it `stopped`; the log says `worker-stopped worker=N by=signal`
(or `by=trace`) and, when it runs again, `worker-continued worker=N`,
and it is then sent each `reload`, `reopen` or `quit` it missed, once.
A `quit` waits for it as nginx's master waits; `stop` ends it.

Every connection the master makes to a worker now gives up after
250 ms, and the command line's connection to the master after 2000 ms.
Before, a worker whose queue was full (a stopped one, or one whose
loop was held) made the master wait on the kernel's own connect limit,
about 133 s on Linux, during which it answered no command, took no
signal and supervised no other worker; and `lobo status` against such a
master waited as long. Connections over `unix:` control endpoints are
not bounded yet (the toolchain has no bounded unix connect at this
release): a running worker that hangs behind a full unix queue still
holds the master on Linux; a stopped one does not, because it is never
contacted.

Where the master cannot read a worker's state (macOS, and any host
without a readable `/proc`), a worker that stops accepting is reported
`unreachable` and never replaced, since a debugger's stop cannot be
told from a hang there; it is replaced only when it ends. On Linux a
worker that is running and does not accept is still replaced after
three failed probes, as before.

### A TLS connection no longer holds the serving loop (lobo#142)

A TLS connection is now a row of the serving loop's table from its
accept, as a plaintext connection is. Its handshake is stepped as its
bytes arrive, and its requests are read, answered and kept alive by the
same steps as plaintext requests, through the session the row carries.
Until now each TLS connection was handshaked and served to completion,
one at a time, and every other client waited while it lasted: a client
that sent half a ClientHello, half a request head, part of a body, or
nothing at all on an idle session, held them all until a read timeout.

What follows from TLS connections being rows:

- they count against `worker_connections`, are closed when idle by
  `keepalive_timeout`, drain on a reload as plaintext connections do,
  and an idle session can be closed to make room;
- their requests are access-logged and counted, and a budget refusal on
  one is reported like any other;
- a request whose route does not use its body is answered after its
  head, and the body is discarded as it arrives, as on plaintext;
- every close the server makes sends close_notify first, including an
  idle close, a close to make room, and a shutdown.

The handshake keeps its rules, its alerts and its counters: one not
done within the read timeout (60 s) of its accept is closed and counted
as a timeout, as before. A proxied route on a TLS listener is still
answered 502, as before; the connection now closes once any body still
to come has arrived. A TLS response larger than a write slice is still
written on the loop under the write deadline, so a client reading one
slowly still holds the loop until it reads or the deadline passes. That
is the remaining case, with its own test, left failing on purpose until
it is fixed.

### A hand that dies is replaced even when another socket holds its port (lobo#155)

The master now learns that a hand ended from the hand: each supervision
pass first waits, without blocking, on the master's own children,
reaps every hand that ended, and replaces it. It decided this only by a
connect to the hand's control port, which any socket listening there
answers, so a dead hand whose port another socket held was never
replaced: its sibling, when two probes made back to back gave both
hands the same port, or any other listener. The master also no longer
gives a hand a port its table holds: a probe that answers one is held
open while the next is made. The connect stays, with its timing, for a
hand that is alive but cannot be reached.

A hand killed by a signal is now logged `worker-exited … reason=signal
code=-1`, as docs/DRAIN.md's table defines it, where it was logged
`reason=unreachable`; a hand that exits on its own is logged
`reason=exit` with its code. The set of reason values is the frozen
vocabulary and it does not change; what changes is that a kill stops
being mislabelled against the repository's own table, which is a defect
fix.

### A request whose route does not use its body is answered after its head

A file, a redirect, a 405 or an error (every route but `proxy_pass`) is
now answered as soon as the request's head has arrived, before its body,
as nginx answers it. The body is then discarded as it arrives and none
of it is kept: a fixed length is counted, a chunked body's frame is
followed. The discard is bounded by `client_max_body_size` (decided from
the head for a declared length; for a chunked body, its data, extensions
and trailers) and waits 60 s between reads, as the body read did. A
malformed chunk frame ends the connection, as nginx ends it.

An answer that closes the connection (a 405, an error) waits for the
body's end before the close, so the client can read it. On a kept
connection the next request is read once the body is over. A body that
is not UTF-8, on a route that does not use it, is now discarded like
any other. The access line is written when the request is answered.

A chunked body that is read whole (on a `proxy_pass` route, or when it
arrived with its head) now ends at its final CRLF. A body with trailer
fields was read until the read timeout, and its connection closed
unanswered. A request sent after such a body, in the same write, is now
answered; it was taken with the body and lost.

### A proxied request's body no longer holds other clients (lobo#142)

A request to a `proxy_pass` route whose body has not all arrived with
its head is now handed to its exchange, which reads the body beside the
serving loop and only then connects to the upstream, as nginx does with
`proxy_request_buffering on`. The serving loop read such a body itself,
and while it waited for the body's next bytes it served no other
request: a client sending its body slowly held every other client, up to
60 s for each pause.

The exchange reads the body under the limits the loop's read had, in the
same order: `client_max_body_size` (413), the memory budget (503, with
its `budget-exceeded` event at site `body-chunked`), a malformed chunk
frame (400), and 60 s between two reads. Nothing reaches the upstream
before the body is whole, and the upstream receives it with one
`Content-Length`, as before. The bytes after the body are the next
request's start, as before. A body read this way may split a code point
between two reads; it must still be UTF-8 once whole, else 400. A body
with a `Content-Length` is held once, as it was read, in pieces of
4 KiB, and sent behind its head in one write.

A request whose body stops arriving is now logged 408, and one whose
client closes mid-body 400, as nginx logs them. Both still close the
connection with nothing sent; they were logged with no status.

When the host refuses the exchange its sockets (out of descriptors), the
exchange is now refused instead (see the next entry), and this body is
never read.

`tools/lobo-membudget` has two rows for it. `cost, proxied uploads`
reads what one proxied upload of 64 KiB holds at its peak, 64 arriving
at once, and holds it under three times the body (on a host with /proc).
`late, proxied uploads` drives the same uploads a hundred times to warm
the server and a hundred more, and holds the high water's rise over the
second hundred under 4 MB (on a host with /proc): nothing is kept past
the warm-up. It does not gate the allocator's spread, which a correct
read shows now and then as a step; `tests/proxy/owed_read_size.lu`
holds the 4 KiB read itself, through the new `proxy.owed_pieces`. The
rig's backend (`tests/rig/rigback`) frees each exchange's work at the
exchange's end; it kept every request it read until it exited. Its
`--starts` tally now names the cpus the run may use, not the host's.

### A proxied exchange the host refuses its sockets is refused, not run on the serving loop (lobo#148)

A proxied request goes to an exchange proc of the serving loop's pool:
an idle one, or a new one on a new pair of job sockets. When the host
refused that pair (out of descriptors), the loop ran the exchange
itself. While the upstream answered, and while an owed body arrived, it
served no other connection and read no control command. It now refuses
the exchange: the client gets `500 Internal Server Error` and the
connection is closed, as the pinned nginx answers and closes when it
cannot make the upstream socket. An owed body is never read. lobo logs `[alert] the exchange's job socket pair failed (24: Too
many open files) while connecting to upstream`, and the access log
records the 500 with no upstream.

When the host refuses the loopback job listener at start, lobo still
starts, but no exchange proc can be made. Every proxied request is then
refused the same way until lobo is restarted, and the start's `[warn]`
line says so: `no loopback job listener: proxied requests will be
refused (500) when no exchange worker is idle, and none can be started,
until lobo is restarted (lobo#148)`. Before, those requests ran on the
serving loop.

### The memory gate names a master that does not start (lobo#126)

`tools/lobo-membudget`'s master row read only "the drive itself
failed" when its master never started its fourth hand, with an earlier
drive's empty stderr beside it. The start is now a named check of its
own, `[membudget-master-start]`, decided within 10 s. A master that
exited is shown with its exit code and the last lines of its log; one
that is alive without its fourth hand is shown with its state and
children. A start refused its port is retried on two new ports, as the
free-port probe's own note asks of its callers. Only a master that
started is watched for the 60 s window. `lobo-membudget --starts N` runs
the start check alone, N times, and tallies the outcomes.

### A chunked request body reaches a proxied upstream (lobo#137)

A request body sent with `Transfer-Encoding: chunked` to a `proxy_pass`
route was read, validated and then dropped: the upstream received the
request head with no body and no framing, answered it, and the client
got that answer. The decoded body is now forwarded with an exact
`Content-Length`, as nginx forwards it. A chunked body over
`client_max_body_size` is still refused with 413 and nothing reaches the
upstream, as nginx refuses it.

### A proxied request's body is framed once (lobo#138)

A request with a `Content-Length` body to a `proxy_pass` route reached
the upstream with the header twice: the client's own, forwarded as a
client header, and the one lobo builds from the body it forwards. The
values were equal and the body correct, but an upstream may refuse a
message with two `Content-Length` lines (RFC 9110 §8.6), and a strict
one answers 400. The client's header is no longer forwarded beside
lobo's, so the upstream receives one, as nginx sends it. A request
whose `Content-Length` is 0 is forwarded as before, with the client's
header.

### A control connection no longer delays clients (lobo#72)

The server now reads a control command line beside its serving loop, in
a single process and in a master alike: the loop reads the line only
when its bytes have arrived, and serves its clients meanwhile. The whole
line, up to its newline, the peer's close or 4,096 bytes, has 2,000 ms
from the connection's accept. When that time is spent, what arrived is
dispatched (an incomplete verb is answered `unknown verb`) and the
connection is closed. Orders are read one at a time, as before. Clients
that send their line at once, as `lobo status`, `lobo control` and
`lobo -s` do, see no change.

### The control endpoint is loopback only, as documented

A `control` directive whose TCP address is not a loopback address,
anything but 127.0.0.0/8, `localhost` or `[::1]` (for example
`0.0.0.0:9001`), is now refused by name, by `lobo -t` and at start. **A
configuration that binds the control endpoint to a public address no
longer starts.** docs/CONTROL.md has always said the endpoint binds a
loopback address only, but the address was used as written. Use a
loopback address, with the token arm on a shared host, or `unix:<path>`.
The `control` directive's other `-t` errors (a misspelt token arm, an
empty path) now refuse a start too.

### Proxied-throughput instrument calibration

Every timed drive now gets a fresh loopback backend process and port.
The previous shared destination could make an unchanged reference fail
against itself: restarting the backend on the same port retained the
alternation, while a fresh port removed it. The gate now requires a
same-binary reference-self control before judging the candidate, refusing
an unsound instrument by name. Five alternating pairs and the 0.900 bar
are unchanged; calibration is never advisory (on a hosted runner, see
the next entry). The existing CI candidate-ratio reporting policy and
macOS short sample stay unchanged. Pairings also wait for observed
namespace TIME_WAIT to drain,
recording both counts and elapsed time with a 120-second bound; timeout
or saturation refuses the pairing by name, never as a candidate ratio.
Both binary SHA-256s are printed. Only identical digests receive symmetric
judgment; different digests retain the one-sided 0.900 rule. No network
setting changes. This repairs the instrument, not the server's throughput.

A drive now also waits, bounded and recorded the same way, when the
namespace's TIME_WAIT count plus one drive's measured increment would
pass 0.75 of the kernel-reported capacity. A hosted runner's namespace
holds 65,536 entries, and with settles only between pairings five drives
saturated the reference-self pairing there. The wait runs before the
drive's backend starts, never inside a warm-up or a timed window. A
timeout, saturation, or one drive larger than the fraction refuses by
name. Larger namespaces and macOS, which reports no capacity, run as
before.

### A hosted runner's calibration noise no longer stops the gauntlet (lobo#134)

On a hosted runner (`GITHUB_ACTIONS=true`), a reference-self calibration
outside its bar is now reported, and the gauntlet goes on to its later
steps. The runner's own noise can put one binary outside the bar against
itself, and did on about one macOS run in ten. Before, such a run stopped
the gauntlet at the throughput step, although nothing about lobo had been
measured. The row reads `REPORTED — [reference-self] … outside it`, then
`NOT JUDGED`. The candidate is neither measured nor judged on that run.
On a dedicated machine a refused calibration is fatal, as before, and a
failure to collect it is fatal everywhere. The bar, the pairs and the
request counts are unchanged.

### Shared-listener admission and connection metrics

A full worker with no idle connection to evict now leaves inherited
shared client listeners out of its wait for 20 ms before taking and
refusing a connection. This gives a sibling with room a chance to
accept it. Control, signals and established connections remain
serviceable. When all workers are full, queued refusals share one pause;
the expired permit carries across bounded bursts and every ready listener
until an immediate probe finds the eligible queues empty. Descriptor
backoff takes precedence. Single serving workers, including one-hand
masters, and `reuseport` admission are unchanged.

`/metrics` adds per-process `lobo_connections_refused_total`,
`lobo_connections_evicted_total` and
`lobo_accept_failures_total{reason="emfile|enfile|other"}`. Failed
recovery accepts count too; accept-race timeouts do not. The existing
`lobo_worker_id` identifies the worker whose counters were scraped.
Descriptor reasons are attributed by an immediate descriptor probe;
`other` means exhaustion could not be attributed. These counters survive
reloads and reset on process restart.

### Incomplete worker reloads (lobo#101, partial)

A master whose workers reject or do not acknowledge a reload now replies
`reload incomplete (generation M) workers=K/N: …` instead of claiming
`reload complete`. With a control endpoint, `lobo -s reload` and `lobo
control reload` exit 1 for this reply. Full acknowledgement remains exit
0. This does not roll back the master's accepted generation or transfer
root-only configuration and keys to dropped workers; that part of #101
remains open. Use `lobo status` to inspect individual worker generations.

The root-container regression checks full success, a root-only config
rejected by both dropped workers, continued old-generation serving and
restored-readability acknowledgements. The fixture explicitly supplies
root's supplementary group instead of depending on the container engine's
default; no identity assertion is weakened.

### Worker replacement after a binary install (lobo#110)

The mixed-version worker window listed under 0.1.5's known issues is
fixed in 0.1.6. A master records its executable's device, inode, size
and modification time at startup. Before replacing a worker it checks
that path again. If the identity changed (including an identical copy
at a new inode), or the path cannot be read, it refuses that replacement
with one `[emerg]` line naming the startup and current identities and
asking for a restart. Surviving workers keep serving; the vacant slot
is not retried. Stop the old master and start the installed binary to
restore the configured worker count. `control upgrade` is still not
implemented; a reload does not adopt the installed executable.

nginx instead forks replacement workers from the master's old image;
this is a named delta, not a binary-upgrade implementation. See
`docs/WORKERS.md` and the `binary identity` row in `docs/PARITY.md`.


### Proxied regression witnesses and CPU-counted memory census

Proxied serving keeps the existing persistent exchange pool. No new
throughput recovery is claimed: the single-client gap remains lobo#100.
A relative regression test now compares the head with pre-#81 source,
built at the same toolchain on the same machine, using five alternating
`ab -k -c 32` pairs; CI reports the ratio on both runners rather than gating it, following
its observed 0.826–0.910 runner spread. The original four-CPU calibration
read 1.061×; the 0.9× local bar is unchanged. The mandatory instrument
calibration described above now precedes candidate judgment. The macOS
CI leg retains its bounded shorter sample without gating the candidate
ratio: the long sample exhausted local TCP
address allocation. Raw failures and keep-alive counts are now retained;
transport and application errors are not accepted as measurements.

The memory witness reports schedulable CPUs and Linux RSS/thread/page-
table snapshots. `lobo-membudget --proxy-census` runs its original proxy
fixture alone; `LOBO_MEMBUDGET_PROXY_REQUESTS` permits the same drive
through 60,000 requests. The 512 KiB RSS-growth bound is unchanged, and
is witnessed at 4, 8 and 16 CPUs. A new end-to-end test carries 128 large
POSTs and responses through the job pool on one keepalive connection.
See `docs/PROFILE.md`, `docs/BUDGET.md` and the lobo#113 note for the measured
ceiling, the older pre-pool memory regression and the rejected candidates.

### The hosts, and what is still known wrong or limited

The hosts are 0.1.5's: `x86_64-unknown-linux-gnu` and
`aarch64-apple-darwin` archives; windows and linux aarch64 not built.

- The Linux archive needs glibc 2.39 or newer (lobo#174), above.
- A TLS response larger than a write slice, read slowly, still
  holds the serving loop until the client reads it or the write
  deadline passes (lobo#166).
- A reload of files only root may read is still refused by
  dropped workers. The master's reply now says so and `lobo -s reload`
  exits 1, but the master does not roll back its generation or pass
  the files to the workers.
- Control connections over `unix:` endpoints are not bounded: a
  running worker that hangs behind a full unix queue still holds the
  master on Linux.
- A verb sent to the workers while one is starting is lost to that
  worker, and a lost `quit` leaves the master waiting (lobo#169).
- A refused method is answered with a close, so a request
  pipelined after it is lost (lobo#146).
- `cert auto` under `user` is unverified (lobo#102); with no `user`
  line lobo keeps root for it.
- As in 0.1.5: a proxied exchange's CPU cost at four clients and more
  (lobo#100), per-server limits, logs and metrics (lobo#82), and the
  limits follow-ups (lobo#87).


## 0.1.5 — 2026-10-21 — as root with no `user` line the workers run as nginx's default user; `user` drops privilege; a proxied request holds only itself and ends when its client closes; built with wolf 0.2.33

The sixth release. **If you run lobo as root, read the first section
before you upgrade**: with no `user` line its workers no longer run as
root. A silent upstream no longer holds a serving process, a proxied
exchange ends when its client goes away, pipelined requests are
answered at once, `$request_time` is the request's own, and the binary
is built with wolf 0.2.33. The command line and the configuration
format are 0.1.4's; `user` is newly accepted as root. The lane entries
below have each change's numbers.

### Upgrading from 0.1.4

**As root with no `user` line, the workers are no longer root. Check
this before you upgrade a root deployment.** 0.1.0 to 0.1.4 refused a
`user` line as root, so every root deployment of a release has none and
ran one root process. nginx, as root with no `user` line, runs its
workers as its default user, `nobody nobody`; from 0.1.5 lobo does the
same (lobo#103, the default ruled "match nginx"): the process that ran
`lobo serve` is a master that keeps root (it binds port 80 and 443 as
before), and its workers — one with `worker_processes 1` — run as the
account named `nobody` (uid 65534 on Debian, Ubuntu and Arch) and the
group named `nobody`, else `nogroup` (Debian and Ubuntu), the same ids
nginx's workers take on the same host. What that changes:

- a file only root may read is no longer served: `403`, as nginx;
- the log files the configuration names become the workers' user's
  (the owner; the group stays), as nginx's do after a reopen;
- **a reload whose configuration or key only root may read is refused
  by every worker**, which keeps serving the configuration it had,
  while the master answers `reload complete … workers=0/N` (lobo#101,
  open). nginx's master reads them as root. Give such files to the
  workers' group, or keep root (below), until lobo#101 is fixed.

Where lobo keeps root, and says so in one `[warn]` at start: with no
account named `nobody` (nginx refuses to start there), with `cert auto`
(the worker that renews writes lobo's certificate store, which has not
been verified under a dropped user: lobo#102), and on macOS (the drop
is linux's). **To keep 0.1.4's posture, say `user root;`**:
the workers then stay root, as nginx's do. To choose the user, say
`user <name> [<group>];`, which 0.1.5 honours as nginx does.

Four smaller changes an operator may notice:

- A proxied request now counts **two** connections against
  `worker_connections` while its upstream exchange is out (nginx's
  count): at `worker_connections 16` with one `listen`, seven are held
  and the eighth is closed with nginx's `[alert]`.
- Proxied requests a second **with one client at a time** are below
  0.1.4's — 0.77x and 0.96x in two shapes on a quiet 16-cpu Linux host, the two
  released binaries side by side (lobo#109; lobo#107 read 0.82x and 0.96x
  against 0.1.4's tree, 0.62x and 0.88x under load; lobo#98's first shape
  was half) — and above it with many clients at once (1.06x at 32,
  nginx's own number): each exchange
  runs in a proc beside the serving loop, the price of a silent upstream
  no longer holding the process (lobo#100).
- `$request_time` is the request's own time (lobo#105): through
  0.1.4 a request on a keepalive connection that had been idle logged
  up to 0.25 s more than it took (0.250 for a static GET nginx logs
  0.000). A log pipeline that alarmed on those numbers will see them
  drop.
- A `SIGSEGV` another process sends ends lobo at the first, as the
  host's default does (nginx's too); 0.1.4 lived through the first.

Then the upgrade itself:

1. Install 0.1.5 (below) or unpack the archive over a copy of your
   prefix. `lobo -v` must print `lobo/0.1.5`.
2. Test your configuration with the new binary: `lobo -t -c
   conf/lobo.conf`. No directive was removed or renamed. Every
   configuration 0.1.4 shipped or tested (45: the stock file, the
   config corpus, the reel, the whole configurations in its documents)
   loads the same on 0.1.5, with the same text, run as a user. Run as
   root, a `user` line 0.1.4 refused (`cannot drop privileges`) loads
   on 0.1.5 when its account exists, and names it nginx's way when it
   does not (`getpwnam("nginx") failed`).
3. **Stop the old server and start the new one, soon after the
   install**: `lobo -s stop -c conf/lobo.conf`, then `lobo -c
   conf/lobo.conf serve`. A reload is not enough: `-s reload` with the
   new binary is answered by the running 0.1.4, which re-reads the
   configuration and keeps its own binary; `lobo control upgrade` is
   still not implemented (exit 1).

Measured on linux x86-64 with 0.1.4's published binary and the release
workflow's 0.1.5 binary, in a container (as root where root is named),
the stock configuration, the new binary renamed over the old one as a
package manager does, a client asking every 20 ms:

- `-s reload` from the new binary answered `reload complete
  (generation 2)` (with two workers, `workers=2/2`), and every answer
  after it still said `Server: lobo/0.1.4`. The stop and the start,
  issued one after the other: 0 or 1 of the client's requests refused,
  and the first 0.1.5 answer within 20 ms of the start, with one
  worker and with two.
- **A download in flight at `-s stop` ends early**: a client reading a
  24 MiB file slowly got 2.6 MB of it, then end-of-stream.
- **Until the restart, a worker the 0.1.4 master replaces is the new
  binary**: the master starts a worker from the file on disk. With
  `worker_processes 2`, a worker put down by its pid came back 1 to
  4 s later as 0.1.5 beside a 0.1.4 sibling, and served (7 and 42 of
  60 requests made right after, in two runs). **As root with no `user`
  line that replacement runs as `nobody` while its sibling stays
  root**: a
  file only root may read answered 200 or 403 by which worker took
  the connection, and the replacement's access-log lines were dropped
  (the 0.1.4 master never gave the log files to `nobody`). Restart
  right after the install.
- As root with no `user` line, 0.1.4 is one process (`Uid: 0 0 0 0`)
  and a 0600 root file answers 200; after the restart 0.1.5 is a master
  (`Uid: 0 0 0 0`) and one worker (`Uid: 65534 65534 65534 65534`,
  `Gid: 65534 …`), the same file answers **403** — as the pinned nginx
  1.30.4 answered it in the same container, as root with no `user`
  line — and the log files are `nobody`'s. With `user root;` the
  worker is root and the file 200. A reload whose configuration was
  then made 0600 was answered `reload complete (generation 2)
  workers=0/1` (lobo#101).
- The `[warn]`s: as root with no `user` line, `cert auto` keeps one
  root process and says why (lobo#102); with no account named
  `nobody`, one root process and its line; on macOS the release
  workflow started the archive as root: one root process, no workers,
  the one `[warn]`.

### Install

```sh
brew install wolffe-lang/wolf/lobo     # macOS arm64
yay -S lobo-bin                        # Arch x86-64
```

or download the archive for your host, unpack it, and run it in place:

```sh
tar -xzf lobo-0.1.5-x86_64-unknown-linux-gnu.tar.gz   # macOS: lobo-0.1.5-aarch64-apple-darwin
cd lobo-0.1.5-x86_64-unknown-linux-gnu
./lobo -v
./lobo -t -c conf/lobo.conf
./lobo -c conf/lobo.conf serve      # then: curl -i http://127.0.0.1:8080/
```

`GETTING-STARTED.md` in the archive is the learner path. The release
workflow's last job downloads the published archive with no
credentials on a clean runner, checks its digest, runs `lobo -v`,
serves the stock page and compares the bytes; on macOS it then starts
the archive as root and checks the one `[warn]` above.

### `lobo -v`

```
lobo version: lobo/0.1.5 (built with wolf 0.2.33, pin 85dab5d)
```

`wolf-toolchain.toml` pins wolf 0.2.33 (`85dab5d`), lupin 0.1.54
(`0e536e8`) and wolf-std `cceda63`; the release workflow builds that
toolchain from source on each host, and the archive's `BUILD` file
records it.

### What changed since 0.1.4

- **Root with no `user` line drops to nginx's default**. Above.
  The ids are resolved as the pinned nginx 1.30.4 was measured to
  resolve them, as root in containers: the account named `nobody`; the
  group named `nobody`, else `nogroup` (nginx's default group is its
  build's: arch's `nobody`, ubuntu's `nogroup`); that gid and every
  group listing `nobody`. Through 0.1.4 lobo kept one root process and,
  from lobo#98, warned.
- **`user` drops privilege, as nginx** (lobo#96). Through 0.1.4
  root with a `user` line refused to start. Now the master keeps root
  and each worker becomes the user before it serves (`user lw lwx;`:
  `Uid: 1500 ×4`, `Gid: 1600 ×4`, `Groups: 1600`, nginx's worker
  lines), with the group named like the user when none is given and
  every group listing the user; an unknown account is `getpwnam("x")
  failed` at `-t`, start and reload; not root, nginx's `[warn]`.
- **A proxied request holds only itself** (lobo#81). Through
  0.1.4 a silent upstream held the whole serving process for
  `proxy_read_timeout`: no other client was answered and `-s stop` was
  not obeyed. Now each exchange runs beside the loop: every other
  client is served (179,588 answered and none missed in 10 s beside
  one silent upstream, lobo#98) and `-s stop` ends the process at once.
  A drain past `worker_shutdown_timeout` ends an exchange that still
  waits — the upstream connection closed, the client's closed with
  nothing written — as nginx does (lobo#107; nginx logs it `000 0`, lobo
  does not log it).
- **Proxied throughput: lobo#98's halving undone where it can be** (lobo#107,
  lobo#100). lobo#98's exchange made a job socket and a proc for every
  proxied request (44.6 system calls a request against the inline
  exchange's 9.25); the serving loop now keeps a pool of exchange procs,
  each on its own job socket, across exchanges (24.7 calls; a proc idle
  five seconds leaves). On a quiet 16-cpu Linux host, against the tree before
  0.82x and 0.96x with one client in turn (lobo#98's shape: 0.51x,
  0.79x), 1.06x with 32 clients (nginx's own number); under load 0.62x
  and 0.88x. What is left with one client is the cost of an exchange
  beside the loop — two thread wakes a request, and the runtime's
  compensation for each wait — measured, with its cause, in
  lobo#107.
- **A client that closes ends its exchange** (lobo#103, lobo#99; lobo#107,
  lobo#104). nginx drops a proxied exchange the moment its client
  closes or half-closes (`proxy_ignore_client_abort off`): the upstream
  connection closed at once, the request logged `499` with no upstream
  status. lobo does the same now, while it waits for the head and while
  the body comes — for an `https` upstream too since lobo#107, from the
  wait for the server's first flight on.
- **A request pipelined while a proxied one waits is answered** (lobo#107,
  lobo#104), right after the proxied reply and with the connection
  kept, as nginx; lobo#103's exchange closed the connection instead.
- **Pipelined requests are answered at once**. Through 0.1.4
  each request after the first in one segment waited out the serving
  loop's 250 ms wait before it was answered: three pipelined GETs took
  500 ms. Now 0.1 ms, as nginx.
- **A failed start leaves nothing; a stale control socket is taken
  over** (lobo#94). A start that fails after binding its `unix:`
  control socket removes what it made, and a lobo ended by `kill -9`
  restarts (the socket nobody answers on is removed with one
  `[warn]`); a live lobo's socket is never touched.
- **A start with too few descriptors for the runtime is refused in one
  line** (lobo#92): `wolf: the runtime could not make its
  readiness set …; the program did not start`, exit 71, nothing left
  behind. The startup park 0.1.4 used for lobo#90 is retired: the
  runtime makes its readiness set before `main`.
- **Built with wolf 0.2.33** (lobo#93: 0.2.32; lobo#103: 0.2.33), lupin
  0.1.54, wolf-std `cceda63` (0.1.4: 0.2.29, 0.1.52, `9e5bd6b`).

### Against nginx

`docs/PARITY.md` defines the comparison: nginx ÷ lobo on one machine,
32 concurrent clients, the median of five interleaved pairs; 1.10 or
under is parity, and under 1.00 lobo answered more requests than
nginx. The release row, at four workers on a GitHub hosted runner
(4 vcpus), linux x86-64, nginx 1.30.4, the 0.1.5 tree built with wolf
0.2.33 beside the `v0.1.4` tag built with its own wolf 0.2.29 (lobo#109,
run 39656019826, VALID):

| shape | nginx ÷ 0.1.5 | nginx ÷ 0.1.4 | 0.1.5 ÷ 0.1.4 |
|---|---|---|---|
| connection-per-request | **1.032x** [1.010, 1.048] | 1.039x | 1.003x [0.992, 1.017] |
| keepalive | **0.933x** [0.928, 0.952] | 0.937x | 1.002x [0.991, 1.007] |

Both shapes are inside the bar, and 0.1.5 serves static files as 0.1.4
did. Proxied requests are not in the bar; on the 16-cpu Linux host, the two released
binaries and the pinned nginx in turn, five rounds: one client
in turn 0.77x and 0.96x of 0.1.4's requests a second, 32 clients 1.06x;
nginx as the proxy 1.01x of 0.1.4's with one client and 1.06x with 32. Resident memory of one
process after 400,000 keepalive requests: 4,664–4,740 kB against
0.1.4's 4,588–4,636 kB, neither growing.

### The hosts, and what is still known wrong or limited

The hosts are 0.1.4's: `x86_64-unknown-linux-gnu` and
`aarch64-apple-darwin` archives; windows and linux aarch64 not built.

- **A reload of files only root may read** is refused by dropped
  workers, and the master's reply says `complete` (lobo#101).
- **A worker replaced between an install and the restart** is the new
  binary on disk beside the old binary's workers (above); there is no
  binary-swap verb (`lobo control upgrade`).
- **`cert auto` under `user`** is unverified (lobo#102); with no `user`
  line lobo keeps root for it.
- **A client that closes behind an `https` upstream** is seen at every
  wait lobo makes, but not inside a read of the TLS client's that meets
  a post-handshake message (a NewSessionTicket, which an OpenSSL server
  sends after every handshake) and waits for the next record: there the
  exchange lasts until the upstream answers or `proxy_read_timeout`.
- **Per-server limits, logs and metrics** (lobo#82) and the **limits
  follow-ups** (lobo#87), as 0.1.4.
- **A proxied exchange's memory**: each exchange's allocations live in
  a region of their own because a proc's allocations outside one
  are kept by the runtime (wolf-lang#804).
- An idle lobo makes about 2,100 system calls a second across a master
  and four workers (wolf-lang#710); `memory_budget` keeps a word for
  each finished response proc (wolf-lang#671); lobo#72 and lobo#68 as
  0.1.4.

## 0.1.4 — 2026-10-14 — a process at its descriptor limit no longer ends; a master with no `control` directive hears its signals; `worker_connections` is applied; built with wolf 0.2.29

The fifth release, and a security release: read the first section and
upgrade. Two faults that a client or an operator could trip are fixed,
`worker_connections` is now enforced (an operator must check this),
every `server` block is served, and the binary is built with wolf
0.2.29. The command line and the configuration format are 0.1.3's.

### Security

Two faults are fixed; both reach a default build. The affected
versions below were measured by running the released binaries, not
read from the code.

**A process at its descriptor limit could be ended by a client.**
A lobo process that reached its open-file-descriptor limit and then
had to start streaming a large download for the first time ended:
wolf's runtime builds its readiness set at the first task it parks,
and with no descriptor to spare that build aborts the process. A
client that drives a process to its descriptor limit — opening
connections, or holding slow downloads — and then asks for a download
could end it, without authenticating. With `worker_processes 1` the
server stops; with more, the master starts a replacement and that
worker's other connections are dropped. Running the released linux
binaries, **0.1.2 and 0.1.3 end this way; 0.1.1 and 0.1.0 do not**
(they write a body inside the serving loop and never park a download,
so the readiness set is built at startup). 0.1.4 builds the readiness
set once at startup, logs `[crit] accept() failed` or `[crit] open()
… failed` at its limit, keeps serving and recovers when descriptors
return. **What to do:** upgrade to 0.1.4; a reload is not enough, the
process must be replaced. Setting a generous `worker_rlimit_nofile`-
equivalent limit (`ulimit -n`, systemd `LimitNOFILE=`) before the
process can reach it reduces the exposure on 0.1.2/0.1.3 but does not
remove it.

**A master with `worker_processes` above 1 and no `control` directive
spun a cpu and ignored HUP and TERM.** Such a master waited on an
empty descriptor set, so it used most of a core while idle and never
noticed its signal pipe: `kill -HUP` did not reload it and `kill
-TERM` did not stop it (it had to be killed with `-KILL`, and its
workers by hand). Running the released linux binaries, **0.1.3, 0.1.2
and 0.1.1 behave this way; 0.1.0 spins idle in the same configuration
but still answers both signals.** A `control` directive avoids it
entirely on every version (the stock `conf/lobo.conf` has one, so a
site that kept it is unaffected). 0.1.4's master waits on its signal
pipe with or without a `control` endpoint: it is idle-quiet and
answers HUP and TERM. **What to do:** if you run `worker_processes`
above 1 with no `control` directive, upgrade to 0.1.4, or add a
`control` directive; `-s stop`/`-s reload` by signal still work on
0.1.4 with no `control` directive.

The public security issues are filed after the release.

### Upgrading from 0.1.3

**`worker_connections` is now applied. Check it before you upgrade a
busy site.** Through 0.1.3 the directive was parsed and ignored, so a
process answered as many connections as its descriptors allowed. From
0.1.4 a process holds at most `worker_connections` connections,
counting its listening sockets and one more, as nginx counts them:
the default 512 is about 510 clients a process with one `listen`
(`worker_processes 4` serves four times that). The stock
`conf/lobo.conf` sets `worker_connections 1024` and always has, so a
site that started from it has about 1,022 a process. **A site that
served more connections a process than its `worker_connections` value
allows must raise the value**, or lobo will start closing idle
connections to make room (`[warn] … worker_connections are not enough,
reusing connections`) and, with none idle, accept-and-close new ones
(`[alert] … worker_connections are not enough`), as nginx does.

Two smaller changes an operator may notice:

- `-t` and the start now refuse a `worker_connections` that nginx
  refuses, in nginx's words: a non-number (`invalid number "x"`), a
  duplicate (`"worker_connections" directive is duplicate`), and a
  value smaller than the listening sockets need (`N
  worker_connections are not enough for L listening sockets`). 0.1.3
  accepted `0`, `x` and `1k`. A reload carrying such a value is
  rejected and the running generation kept.
- A request whose file cannot be opened because the process is out of
  descriptors is now answered `500` (it was `404`), logged `[crit]
  open() "<path>" failed (24: Too many open files)`.

Then the upgrade itself:

1. Install 0.1.4 (below) or unpack the archive over a copy of your
   prefix. `lobo -v` must print `lobo/0.1.4`.
2. Test your configuration with the new binary: `lobo -t -c
   conf/lobo.conf`. No directive was removed or renamed, and every
   configuration tried loads the same on both versions, except where
   0.1.4 now refuses a `worker_connections` value 0.1.3 accepted
   (above).
3. Stop the old server and start the new one: `lobo -s stop -c
   conf/lobo.conf`, then `lobo -c conf/lobo.conf serve`. A reload is
   not enough: `-s reload` re-reads the configuration in the running
   master and keeps the running binary. lobo has no binary-swap verb
   (`lobo control upgrade` says it is not implemented and exits 1).

Measured on linux x86-64 with 0.1.3's published binary and the
release workflow's 0.1.4 binary, the stock configuration, and the
start issued as soon as the stop returned, a client asking every
20 ms: the listener is closed between the two commands, so a slower
start is a longer gap in which connections are refused. What a request
in flight sees at the stop was not measured.

Every configuration 0.1.3 shipped or tested that loaded on 0.1.3
loaded the same on 0.1.4 except any whose `worker_connections` 0.1.4
refuses (above); those gave the same refusal nginx gives.

### Install

```sh
brew install wolffe-lang/wolf/lobo     # macOS arm64
yay -S lobo-bin                        # Arch x86-64
```

or download the archive for your host, unpack it, and run it in place:

```sh
tar -xzf lobo-0.1.4-x86_64-unknown-linux-gnu.tar.gz   # macOS: lobo-0.1.4-aarch64-apple-darwin
cd lobo-0.1.4-x86_64-unknown-linux-gnu
./lobo -v
./lobo -t -c conf/lobo.conf
./lobo -c conf/lobo.conf serve      # then: curl -i http://127.0.0.1:8080/
```

`GETTING-STARTED.md` in the archive is the learner path. The release
workflow's last job downloads the published archive with no
credentials on a clean runner, checks its digest, runs `lobo -v`,
serves the stock page and compares the bytes.

### `lobo -v`

```
lobo version: lobo/0.1.4 (built with wolf 0.2.29, pin 6ffe7c6)
```

`wolf-toolchain.toml` pins wolf 0.2.29 (`6ffe7c6`), lupin 0.1.52
(`025428b`) and wolf-std `9e5bd6b`; the release workflow builds that
toolchain from source on each host, and the archive's `BUILD` file
records it.

### What changed since 0.1.3

- **A process at its descriptor limit keeps serving and no longer
  ends** (lobo#84/#87). See Security above. The readiness set is
  built once at startup. Out of descriptors, lobo does what nginx
  does: a failed accept logs `[crit] accept() failed (24: Too many
  open files)` and the process sits out half a second (so the line
  comes about twice a second however many clients wait, with no cpu
  spin), the waiting connections sit in the kernel's queue (linux) and
  are served when descriptors return; a request whose file cannot be
  opened is answered 500; the control endpoint still answers (`lobo
  status`, `-s reload`, `-s stop`), because two descriptors are held
  in reserve. `tests/shell/control_exhausted_e2e.lu` and
  `tests/serve/worker_connections_e2e.lu` hold this against a live
  lobo, red at 0.1.3.
- **`worker_connections` is applied** (lobo#84). See Upgrading
  above: default 512, nginx's rule to the connection (closing idle
  ones least-recently-used first, an eighth at a time, with nginx's
  `[warn]`; accepting and closing with nginx's `[alert]` when none is
  idle), fitted on sixteen runs of the pinned nginx and checked
  against a live lobo. `worker_rlimit_nofile` stays refused by name
  (wolf cannot set a resource limit); its reason line says where to
  set the limit.
- **A master with no `control` directive hears its signals** (lobo#83,
  lobo#85). See Security above. The master waits on its signal pipe
  whether or not a `control` endpoint is configured: idle-quiet, and
  `kill -HUP`/`-TERM` reach it and fan out to its workers.
- **`-s` reaches a lobo with no `control` directive, by signal**.
  `lobo -s stop|quit|reload|reopen` sends the verb's signal to
  the pid in the pid file, as nginx's does, and exits 0; 0.1.3 refused
  and exited 1. A stale pid and a pid file with no pid are nginx's two
  diagnostics. `SIGUSR1` reopens the logs. With a `control` directive
  the endpoint is still used; `status` and `control <verb>` need it.
- **No ceiling on downloads parked on slow clients** (lobo#83; wolf's
  wolf-lang#716, wolf-lang#713). Built with wolf 0.2.24 to 0.2.28 (lobo 0.1.2
  and 0.1.3) a process streamed at most `4·max(cpus, 2) - 1` downloads
  beside the loop (15 on 4 cpus); the next got its head and its body
  waited. Built with wolf 0.2.29 the runtime grows its pool a worker
  per parked task, so what bounds a process is descriptors, threads
  and memory (about two descriptors, two threads and 150 KB a parked
  download). 900 were served in one process.
- **Every `server` block is served**. Through 0.1.3 lobo
  bound the first plaintext and the first TLS `listen` of the whole
  configuration and routed every request in the first server. Now
  every distinct `listen` of every server binds, and a request is
  routed in the server nginx would choose (the address it arrived on,
  then exact / leading-wildcard / trailing-wildcard `server_name`,
  then that address's `default_server`, else the first server there).
  Still read from the first server only, each warned at `-t`:
  `client_max_body_size`, `large_client_header_buffers`,
  `memory_budget`, `tcp_nodelay`, `access_log`, `metrics` (lobo#82); a
  regex `server_name` never matches; a reload opens no new address.
- **A replaced worker starts at its master's generation** (lobo#80).
  0.1.3 brought a replacement back at generation 1.
- **The master's memory is flat**. Four idle workers over
  five minutes grew about 260 KB a minute through 0.1.3; 0 now.
- **The pid file holds the pid** (wolf-lang#126):
  `<pid>\n`, so `kill -HUP "$(cat logs/lobo.pid)"` works. 0.1.3's
  file held only the control endpoint. 0.1.4 reads both its own and
  0.1.3's file.
- **Built with wolf 0.2.29** (lobo#80, lobo#83; 0.1.3 was built with
  0.2.27). lupin 0.1.52; wolf-std moves `14f0ab2` → `9e5bd6b` for
  `std.signal`.

### Against nginx

`docs/PARITY.md` defines the comparison: nginx ÷ lobo on one machine,
32 concurrent clients, the median of five interleaved pairs; 1.10 or
under is parity, and under 1.00 lobo answered more requests than
nginx. The rows below are at four workers, linux x86-64, nginx 1.30.4,
built with wolf 0.2.29:

| measured | connection-per-request | keepalive |
|---|---|---|
| a GitHub hosted runner, 4 vcpus (lobo#88, the release tree against 0.1.3's, run 38503723305) | **1.034x** | **0.920x** |
| a GitHub hosted runner, 4 vcpus (run 38495258325) | **1.048x** | **0.938x** |
| a GitHub hosted runner, 4 vcpus (run 38352428270) | **1.016x** | **0.916x** |
| the 16-cpu Linux host, 4 of 16 cpus under taskset | 1.019x | 1.002x |

Every runner row is inside the bar and on keepalive lobo answers more
requests than nginx. On the release VM, 0.1.4 answered 1.009x the
requests 0.1.3 did with a connection per request and 0.992x on
keepalive — the release changes correctness and operability, not
throughput (`docs/PARITY.md`). Not re-measured: any host at more than
four workers, and macOS since 2026-10-02 (1.031x / 1.037x, wolf
0.2.20).

### The hosts, and what is still known wrong or limited

| host | archive |
|---|---|
| `x86_64-unknown-linux-gnu` | yes |
| `aarch64-apple-darwin` | yes |
| `x86_64-pc-windows-msvc` | no: wolf's release tier refuses it by name |
| `aarch64-unknown-linux-gnu` | no: not built or tested; `tools/lobo-dist` refuses it by name |

- **A proxied request holds its serving process** (lobo#81).
  `proxy_pass` asks the upstream inside the serving loop, so while one
  upstream is silent every other client of that process waits, up to
  `proxy_read_timeout` (60 s by default; the proxied request then
  answers 504). 0.1.3 behaves the same. Run more than one worker in
  front of an upstream and set `proxy_read_timeout` to what the
  upstream needs.
- **Per-server limits, logs and metrics** (lobo#82). The six
  directives named under "Every `server` block is served" are still
  read from the first server only; a regex `server_name` never
  matches; a reload binds no new listener.
- **Limits follow-ups** (lobo#87). The master holds no descriptor
  reserve of its own; with two workers a full one can win a connection
  its sibling had room for; `/metrics` has no counters for refused or
  evicted connections or accept failures; TLS listeners at the two
  limits were not driven.
- **An idle lobo is not quiet.** A master and four workers with no
  client make about 2,100 system calls a second (nginx 23): each
  process's wait for a signal reads its pipe every 5 ms
  (wolf-lang#710).
- **Memory that is the runtime's.** Under `memory_budget` the runtime
  keeps one word for each finished response proc (wolf-lang#671).
- **Kept files** lean on the filesystem's clock matching the host's,
  a status-change time, and files published by rename; one rewritten
  through a shared `mmap` can be answered from bytes as old as the
  kernel's writeback interval.
- **Known issues.** The serving loop can stop accepting its control
  socket after a burst of closes on a loaded host (lobo#72): seen once
  in 40 runs, not reproduced in 300 loaded rounds since, not located.
  lobo still spends about 2,300 more user instructions a request than
  nginx (lobo#68).
- A range starting at byte N reads and drops N bytes first. Under
  `memory_budget` a `Range` is ignored. An `If-Range` date in RFC 850
  or asctime form is not parsed.
- The 25 directives refused by name are listed in
  `docs/directives.md`.

## 0.1.3 — 2026-10-11 — a request that could end a worker now answers 400; memory stays flat; inside ten percent of nginx on linux; built with wolf 0.2.27

The fourth release, and a security release: read the first section
and upgrade. Besides the fix, a serving lobo no longer grows with the
requests it has answered, a small static file costs one file call a
request, and both request shapes measure inside ten percent of nginx
on linux at four workers. The binary is built with wolf 0.2.27. The
command line and the configuration format are 0.1.2's.

### Security

lobo 0.1.2 and every earlier release can lose a worker process to one
request from a client that has not authenticated: a request whose
bytes split a UTF-8 scalar. With `worker_processes 1` the server
stops. lobo 0.1.3 answers such a request with 400.

### Upgrading from 0.1.2

1. Install 0.1.3 (below) or unpack the archive over a copy of your
   prefix. `lobo -v` must print `lobo/0.1.3`.
2. Test your configuration with the new binary: `lobo -t -c
   conf/lobo.conf`. No directive was removed or renamed, and every
   configuration tried loads the same on both versions (below).
3. Stop the old server and start the new one: `lobo -s stop -c
   conf/lobo.conf`, then `lobo -c conf/lobo.conf serve`. A reload is
   not enough. `-s reload` re-reads the configuration in the running
   master and keeps the running binary: with the 0.1.3 file installed
   over a running 0.1.2, the reload answered `reload complete` and
   the server went on answering as `lobo/0.1.2`. lobo has no
   binary-swap verb yet (`lobo control upgrade` says it is not
   implemented and exits 1).

Measured on linux x86-64 with 0.1.2's published binary and the
release workflow's 0.1.3 binary, the stock configuration, and the
start issued as soon as the stop returned, a client asking every
20 ms: with one process, one request failed at the moment of the
stop and 40 ms passed between the last answer from 0.1.2 and the
first from 0.1.3; with `worker_processes 2`, none failed and 20 ms
passed. The listener is closed between the two commands, so a slower
start is a longer gap in which connections are refused. What a
request in flight sees at the stop was not measured.

All 45 configurations tried (0.1.2's stock file, the 40 of its test
corpus, the two of its demo and the two whole configurations in its
documents) gave the same exit code and the same `-t` text on both
versions.

Six behaviours differ from 0.1.2, each because 0.1.2 was wrong. Check
the first if you start lobo with `-p`:

- A relative `root` or `alias` now resolves against the `-p` prefix,
  as nginx's does. 0.1.2 resolved it against the folder lobo was
  started from. A server started from inside its own prefix, or
  without `-p`, sees no change.
- `location = /name { alias path/file; }` serves the file (0.1.2
  answered 404), with the type nginx gives it.
- `-t -q` prints nothing on success.
- A reload that changes `worker_shutdown_timeout` applies the new
  value to the generation it creates; the generation being drained
  keeps the value it was loaded with. 0.1.2 kept the value read at
  start for ever.
- `/metrics` gains `lobo_drained_connections_total{outcome}` and
  `lobo_generations_retired_total`. No series was removed or renamed.
- On macOS, `user` in a configuration loaded by an unprivileged lobo
  warns and loads, as on linux. 0.1.2 refused it.

### Install

```sh
brew install wolffe-lang/wolf/lobo     # macOS arm64
yay -S lobo-bin                        # Arch x86-64
```

or download the archive for your host, unpack it, and run it in place:

```sh
tar -xzf lobo-0.1.3-x86_64-unknown-linux-gnu.tar.gz   # macOS: lobo-0.1.3-aarch64-apple-darwin
cd lobo-0.1.3-x86_64-unknown-linux-gnu
./lobo -v
./lobo -t -c conf/lobo.conf
./lobo -c conf/lobo.conf serve      # then: curl -i http://127.0.0.1:8080/
```

`GETTING-STARTED.md` in the archive is the learner path. The release
workflow's last job downloads the published archive with no
credentials on a clean runner, checks its digest, runs `lobo -v`,
serves the stock page and compares the bytes.

### `lobo -v`

```
lobo version: lobo/0.1.3 (built with wolf 0.2.27, pin 0ddda6b)
```

`wolf-toolchain.toml` pins wolf 0.2.27 (`0ddda6b`), lupin 0.1.50
(`32b970d`) and wolf-std `14f0ab2`; the release workflow builds that
toolchain from source on each host, and the archive's `BUILD` file
records it.

### What changed since 0.1.2

- **A request whose bytes split a UTF-8 scalar is answered 400**.
  See Security above. Where the request is malformed the
  answer is 400 and the connection is closed; where it is well-formed
  it is served as any other request. The worker keeps serving either
  way. A byte-level sweep of the request path
  (`tests/http/scalar_fuzz.lu`, 1,881 runs on three machines) and an
  end-to-end survival test hold it in CI.
- **A serving lobo's memory is flat** (lobo#66). 0.1.2 kept
  about 2 KB for every keepalive request it had answered and 10 KB
  for every connection, and never returned them. A pass of the serving loop
  and a connection's step now run in regions that are freed when they
  end. Measured on 0.1.2's published binary and the release
  workflow's 0.1.3 binary (linux x86-64, one process, four
  generators of eight connections): after 400,000 keepalive requests
  0.1.2 held 834 MB and 0.1.3 holds 4.3 MB; after 100,000 more
  connections of one request each, 1.80 GB and 11.1 MB.
  `tools/lobo-membudget` is a gate that fails on growth, where in
  0.1.2 it printed a named skip.
- **A small static file costs one file call a request** (lobo#73,
  lobo#67). A regular file of at most 32 KiB that has not changed for
  three seconds is answered from bytes each worker keeps, after one
  `stat` that must match the file's device, inode, size, modification
  time and status-change time. A file that is replaced, truncated,
  rewritten, deleted or made unreadable is seen on the next request.
  Ranges, TLS, locations under `memory_budget` and larger files are
  read per request as before. What this leans on is under "still
  known wrong or limited" below.
- **`worker_shutdown_timeout` ends a streamed download on time**
  (lobo#62). With a 2 s timeout, a download to a client
  reading 32 KB/s was ended after 26.8 s, and one to a client that
  read nothing was never ended. Both are ended within 2.03 s now
  (nginx: 2.15 s).
- **An ACME transaction no longer holds the server** (lobo#70, lobo#65;
  lobo#64). While `cert auto` waited on a certificate authority that did
  not answer, a static GET waited 5 s; it answers in under 10 ms. The
  renewal daemon also waits out the backoff it prints, where it
  retried at once into a busy authority.
- **One process owns certificate renewal** (lobo#69). With
  `worker_processes N` every worker ran its own renewal and placed
  its own order for the same certificate. Worker 1 renews; the others
  take the new certificate up from the store within a second.
- **A relative `root` or `alias` resolves against `-p`** (lobo#60,
  lobo#55), as `pid`, the logs, the control socket and the
  certificate paths already did.
- **Five fixes against nginx's behaviour**: an exact location
  aliased to a file serves it (lobo#48); `-t -q` prints nothing on
  success (lobo#49); a draining generation keeps the
  `worker_shutdown_timeout` it was loaded with and a reload's new
  value governs the next one (lobo#50); a finished drain stays
  counted in `/metrics` (lobo#51); `user` loads with nginx's warning
  on macOS when lobo is unprivileged (lobo#52).
- **More downloads stream beside the loop**. Built with wolf
  0.2.23, 0.1.2 wrote a small body under `memory_budget` without its
  capped proc as soon as `cpus / 2 - 2` downloads were parked on slow
  clients. The room is `3·max(cpus, 2) - 2` now: 4 on one cpu, 10 on
  four, 46 on sixteen.
- **Fewer instructions a request**. The request parser
  and the head cut each walk their input once, and the serving step
  reads the clock once a pass: 18,046 user instructions a keepalive
  request became 15,866 (nginx: 13,598), on top of what the kept
  file and wolf 0.2.27's allocator saved. System calls a request:
  3.04 on keepalive and 6.08 with a connection per request, where
  nginx makes 6.03 and 10.00.
- **Built with wolf 0.2.27** (lobo#59, lobo#61, lobo#64, lobo#73; 0.1.2 was built
  with 0.2.23). The release tier is built with wolf's mid-end on.
  lobo's manifest now lives beside its source and declares
  the four capabilities the code reaches, `env`, `exec`, `fs` and
  `net`; `docs/CAPABILITIES.md` argues each.

### Against nginx

`docs/PARITY.md` defines the comparison: nginx ÷ lobo on one machine,
32 concurrent clients, the median of five interleaved pairs; 1.10 or
under is parity, and under 1.00 lobo answered more requests than
nginx. All rows are 2026-10-11, nginx 1.30.4, four workers, linux
x86-64:

| measured | what was measured | connection-per-request | keepalive |
|---|---|---|---|
| a GitHub hosted runner, 4 vcpus (run 38155999607) | this release's tree, with 0.1.2's tree beside it on the same VM | **1.020x** (0.1.2: 1.132x) | **0.921x** (0.1.2: 1.161x) |
| the 16-cpu Linux host, 8 of its 16 cpus, load 1.4 at the start and about 6 during | this release's tree built on the 16-cpu Linux host, with 0.1.2's published binary beside it | 1.010x (0.1.2: 1.087x) | 1.108x (0.1.2: 1.395x) |
| a hosted runner (run 38122969213) | lobo#74's head, before lobo#75's fix | 1.030x | 0.913x |
| four hosted runners (runs 38114237409, 38115586226, 38116620581, 38116627609) | lobo#73's head | 1.022x to 1.038x | 0.914x to 0.934x |

On the hosted runners both shapes are inside the bar and on keepalive
lobo answers more requests than nginx. On the same VM 0.1.3 answered
1.099x the requests 0.1.2 did with a connection per request and
1.261x on keepalive; on the 16-cpu Linux host 1.059x and 1.259x. The 16-cpu Linux host
keepalive cell is outside the bar by 0.008, on a box other work was
loading while the set ran. Not measured: any host at more than four
workers (the 16-cpu Linux host has never produced a valid sixteen-worker set), and
macOS since 2026-10-02 (1.031x and 1.037x, built with wolf 0.2.20).

### The hosts, and what is still known wrong or limited

| host | archive |
|---|---|
| `x86_64-unknown-linux-gnu` | yes |
| `aarch64-apple-darwin` | yes |
| `x86_64-pc-windows-msvc` | no: wolf's release tier refuses it by name |
| `aarch64-unknown-linux-gnu` | no: not built or tested; `tools/lobo-dist` refuses it by name |

- **Open issues.** The serving loop can stop accepting its control
  socket after a burst of closes on a loaded host (lobo#72): seen
  once in 40 runs of one test, not reproduced in 300 loaded rounds
  since, and not located. lobo still spends about 2,300 more user
  instructions a request than nginx (lobo#68).
- **Memory that is the runtime's.** An accepted connection leaves
  about 70 bytes behind and a response served under `memory_budget`
  about 280 (wolf-lang#661, #662). Both are fixed in wolf after
  0.2.27 and reach lobo with its next pin.
- **An idle lobo is not quiet.** It makes about 1,700 system calls a
  second with no client, where nginx makes 23: the runtime's pool
  and allocator waking on timers (wolf-lang#710).
- **Kept files** lean on three things: the filesystem's clock and
  the host's are one clock (a network filesystem more than three
  seconds ahead is not), the filesystem keeps a status-change time,
  and files are published by writing beside them and renaming. A
  file rewritten through a shared `mmap` can be answered from bytes
  as old as the kernel's writeback interval.
- **A proxied request holds its serving process.** `proxy_pass` asks
  the upstream inside the serving loop, so while one upstream is
  silent every other client of that process waits, up to
  `proxy_read_timeout` (60 s by default; the proxied request then
  answers 504). Measured with one process: one request to an upstream
  that never answered, and 48 of 49 static GETs sent in that minute
  timed out. With `worker_processes 2` the other worker answered all
  of them. 0.1.2 behaves the same. Until this changes, run more than
  one worker in front of an upstream and set `proxy_read_timeout` to
  what the upstream needs.
- **Downloads beside the loop.** Past `4·max(cpus, 2) - 1` downloads
  parked on slow clients (7 measured on one cpu, 15 on four), a new
  one gets its head and its body waits for a worker in the runtime's
  pool. It completes when a parked one finishes, and the server
  answers other requests meanwhile. TLS bodies are written inline.
- **wolf-lang#713** (a wolf program that parks one task for each
  connection stalls past about `max(16, 8 × cpus)` of them) was
  reproduced on the release's toolchain with the issue's own program
  and does not stall lobo in the configurations tried: the serving
  loop polls its connections and parks no task for one. On one cpu
  and on four, 256 idle keepalive connections, 256 half-sent requests
  and 128 parked downloads each left a new request answered within
  3 ms and `lobo status` within 50 ms.
- A range starting at byte N reads and drops N bytes first. Under
  `memory_budget` a `Range` is ignored. An `If-Range` date in RFC 850
  or asctime form is not parsed.
- The 25 directives refused by name are listed in
  `docs/directives.md`.

## 0.1.2 — 2026-10-04 — a slow download no longer holds the server; byte ranges; built with wolf 0.2.23

The third release. A slow client downloading a large file no longer
holds up every other request, the control verbs say so when the
master does not answer, and `-p` reaches the control socket. Byte
ranges are served as nginx serves them, `user` loads, and thirteen
more nginx directives are refused by name, now at start and reload
as well as at `-t`. The binary is built with wolf 0.2.23. The command
line is 0.1.1's.

### Install

```sh
brew install wolffe-lang/wolf/lobo     # macOS arm64
yay -S lobo-bin                        # Arch x86-64
```

or download the archive for your host, unpack it, and run it in place:

```sh
tar -xzf lobo-0.1.2-x86_64-unknown-linux-gnu.tar.gz   # macOS: lobo-0.1.2-aarch64-apple-darwin
cd lobo-0.1.2-x86_64-unknown-linux-gnu
./lobo -v
./lobo -t -c conf/lobo.conf
./lobo -c conf/lobo.conf serve      # then: curl -i http://127.0.0.1:8080/
```

`GETTING-STARTED.md` in the archive is the learner path. The
release workflow's last job downloads the published archive with no
credentials on a clean runner, checks its digest, runs `lobo -v`,
serves the stock page and compares the bytes.

### `lobo -v`

```
lobo version: lobo/0.1.2 (built with wolf 0.2.23, pin 8edac3e)
```

`wolf-toolchain.toml` pins wolf 0.2.23 (`8edac3e`), lupin 0.1.46
(`f9269e3`) and wolf-std `14f0ab2`; the release workflow builds that
toolchain from source on each host, and the archive's `BUILD` file
records it.

### What changed since 0.1.1

- **A slow download no longer holds the server** (lobo#46). In
  0.1.1 a plaintext body over 64 KiB was written inside the event
  loop, so one slow client held every other request and control verb
  until the rest of the file fitted the kernel's socket buffers: on
  the 16-cpu Linux host, a GET issued beside a 64 KB/s download of a 24 MiB file
  waited more than 30 s. The body now streams beside the loop, and the
  same GET answers in 8 to 10 ms. TLS bodies are still written inline.
  The limit this carries is under "still refused or limited" below.
- **A master that does not answer is an error** (lobo#47).
  `lobo status`, `lobo control <verb>` and `lobo -s <verb>` printed a
  blank line and exited 0 when the control socket took the request
  and answered nothing in 2000 ms. They print `the master at … did not
  answer within 2000 ms` and exit 1.
- **`-p` reaches the control socket** (lobo#54). A relative
  `control unix:logs/control.sock;` was bound and dialled against the
  current folder. It resolves under the prefix now, for the server
  and for every client, as nginx resolves a relative `pid`.
- **Byte ranges**. A static GET or HEAD with `Range` is
  answered as nginx 1.30.4 answers it: 206 with `Content-Range`,
  `multipart/byteranges` for several parts, 416 for an unsatisfiable
  range, `If-Range` by ETag or Last-Modified, and `max_ranges`
  (0 turns ranges off). The differential carries nineteen range cases.
- **`user` loads**. Unprivileged, lobo prints nginx's own
  warning and loads the config. As root, or on a host with no
  `/proc/self/status` (macOS), it refuses by name, because lobo cannot
  drop privileges and would keep running as root.
- **Thirteen more directives are refused by name, and a refusal now
  stops the start and the reload too**: `deny`, `allow`,
  `uwsgi_pass`, `uwsgi_param`, `uwsgi_read_timeout`, `charset_types`,
  `http2`, `http2_max_concurrent_streams`, `proxy_buffer_size`,
  `proxy_buffers`, `ssl_ecdh_curve`, `ssl_session_tickets` and
  `auth_request`. In 0.1.1 a refused row stopped `-t` only, and a
  running server ignored it; with `deny` that would have served a
  file under `deny all` with a 200, so the server refuses those rows
  at start and reload as well. `docs/directives.md` now has 122 rows:
  48 implemented, 49 planned and 25 refused by name.
- **Three config fixes**: a `)` right after a closing quote
  starts a new word, so `if ($x ~ "re")` loads (lobo#36);
  `client_max_body_size` takes nginx's `k`, `m` and `g` (lobo#37); a
  `map` naming a variable no module defines, and an unreadable or
  empty `ssl_dhparam`, are refused at load as nginx refuses them
  (lobo#38).
- **`kill -QUIT` reaches a lobo started with SIGQUIT blocked** (lobo#44,
  wolf-lang#483, fixed in wolf 0.2.20's runtime). A lobo launched from
  a shell that blocked SIGQUIT never answered it.
- **Memory retained per request: 19 KB, unchanged** on
  `tools/lobo-membudget`. With an access log configured it is 0.6
  KB/req less than in 0.1.1: the logged record is no longer copied
  twice.
- **Built with wolf 0.2.23** (lobo#41, lobo#42, lobo#43, lobo#44, lobo#56, lobo#57; 0.1.1
  was built with 0.2.16). The wolf-lang#449 workarounds 0.1.1 carried
  are gone (ten shapes back in their natural spelling, lobo#41), and no
  later pin needed a source change: lobo#42, lobo#43, lobo#44, lobo#56 and lobo#57
  each built trunk's source at the new wolf with zero diagnostics.

### Against nginx

`docs/PARITY.md` defines the comparison: nginx ÷ lobo, workers equal
to cpus, c = 32, the median of five interleaved pairs; within 1.10 is
parity. The current ledger, re-taken by lobo#45 on 2026-10-02 with lobo
built by wolf 0.2.20:

| host | close | keepalive |
|---|---|---|
| macOS arm64, 18 cpus | 1.031x | 1.037x |
| linux x86-64, the CI runner, 4 cpus (run 37056568350) | 1.151x | 1.240x |
| linux x86-64, the 16-cpu Linux host, 16 cpus | no valid set (~1.84x) | no valid set (~2.04x) |

Parity is met on macOS and not on linux. The 16-cpu Linux host's three sets were
refused because nginx's own runs spread more than the definition
allows; `docs/PROFILE.md` has where the time goes.

### The hosts, and what is still refused or limited

| host | archive |
|---|---|
| `x86_64-unknown-linux-gnu` | yes |
| `aarch64-apple-darwin` | yes |
| `x86_64-pc-windows-msvc` | no: wolf's release tier refuses it by name |
| `aarch64-unknown-linux-gnu` | no: wolf's native tier does not serve it |

- **Streaming is bounded by the runtime's pool** (wolf-lang#570, open).
  At wolf 0.2.23 a stream parked in a write holds its pool worker, so
  lobo streams at most `cpus / 2 - 2` bodies beside the loop. Past
  that room a download still leaves the loop and gets its head while
  its body waits for a worker, and under `memory_budget` a small body
  is written without its capped proc.
  *Restated by lobo#59 (2026-10-06):* the room bounds when a budgeted
  small body stops getting its capped proc, not how many downloads
  stream; at 0.2.23 the bodies of the first `4·max(cpus, 2) - 1`
  downloads start. wolf-lang#570 is fixed in wolf 0.2.24, and trunk at
  0.2.24 raises the room to `3·max(cpus, 2) - 2`, for the next release.
- A range starting at byte N reads and drops N bytes first: lobo does
  not use the seek wolf gained in 0.2.22 yet. Under `memory_budget` a
  `Range` is ignored. An `If-Range` date in RFC 850 or asctime form is
  not parsed.
- Known issues: a relative `root` or `alias` resolves against the
  start folder, not `-p` (lobo#55); an exact location aliased to a file
  answers 404 (lobo#48); `-t -q` still prints (lobo#49); a reload
  ignores a changed `worker_shutdown_timeout` (lobo#50); a finished
  drain's count leaves `/metrics` with its generation (lobo#51); on
  macOS, which has no `/proc`, `user` is refused where nginx warns and
  loads (lobo#52).
- The 25 directives refused by name are listed in
  `docs/directives.md`.

## 0.1.1 — 2026-09-24 — the linux keepalive stall gone, built with wolf 0.2.16

The second release. The linux keepalive stall that shipped in 0.1.0
is gone, `listen … reuseport` is served, the per-request path makes
fewer syscalls and keeps fewer bytes, and the binary is built with
wolf 0.2.16. The directive table and the command line are 0.1.0's,
with `tcp_nodelay` moved from planned to implemented.

### Install

```sh
brew install wolffe-lang/wolf/lobo     # macOS arm64
yay -S lobo-bin                        # Arch x86-64
```

or download the archive for your host, unpack it, and run it in place:

```sh
tar -xzf lobo-0.1.1-x86_64-unknown-linux-gnu.tar.gz   # macOS: lobo-0.1.1-aarch64-apple-darwin
cd lobo-0.1.1-x86_64-unknown-linux-gnu
./lobo -v
./lobo -t -c conf/lobo.conf
./lobo -c conf/lobo.conf serve      # then: curl -i http://127.0.0.1:8080/
```

`GETTING-STARTED.md` in the archive is the learner path. The
release workflow's last job downloads the published archive on a
clean runner, checks its digest, runs `lobo -v`, serves the stock
page and compares the bytes.

### `lobo -v`

```
lobo version: lobo/0.1.1 (built with wolf 0.2.16, pin 93a5fe5)
```

`wolf-toolchain.toml` pins wolf 0.2.16 (`93a5fe5`), lupin 0.1.38
(`ba357aa`) and wolf-std `070884c`; the release workflow builds that
toolchain from source on each host, and the archive's `BUILD` file
records it.

### What changed since 0.1.0

- **The linux keepalive stall is gone** (lobo#3). 0.1.0 wrote a
  small response as two segments, and on linux the second waited for
  the peer's 40 ms delayed ACK: about one request every 41 ms per
  connection, 781 req/s over 32 connections. A small response is one
  write now. On the CI runner (4 cpus, run 34296065145) the keepalive
  ratio to nginx went from 110.7x to 3.3x in that one change. Later
  the write became a single gathered `writev` rather than a copy.
- **`tcp_nodelay` is served**. On by default, as in nginx; lobo
  applies it to every accepted connection where nginx applies it to
  keepalive connections only, and `docs/directives.md` names the
  difference.
- **`listen … reuseport`** (lobo#5), nginx's flag with
  nginx's default (off). With it each worker binds its own
  `SO_REUSEPORT` socket and the kernel wakes one worker per connection
  instead of all of them. On the CI runner at four workers it took the
  connection-per-request ratio to nginx from 1.138x to 1.089x on the
  same VM (run 34603185051). `docs/WORKERS.md` has what it trades on
  each host.
- **Fewer syscalls and fewer bytes per request.** A static request
  opens the file once and reads its kind, size and mtime off the open
  handle: 10.20 syscalls per connection on the close
  shape against nginx's 10.13 in lobo#13's count, where lobo#12 counted
  12.27 before its change. The serving path stopped building strings
  it did not need: the bytes a keepalive request leaves behind
  went from 6,373 to 2,315 on `tools/lobo-strings` (2,393 when lobo#22
  re-read it). The routing table is built once when the config loads
  instead of scanned on every request (lobo#14, lobo#18):
  0.76% of a worker's cpu to under the profiler's 0.3-point floor,
  too small for the parity bar to see.
- **Memory retained per request: 19 KB** on `tools/lobo-membudget`
  (lobo#28), inside the 64 KB ratchet CI enforces. Under wolf
  0.2.16 a plain `push` copies its element; lobo's generation table
  pushed whole configurations, which took the figure to 24 KB at the
  pin bump, and now moves them instead.
- **A stopped worker leaves no socket file** (lobo#23). With a
  `unix:` control endpoint, a worker killed during shutdown could
  leave its socket file (the control path plus `.w1`, `.w2`, …)
  behind; the master removes it now.
- **Built with wolf 0.2.16**. The new compiler refused 27
  places in lobo's source. Eleven were real: lobo handed out a value
  it had only borrowed, and each is fixed with an explicit move, or a
  copy where the value escapes. Sixteen are a 0.2.16 compiler bug
  (wolf-lang#449), worked around and marked for revert. The nginx
  differential in CI is unchanged and green.
- The historical nginx CVE inputs in `tests/cve-corpus/` are unchanged
  since 0.1.0 and still refused on every CI run.

### Against nginx

`docs/PARITY.md` defines the comparison: nginx ÷ lobo, workers equal
to cpus, c = 32, the median of five interleaved pairs; within 1.10 is
parity. The current ledger:

| host | date | close | keepalive |
|---|---|---|---|
| macOS arm64, the M5 Pro laptop, 18 cpus | 2026-09-09 | 1.033x | 1.072x |
| linux x86-64, the CI runner, 4 cpus (run 34631705651) | 2026-09-11 | 1.197x | 1.263x |

Parity is met on macOS and not on linux. The first linux set, taken
on 2026-09-08 with 0.1.0's toolchain (run 34251691870), read 2.27x
and 110.9x.

### The hosts, and what is still refused

| host | archive |
|---|---|
| `x86_64-unknown-linux-gnu` | yes |
| `aarch64-apple-darwin` | yes |
| `x86_64-pc-windows-msvc` | no: wolf's release tier refuses it by name |
| `aarch64-unknown-linux-gnu` | no: wolf's native tier does not serve it |

Thirteen nginx directives are refused by name when a config loads,
never ignored: `user`, `daemon`, `master_process`, `worker_priority`,
`worker_rlimit_nofile`, the six `*_by_lua*`/`lua_*` directives and the
two `perl*` ones. `docs/directives.md` lists every directive's status;
46 of its 108 rows are implemented.

## 0.1.0 — 2026-09-07 — the first artifact

The first release of lobo, a web server written from parts in
[wolf](https://github.com/wolffe-lang/wolf-lang). It reads an
`nginx.conf`, serves static files and proxies, drains on reload
without dropping a connection, acquires its own certificates over
ACME, and is checked on every commit against a pinned real
nginx/1.30.4 running the same config.

### Install

Download the archive for your host, unpack it, and run it in place;
there is nothing to install and no dependency to resolve:

```sh
tar -xzf lobo-0.1.0-<host>.tar.gz
cd lobo-0.1.0-<host>
./lobo -v
./lobo -t -c conf/lobo.conf
./lobo -c conf/lobo.conf serve      # then: curl -i http://127.0.0.1:8080/
```

`GETTING-STARTED.md` in the archive is the whole learner path, and it
is the same script this release's CI runs against this archive on
a clean runner before the release page is published.

### The hosts, and the two that are refused by name

| host | archive |
|---|---|
| `x86_64-unknown-linux-gnu` | yes |
| `aarch64-apple-darwin` | yes |
| `x86_64-pc-windows-msvc` | **no** — named refusal until the compiler targets it |
| `aarch64-unknown-linux-gnu` | **no** — named refusal until the compiler targets it |

lobo ships the hosts wolf's release tier serves. For the other
two, wolf's LLVM release tier does not build them yet,
and `tools/lobo-dist` refuses
to produce an archive for a host whose binary would not run. The gap
closes when the tier does.

### `lobo -v` names its own provenance

```
lobo version: lobo/0.1.0 (built with wolf 0.2.6, pin 398e5f5)
```

`-V` adds the standard-library pin, the tier and the module set. A
build that is not this release says so with a `+dev` suffix, and the
archive's name carries it too, so a rehearsal build cannot be
mistaken for a release.

### Reproducible from the pin, not from the runner

`wolf-toolchain.toml` pins the wolf (`v0.2.6`, `398e5f5`), lupin
(`v0.1.27`) and wolf-std (`bd12ef5`) this binary was built with, and
the release workflow builds that toolchain from source on every dist
host before it compiles a line of lobo, never the wolf a runner
happens to have. The archive's `BUILD` file records all of it, and the
pack is byte-reproducible (`--sort=name`, one `SOURCE_DATE_EPOCH`,
`gzip -n`), proven by packing twice and comparing digests. Each
archive ships a `.sha256` beside it.

### What is in it

Static serving with nginx's `root`/`index`/`try_files` resolution and
its MIME map; a reverse proxy with upstreams, a resolver and the
gateway error surface; TLS, including `cert auto` (built-in ACME)
beside a working certbot symlink layout; `worker_processes N` prefork
with inherited listeners and per-hand control sockets; reload/quit/
stop/reopen over a unix-domain control endpoint; nginx-format access
and error logs (byte-compared against nginx's own output in CI); a
Prometheus metrics endpoint; a memory budget; and `-t --request`, a
config dry-run that answers *what would this config actually do*.

`docs/directives.md` is the directive-by-directive table, and every
place lobo differs from nginx is a named delta in it.

### Erratum (2026-10-02, lobo#32)

"What is in it" above names nginx's `try_files` resolution. 0.1.0 did
not serve `try_files`: its table row was `planned` at v0.1.0 and
still is (`src/config/table.lu`), a config naming it loads without it,
and `docs/directives.md` has always said so. The static resolution
0.1.0 shipped is `root`/`alias` and `index`. The sentence above is the
release's text as published and is left as it was.

## 2026-10-21 — built with wolf 0.2.34; nothing refused, lobo's own code compiles to the same instructions, the numbers unmoved

Unreleased (trunk). Contract, inputs, the prediction and the measurement:
lobo#111.

- **The pin**: wolf 0.2.33 → **0.2.34** (`9da7bdc`), lupin 0.1.54 →
  **0.1.55** (`e642f26`; wolf 0.2.34 declares it), from the release
  archives by digest; wolf-std `cceda63` → **`e036bec`**, the std
  0.2.34's archive bundles. Nothing is refused: both tiers and the five
  rig binaries build with zero diagnostics against both std trees, and
  none of the seven prelude names 0.2.34 adds is declared here. What
  moves for lobo: nothing it calls — lobo does not fork, sets no
  terminal mode, runs no `wolf test` and names neither
  `os_signal_wait_fds` nor `os_term_restore_at_exit`; at rest it holds
  20 descriptors and 9 threads at both pins, and a start at its
  descriptor limit is refused as before (exit 71 with one line at
  `ulimit -n` 4–8, lobo's `[emerg]` at 9–11, serving from 12).
- **Every compiled object compared with 0.2.33's** (the two tiers of
  `lobo`, and the five rig binaries the gauntlet's tools build; each
  built twice from one path to the same bytes). At the bare pin every
  digest moves by the runtime alone: lobo's own code is the same
  707 functions in the release binary (1,522 in dev), instruction for
  instruction once addresses are taken out; the release `.text` grows
  3,840 bytes, all of it wolf_rt's (the pool, the signal hub's reader,
  the reactor: wolf-lang#803's fork protocol), and the file 423,008 bytes, nearly
  all the runtime's debug info. The std move adds seven functions to
  the dev binary (+6,568 bytes) and none to release, whose
  whole-program pass inlines 32 of lobo's functions differently (+1,632
  bytes); the four rig binaries that import nothing are byte-identical
  across it, and `acmeca`'s code too (its debug info names std.net's
  moved lines). The head differs from trunk built at the same pin only
  in the stamp's strings.
- **The gauntlet** is green at 0.2.33 (trunk), at the bare pin and at
  the head, under `taskset -c 0-3` with no SKIP line, row for row the
  same 785 verdict lines but the stamp's: corpus 386/386 lane-runs,
  `lobo-shell` 46 probes (45 parity, 1 named delta), the limit tests on
  both tiers, membudget 25/25, the dist step's archive packed twice and
  smoked. lupin 0.1.55 changes no test's lanes.
- **The numbers do not move.** On a runner VM (parity run 39686889778,
  `ref_tree=v0.1.5`): nginx ÷ this tree 1.068x close, 0.977x keepalive
  (bar 1.10x, met), and this tree ÷ 0.1.5 1.003x and 1.001x. On the 16-cpu Linux host
  (lobo#109's rig, five rounds): static keepalive and close 0.975x and
  0.986x of the published 0.1.5, proxied 1.19x (one client in turn, a
  bimodal row), 0.992x and 0.996x (`ab -c 1`, `-c 32`); against the same
  source built at 0.2.33 on the same box every row is 0.989–1.08x.
  Resident size after 400,000 keepalive requests is 4,916–5,008 kB at
  0.2.34 against 4,884–5,000 kB for trunk built here at 0.2.33, growth
  0 B a request and a connection; the published 0.1.5 reads 4,772–4,808
  kB beside them, the same anonymous memory and fewer file-backed pages
  (it was built on the release runner).

## 2026-10-21 — lobo 0.1.5: the release stamp, the entry completed and measured on the released binaries, the macOS root start in the release smoke

- **The entry was written ahead** by lobo#103 and lobo#107; 117 commits lie
  between `v0.1.4` and the release tree, exactly those of six pull
  requests (#89, #93, #97, #98, #103, #107), and every user-visible
  change among them has its line. This lane dated it, put the lead,
  Install and `lobo -v` in, and measured the rest on the release
  workflow's binaries. The pin does not move: wolf 0.2.33 (`85dab5d`),
  lupin 0.1.54 (`0e536e8`), std `cceda63`, staged on the 16-cpu Linux host from the
  release archives by digest (`4f955e8d…`, `175df238…`, each read
  twice).
- **The release stamp**: `src/wolf.pkg`, `release_version`, the
  channel `""`, the wire token, `shell.lu`'s doc example and the four
  `version_text.lu` literals in one commit; the README's `-v` line
  (stale at 0.2.29 since lobo#93) and upgrade note; GETTING-STARTED.
- **The release workflow's one addition**: the macOS learner smoke
  starts the archive as root with no `user` line (the hosted runner's
  sudo) and asserts one root process, no workers and the one
  cannot-drop `[warn]` — the only place a root start on macOS runs.
  Its first run went red on the step's own `pgrep` under `pipefail`
  (run 39654225786), fixed; seen red on a plant whose `src/` does not
  print the line (run 39655455898: "printed 0
  copies"), green at the release tree.
- **The archives are the workflow's.** linux about 3.99 MB and macOS
  about 3.88 MB (0.1.4: 3,850,272 and 3,776,230 bytes), each packed
  twice, identical; the rehearsal at the release tree's head, its run
  and its digests are in the pull request (the archive carries this
  file, so no digest can be written in it). The linux binary
  (14,636,104 bytes) differs from the 16-cpu Linux host's
  build of the same tree (14,838,976), as lobo#77 found: the release tier
  links with the host's C toolchain.
- **The gates on the packed linux binary** (the 16-cpu Linux host, `taskset -c 0-3`,
  0 SKIP lines): the archive smoke; the fourteen e2e tests that take
  `LOBO_BIN`, native and checked, 28/28 lane-runs; `tools/lobo-membudget`
  25/25; `tools/lobo-user` 25/25 in `ubuntu:24.04` and in
  `archlinux:base-devel` with the pinned nginx's workers read beside
  each row.
- **The upgrade**, the restart, the window in which a replaced worker
  is the new binary, the new default and the warnings: in `## 0.1.5`
  above, and lobo#109.

## 2026-10-20 — built with wolf 0.2.33; as root with no `user` line the hands drop to nginx's default (the `user` default, ruled at audit); a client that closes ends its exchange (lobo#99)

Unreleased (trunk). Contract, inputs, the oracle's measurements and the
prediction: lobo#103.

- **The pin**: wolf 0.2.32 → **0.2.33** (`85dab5d`), from the release
  archive by digest; lupin stays **0.1.54** (`0e536e8`; wolf 0.2.33
  declares it); wolf-std `d37c911` → **`cceda63`**, the std 0.2.33's
  archive bundles. Nothing is refused: both tiers build with zero
  diagnostics against both std trees, and none of the five prelude
  names 0.2.33 adds is declared here. What moves for lobo: a `SIGSEGV`
  another process sends ends it at the first (wolf-lang#789's #784; measured in
  a container, 0.2.32 lived through the first and ended at the second);
  nothing else: at rest it still holds 20 descriptors (lobo names no
  `os_signal_wait_fd`, so 0.2.33's shared wake pipe is not made), and
  the binaries change by the runtime and the std (release 14,750,688 →
  14,805,592 bytes).
- **Root with no `user` line drops to nginx's default.** The ruling
  asked at audit, "match nginx", with the warning kept where `nobody`
  does not exist, implemented. Measured on the pinned nginx as root in
  containers: its workers take the account named `nobody` and the
  group named `nobody` — names resolved when it starts (renumbered to
  99:99 they read `Uid: 99`) — and with neither in the name service it
  refuses to start (`[emerg] getpwnam("nobody") failed`); its default
  GROUP is its build's (CI's oracle, built on ubuntu, takes `nogroup`).
  A first reading said nginx fell back to 65534 with no account: that
  was the arch image's `systemd` name service answering `nobody`, and
  cut to `files` nginx refused (`ev/ng68d-oracle.log`). lobo resolves
  the account named `nobody` and the group named `nobody`, else
  `nogroup` (`config.default_ids`): the master keeps root and its hands
  — one with `worker_processes 1` — drop, so in `ubuntu:24.04` and in
  arch a hand reads `Uid: 65534 65534 65534 65534`, `Gid: 65534 65534
  65534 65534`, `Groups: 65534`, the same lines as nginx's worker in the
  same container (`tools/lobo-user` rows 6–9, recorded against the
  oracle where it runs; CI's runs in ubuntu); a root-only file is 403
  (0.1.4: 200). Kept root, one `[warn]` each (named deltas): no account
  named `nobody` (nginx refuses to start), a host that cannot drop
  (macOS) and `cert auto` (lobo#102). `user root;` keeps the hands root,
  as nginx's workers.
- **A client that closes ends its exchange** (lobo#99), without
  0.2.34's `os_signal_wait_fds`: `net_wait` already waits on several
  sockets, and the client and the upstream are both sockets. A
  plaintext exchange waits on both while it reads the upstream's head
  and body; a client that closes or half-closes ends it at once — the
  upstream connection closed (+0.000 s, as nginx), nothing written,
  `499 0 … ust=-` in the access log (nginx's line; through lobo#98 the
  request was logged with the upstream's later `200`). Bytes from the
  client meanwhile (a pipelined request) stop the watch and the reply
  closes the connection: a named delta (nginx answers it). Not watched:
  an `https` upstream's wait (std.x.tls.client's reads), named.
  `tests/serve/client_abort_e2e.lu` holds it (the head 0 ms, the body
  1 ms after the close; trunk: not in 3 s); `lobo-shell`'s row of eight
  proxied requests after the clients close is parity now (`after=200`
  on both): 44 probes, 43 parity, 1 named delta.
- **lobo#100 measured on the new pin**: 0.48–0.50x the pre-#81 tree's
  proxied requests a second, unmoved by the pin (0.99–1.01x), left for
  its own lane.
- **The ACME test CA reads a CSR's names from its subjectAltName only**
  (test infrastructure, `tests/rig/acmeca`). It scanned the whole CSR
  for a dNSName tag, so the certificate key's random bytes, which come
  first, could carry a stray name ahead of `localhost` and become the
  minted leaf's CN: 166 of 200,000 CSRs from lobo's own `csr_build`, and
  once in CI (the macOS renewal row, `subject=CN=M2`). A planted tag in
  the key (`acmeca --csr-check`, a `lobo-acme` row) holds it.

## 2026-10-19 — a silent upstream holds only its own request (lobo#81); `user` drops privilege (lobo#96); a stale control socket is taken over (lobo#94)

Unreleased (trunk). Contract, inputs, the oracle's measurements and the
prediction: lobo#98. The pins do not move (wolf 0.2.32,
lupin 0.1.54, wolf-std `d37c911`).

- **A proxied request no longer holds its process** (lobo#81). Through
  0.1.4 the upstream exchange ran inside the serving loop: with one
  request to an upstream that accepts and never answers, 50 clients
  asking for a static file for 10 s got 0 answers of 250, and the
  process was still running 15 s after `-s stop`. Now each exchange
  runs in a proc beside the loop: the same shape is 179,588 answered
  and none missed (p99 6.1 ms; the pinned nginx 328,903, p99 3.0 ms)
  with one or eight such requests out, and `-s stop` ends the process
  at once. The proxy differential, the log differential and the
  resolver witness are unchanged. A proxied request now counts two
  connections against `worker_connections` (nginx's count: seven held
  and the eighth closed at 16). **The cost**: proxied requests a second
  against a prompt upstream are about half 0.1.4's (0.48x one client
  in turn, 0.44–0.57x at `ab -c 32`), and while an exchange is out it
  holds about four descriptors more. A client that closes while its
  exchange waits is not noticed until `proxy_read_timeout` (nginx drops
  the exchange at once): a named delta.
- **`user` drops privilege, as nginx** (lobo#96). Through 0.1.4 root
  with a `user` line refused to start. Now the process that ran
  `lobo serve` is a master that keeps root (with `worker_processes 1`
  too: one hand), and each hand becomes the user before it serves
  (`std.process.set_ids`): `user lw lwx;` reads `Uid: 1500 ×4`,
  `Gid: 1600 ×4`, `Groups: 1600`, `user lw;` the group named lw and
  `Groups: 1500 1600` — nginx's workers' lines, measured as root in a
  container (`tools/lobo-user`, a gauntlet step); port 80 still
  answers and a root-only file is 403. The master gives the log files
  to the user before the hands start and before each reopen. An
  unknown account is `getpwnam("x") failed` at `-t`, start and reload.
  **Named deltas**: root with no `user` line keeps one root process
  and warns (nginx drops to `nobody nobody`); the drop is linux's (macOS
  as root with `user` is refused by name); a reload whose files only
  root may read is refused by every hand.
- **A failed start leaves nothing; a stale control socket is taken
  over** (lobo#94). A start that fails after binding its `unix:`
  control socket (at the pid file, as lobo#93 found under `ulimit -n 11`)
  removes the pid file, the socket and its listeners before it exits,
  and a start that finds a socket nobody answers on, whose pid file
  names no live process, removes it with one `[warn]` and binds: a lobo
  ended by SIGKILL restarts. A live lobo's socket, a socket whose pid
  file names a live process, and an ordinary file are refused as
  before (`tests/shell/stale_socket_e2e.lu`).

## 2026-10-18 — built with wolf 0.2.32; the park at start retired (lobo#92); a start at the descriptor limit refused in one line

Unreleased (trunk). Contract, inputs and the prediction:
lobo#93.

- **The pin**: wolf 0.2.29 → **0.2.32** (`72de141`), lupin 0.1.52 →
  **0.1.54** (`0e536e8`), from the release archives by digest; wolf-std
  `9e5bd6b` → **`d37c911`**, the std 0.2.32's archive bundles. Nothing
  is refused: both tiers build with zero diagnostics, and none of the
  eighteen prelude names 0.2.30 and 0.2.31 add is declared here. What
  the three releases move for lobo: wolf-lang#760 and wolf-lang#772 make the readiness
  set and the signal hub before `main`, refusing to start with exit 71
  when the host has no descriptor for them; wolf-lang#779 keeps the runtime's
  descriptors off 0–2 and decides from what is reached; wolf-lang#748's shift
  rule finds lobo's shifts all `wrapping`; wolf-lang#727's must-join rule
  compiles lobo unchanged. lupin 0.1.54 changes no test's lanes.
- **The park at start is retired** (lobo#92). lobo#86 parked once at
  start so that the runtime's readiness set existed before a client
  could drive the process to its descriptor limit (lobo#90); the
  runtime makes it before `main` now. `tests/serve/park_at_limit_e2e.lu`
  holds lobo#90's shape (`ulimit -n 32`, 30 downloads opened back to
  back, the first thing that parks): built at 0.2.29 without the park
  the process ends (`epoll_create1 failed`) on both tiers on linux (on
  the macOS runner that shape did not end it; `control_exhausted_e2e`'s
  downloads did, a panic in the runtime); with the
  park at 0.2.29, and without it at 0.2.32, it stays up, `status`
  answers and it serves again: 6 bodies started, 108 `[crit]
  accept() failed` lines; of 12 downloads read to the end none is cut,
  each a whole 24 MiB body or a 500 for a file it could not open (11
  and 1 on release, 9 and 3 on dev; at 0.2.29 without the park 7 cut,
  4 reset, the process gone). At
  rest the process holds 20 descriptors and 21 threads, as before;
  the release text is 2,376 bytes larger without the park (inlining).
- **A start at the descriptor limit** (`tests/shell/start_at_limit_e2e.lu`).
  Measured on linux by limit: 4 gives `wolf: the runtime could not
  make its readiness set (Too many open files (os error 24)); the
  program did not start` and exit 71; 5 to 8 the same line for the
  signal hub; 9 to 11 lobo's own `[emerg]` and exit 1; from 12 it
  serves. One line, nothing on stdout, no pid file, no socket. Built
  at 0.2.29 the same tree at 6 to 14 wrote its pid file, bound its
  sockets and ended with SIGABRT in the runtime.

## 2026-10-13 — `worker_connections` applied; out of descriptors lobo logs, keeps answering its control endpoint and no longer ends (lobo#84)

Unreleased (trunk). Through 0.1.3 `worker_connections` was parsed and
ignored, and a process that ran out of descriptors went silent.
lobo now does at both limits what nginx does, measured on the pinned
nginx 1.30.4 run as a black box (its source was not read). Contract,
the oracle's measurements and the prediction:
lobo#86.

- **`worker_connections` is applied**, per process, default 512.
  A process serves `worker_connections - listeners - 1` clients at
  once, nginx's count (14 at 16 with one `listen`). Past it, idle
  connections (nothing sent yet, or keep-alive between requests) are
  closed least-recently-used first to make room, an eighth of them at
  a time (at least 1, at most 32), with `[warn] N worker_connections
  are not enough, reusing connections` at most once a second. With
  none idle the new connection is accepted and closed at once with
  `[alert] N worker_connections are not enough`. The rule was fitted
  on sixteen runs of the oracle and closes the same connections it
  closed in each (`tests/shell/conn_limit.lu`; 11 of 24 at 16 and 42
  of 100 at 64 against a live lobo). **A configuration that relied on
  more than about 510 connections a process must now say so.**
- **`-t` and the start refuse what nginx refuses**, in its words:
  `invalid number "x"`, `"worker_connections" directive is
  duplicate`, `N worker_connections are not enough for L listening
  sockets`. 0.1.3 accepted `0`, `x` and `1k`. A reload with such a
  value is rejected and the running generation kept.
- **Out of descriptors, the failure is logged and bounded.** A failed
  accept is `[crit] accept() failed (24: Too many open files)`; the
  process then stops accepting for half a second, so the line comes
  about twice a second however many clients wait, and the loop no
  longer spins (0 cpu ticks in 4.5 s at the limit; trunk 293). The
  clients wait in the kernel's queue (linux; macOS drops the one
  whose accept failed) and are served when descriptors return, with
  nothing restarted. A request whose file cannot be
  opened is answered 500 with `[crit] open() "<path>" failed (24: Too
  many open files)`; trunk answered 404.
- **The control endpoint answers at the limit.** A process holds two
  descriptors in reserve: one is let go for an order's connection
  when the host has none to give (asked before the accept: macOS
  drops a connection whose accept failed), the other while a `reload`
  or `reopen` reads and opens files. `status`, `reload`, `reopen` and `stop` answer with
  the process out of descriptors, over the endpoint and by signal,
  for one process and for a master's fan-out to its hands. At trunk
  `lobo status` got no reply (`tests/shell/control_exhausted_e2e.lu`,
  red there at its `status`).
- **A process at its descriptor limit no longer ends.** wolf's
  runtime makes its readiness set at the first call that parks and
  asserts on the descriptors it asks for. lobo's first park was the
  first write to a slow client; when that came with the process at
  its limit the process ended (`epoll_create1 failed`; measured at
  trunk under `ulimit -n 32`: the ninth slow download). lobo now
  parks once at start. With `worker_processes` above 1 the master
  replaced such a hand; a single process stopped serving.
- **The start warning**, at start and at `-t`: `[warn] N
  worker_connections exceed open file resource limit: M`, the limit
  read from `/proc/self/limits` or a child shell's `ulimit -n`.
- **`worker_rlimit_nofile` is still refused by name.** wolf has no
  call that sets a resource limit. Its reason line now says where to
  set the limit instead.
- **Parity rows.** `tools/lobo-shell` drives both servers with one
  client (`tests/rig/climit.lu`) at each limit: 41 probes, 40 parity,
  1 named delta (22 and 21 at lobo#83). At trunk 17 are red.

Named deltas: lobo's line says `accept()` where nginx's says
`accept4()`; its `open()` line stops at the reason; an upstream
connection and a TLS connection being served are not counted against
`worker_connections`; a reload applies a new value to the running
processes; nginx prints the start warning only when `error_log`
admits a `warn`, lobo's stderr always.

Measured (the 16-cpu Linux host, linux x86-64, other lanes loading it to 14–24):
a process holds 20 descriptors at rest where trunk held 16 (the two
in reserve, the readiness set and its wake descriptor, which trunk
took at its first slow download) and 21 threads where trunk had 20;
4,820 kB resident at start (trunk in the same minute: 4,776) and
5,108 kB after 400,000 keepalive requests (trunk: 5,064). Membudget
24/24, the master flat at 4,356 kB. The gauntlet is green with 0 SKIP
lines under `taskset -c 0-3` (`logs/g-w1.log`,
364 corpus lane-runs). A parity set on the 16-cpu Linux host was refused by its own
validity rule (load 14 before the set); the runner VM's is in the PR.
Two descriptors, two threads and about 150 KB a parked download are
lobo#83's figures, not re-measured.

Not taken: a setting of the descriptor limit (`worker_rlimit_nofile`);
counters for refused and evicted connections in `/metrics`; lobo#81
and lobo#82.

## 2026-10-13 — built with wolf 0.2.29; no ceiling on parked downloads; `-s` by signal; `SIGUSR1` reopens; a master with no `control` hears its signals

Unreleased (trunk). lobo moves to wolf 0.2.29 / lupin 0.1.52 and takes
what that release changes for it. Contract and measurements:
lobo#83.

- **The pin.** wolf 0.2.29 (`6ffe7c6`), lupin 0.1.52 (`025428b`), from
  the release archives by digest, each checked twice. Zero diagnostics
  on both tiers and the gauntlet's verdicts unchanged at the pin
  commit. std moves for the first time since lobo#41, `14f0ab2` →
  `9e5bd6b` (wolf-std at 0.2.29), for `std.signal`; trunk's source
  built against either is the same bytes.
- **No ceiling on parked downloads** (wolf's wolf-lang#716, wolf-lang#713).
  Built with wolf 0.2.24 to 0.2.28, one lobo process served the body
  of at most `4·max(cpus, 2) - 1` downloads parked on slow clients
  (15 on 4 cpus); the next got its head and waited for one to finish.
  0.2.29's runtime grows its pool a worker per parked task.
  `tests/serve/parked_downloads_e2e.lu` holds 20 and then 32 slow
  downloads on 4 cpus and requires every body to start: 15 of 20 and
  15 of 32 against the same source built with 0.2.28 (red), all of
  them built with 0.2.29. What bounds a process now is the host's
  (README, Limits): two descriptors, two threads and about 150 KB a
  parked download; 900 were served in one process. Out of
  descriptors, new connections and the control endpoint wait
  unanswered with nothing logged, and answer again when a download
  ends; out of threads, a body waits and nothing stops. `stream_room`
  is unchanged and is now lobo's own margin.
- **The pid file's pid is `os_pid()`** (wolf-lang#126). lobo#80 read
  `/proc/self/status` or asked a child shell for `$PPID`; both are
  gone, on linux and macOS. The file's bytes do not change. The start
  notice reads `(pid N)`.
- **`-s` reaches a lobo with no `control` directive, by signal.**
  `lobo -s stop|quit|reload|reopen` sends the verb's signal to the
  pid in the pid file, as nginx's does, and exits 0 having printed
  nothing; trunk refused and exited 1. A stale pid and a pid file
  with no pid in it are nginx's two diagnostics, exit 1 (parity rows
  in `tools/lobo-shell`). With a `control` directive the endpoint is
  still used, because it answers. `status` and `control <verb>` still
  need it.
- **`SIGUSR1` reopens the logs**, as nginx's does: wolf 0.2.29 gives
  the signal a meaning (USER) and lobo listens for it.
- **A master with no `control` directive hears its signals.** With
  `worker_processes` above 1 and no `control` directive, the master
  never waited on its signal forwarder: it used a whole core and
  answered neither `kill -HUP` nor `kill -TERM` (measured at
  `af0fa41`: 500 cpu ticks in 5 s idle). Now 0 ticks, and a signal
  fans out to the workers. Found while testing `-s`.
- **Signals by name.** RELOAD, TERMINATE, QUIT, USER and UPGRADE are
  `std.signal`'s functions everywhere; through lobo#80 `shell.lu` wrote
  1, 2, 4, 7 and 8. A meaning's bit is permanent in wolf since 0.2.29
  and lobo writes none, nor any host signal number; the gauntlet's
  `signal names` step refuses one in `src/` or `tests/`.

Measured (the 16-cpu Linux host, linux x86-64, 4 cpus of 16 under `taskset`, load
2.4 to 4.3 from other work): parity at four workers, nginx ÷ lobo,
close **1.019x**, keepalive **1.002x** (bar 1.10); lobo ÷ trunk
0.999x / 0.991x. One process after 400,000 keepalive requests:
4.65 MB resident (trunk on 0.2.28 in the same minute: 4.54). Membudget
24/24, the master flat. An idle lobo of a master and four workers
makes about 2,100 system calls a second built with 0.2.29 (1,550 with
0.2.28): each process's signal wait reads its self-pipe every 5 ms.
The gauntlet is green with 0 SKIP lines
(`logs/g-h2.log`). Runner-VM parity: see the PR.

Not taken: lobo#81 (the proxy inside the loop; 0.2.29 removes the
pool limit that stood in the way of a proc per upstream exchange, and
the move is a lane of its own) and lobo#82 (nothing in 0.2.29 touches
its three deltas).

## 2026-10-12 — built with wolf 0.2.28; every server block served; a replaced worker at its generation; a flat master; a pid in the pid file

Unreleased (trunk). lobo moves to wolf 0.2.28 / lupin 0.1.51 and
fixes the four lobo findings from running lobo on PAX, each
reproduced on linux at trunk first and each under a test that is red
at trunk (`944edc1` on its own pin). Contract and measurements:
lobo#80.

- **The pin.** wolf 0.2.28 (`f71ece8`), lupin 0.1.51 (`f72e78d`),
  from the release archives by digest; std holds at `14f0ab2`
  (byte-identical builds against the archive's `98e1b7b`). Zero
  diagnostics on both tiers; none of 0.2.28's four new E1010 shapes is
  in lobo. `conn.sock_read` and its three private twins are gone: the
  reads are `net_read` again, which 0.2.28 places in the caller's
  region. The checked machine runs procs at 0.2.28:
  `cap_shape.lu` declares it; `budget_cap.lu` (its ledger units differ)
  and `body_join_kill.lu` (it met the runner's 60 s ceiling once) do
  not, and say why.
- **Every `server` block is served** (finding (a)). Through
  0.1.3 lobo bound the first plaintext and the first TLS `listen` of
  the whole configuration and routed every request in the first
  server. Now every distinct `listen` address of every server binds
  (the master hands every one down; `--listeners` tells a worker which
  descriptor is which), and a request is routed in the server nginx
  would choose: at the address the connection arrived on, the host's
  exact `server_name`, then the longest leading wildcard (`*.x`,
  `.x`), then the longest trailing one (`x.*`), else that address's
  `default_server`, else the first server there. Nine new
  differential rows hold this byte for byte against the pinned nginx
  (eight red at trunk); `vhost_e2e.lu` holds two ports and names on
  one, a reload that moves a name, and two workers. The dry-run picks
  the same server (`host-match`, `default-server`, `only-server`);
  two corpus probes now name a different server than before, the one
  nginx would. Named deltas: `client_max_body_size`,
  `large_client_header_buffers`, `memory_budget`, `tcp_nodelay`,
  `access_log` and `metrics` are still read from the first server only
  (warned at `-t` and at start); a regular-expression `server_name`
  never matches (warned); a reload opens no new address.
- **A replaced worker starts at its master's generation** (finding
  (b)): `--generation`/`--generation-id`; trunk brought it
  back at 1. If the file was edited without a reload since, the
  replacement serves the file and says so in a `warn` line (nginx
  hands it the master's copy: a named delta).
- **The master stays flat** (finding (c)): its pass runs in a
  region and its worker table is stored in place. Four idle workers,
  five minutes: +340 KB a minute at 0.2.27 and +259 at 0.2.28 before,
  0 after. With a reload every 10 s it grows about 21 KB a reload
  (trunk on 0.2.28: about 92), bounded by the reloads. A membudget row
  holds it (392 KB in 60 s at trunk, 0 after).
- **The pid file holds the pid** (finding (d), wolf-lang#126):
  `<pid>\n`, so `kill -HUP "$(cat logs/lobo.pid)"` works. 0.2.28 has
  no `os_pid`; lobo reads `/proc/self/status` (linux, PAX) or asks a
  child shell for `$PPID` (macOS). Clients derive the control endpoint
  from the configuration; a `control` on port 0 rides a second line.
  The master's status rows name each worker's `pid=`.

Measured (the 16-cpu Linux host, linux x86-64, 4 cpus of 16 under `taskset`, load
2.2): parity at four workers, nginx ÷ lobo, close **1.026x**,
keepalive **0.981x** (bar 1.10); lobo ÷ trunk 0.990x / 1.003x. One
process after 400,000 keepalive requests: 4.98 MB resident. The
gauntlet is green with 0 SKIP lines (`g-ga10.log`).
Runner-VM parity: see the PR.

Not taken: lobo#68's remaining levers, lobo#72. Drafted for filing
(the orchestrator's): a proxied request to a silent upstream holds its
whole process for `proxy_read_timeout`.

## 2026-10-11 — lobo 0.1.3: the release stamp, the entry derived from the commits, the release measured against 0.1.2

- **The entry was derived from the commits.** Eleven pull requests
  lie between `v0.1.2` and the release tree (#58 to #61, #63, #64,
  #70, #71, #73 to #75). This file had a lane entry for lobo#59 to lobo#73
  and none for lobo#74 or lobo#75, so the two below were written here from
  their commits and pull requests, and `## 0.1.3` names all eleven.
  The pin does not move: wolf 0.2.27 (`0ddda6b`), lupin 0.1.50
  (`32b970d`), std `14f0ab2`, staged on the 16-cpu Linux host from the release
  archives by digest (`5e17eebe…`, `e2867a35…`, each read twice).
- **The release stamp**: `src/wolf.pkg`, `release_version`, the wire
  token and the four `version_text.lu` literals to 0.1.3 in one
  commit (`847882f`), the channel `""`; the version lines in the
  README and GETTING-STARTED. The README's known-issues line still
  listed lobo#48 to #52 and #55, all fixed since lobo#60 and lobo#63; it now
  lists what is open. The reel (`demo/reel/`) is left at its 0.1.2
  rehearsal: its preflight needs `REEL_LOBO_VERSION=lobo/0.1.3` once
  Homebrew serves 0.1.3.
- **The gauntlet at the stamp** (`847882f`, the 16-cpu Linux host): GREEN, exit 0,
  338 corpus lane-runs, no skip line.
- **The archive is the workflow's, not a dev box's.** The same tree
  built on the 16-cpu Linux host and on the release workflow's linux runner gives
  two different binaries (text 1,694,252 and 1,689,698 bytes; the
  archives 3,971,528 and 3,630,468): the release tier links with the
  host's C toolchain (GCC 16 and LLD 23 on the 16-cpu Linux host, Ubuntu's GCC 13 on
  the runner). The gates below were run on the workflow's archives
  from the rehearsal (run 38155997579, `847882f`: linux
  `cb58f70e…`, 3,630,468 bytes; macOS `22427a80…`, 3,448,862 bytes;
  0.1.2's were 3,328,968 and 3,240,415), and the release entry says
  which binary each figure is from.
- **The gates on the workflow's binaries.** linux (the 16-cpu Linux host) and macOS
  arm64 (the M5 Pro laptop), each on the binary unpacked from its archive: the
  dist smoke (`-v` against `BUILD`, `-t`, the stock page
  byte-compared, the `Server` header, `-s stop`) green; the four
  split-scalar shapes answered with every pid kept;
  `tools/lobo-membudget` 23/23 on each. `tests/http/scalar_fuzz.lu`,
  `split_scalar.lu` and `tests/serve/split_scalar_e2e.lu` are source
  tests and ran from the tree on the 16-cpu Linux host (seven lane-runs green); on
  macOS they run in CI's gauntlet.
- **Against 0.1.2, measured.** Memory, the upgrade, the 45
  configurations and the parity set against the `v0.1.2` tree are in
  `## 0.1.3` and `docs/PARITY.md`. The four request shapes of
  `tests/serve/split_scalar_e2e.lu`, sent to the packed binaries: the
  0.1.2 binary exits (status 134) with one process and replaces its
  workers with two, on linux and on macOS; the 0.1.3 binary answers
  400, 404, 400 and 400, keeps every pid and logs no worker exit.
- **wolf-lang#713, measured.** The issue's program, built with the
  pinned wolf on the 16-cpu Linux host, times out at 8 connections on one cpu and at
  16 on four, as the issue says. lobo held to one cpu and to four,
  with one process, `worker_processes 1` and `worker_processes 2`:
  idle keepalive connections and half-sent requests up to 256, and
  parked downloads up to 128, each left a new request answered
  within 3 ms and `lobo status` within 50 ms (84 rows, the 16-cpu Linux host
  build of this tree). Parked downloads past
  `4·max(cpus, 2) - 1` wait for a pool worker and then complete (16
  opened on one cpu: 7 bodies started, the other 9 completed once
  those were read).
- **Found, not fixed, and not in an issue yet: a proxied request
  holds its serving process.** One request to an upstream that
  accepts and never answers held a one-process lobo for the whole
  `proxy_read_timeout` (60.1 s at the default, 3.0 s when set to 3 s):
  48 of 49 static GETs sent meanwhile timed out at a 1 s deadline,
  and `-s stop` was not obeyed inside 10 s. With `worker_processes 2`
  the other worker answered 12 of 12. 0.1.2 gives the same numbers.
  It is named in `## 0.1.3` and in the README's limits.
- **The prediction** (`dcee25a`): right on the sections, the
  workflow needing no change, the memory figures, both speed ratios
  and the upgrade path; wrong that a client would see refused
  connections across a prompt stop and start (one failed request in
  four runs, two on each build), that
  `docs/CAPABILITIES.md` and the reel would move (a dated transcript
  and a rehearsal record; left), and silent on the README's stale
  known-issues line and on the proxy.

## 2026-10-11 — the request path slices client bytes only on code-point boundaries

- **The fault.** lobo held a request's bytes as a `str` and sliced at
  byte offsets it computed. A slice that lands inside a multi-byte
  scalar faults (`[mem.str.get]`), and the fault ended the worker.
  Six sites were fixed, four on the request path and two in the
  proxy's upstream body readers (those two by inspection).
- **The fix.** Each slice goes through `str.get` or a byte walk. An
  input the grammar forbids is the 400 it always was meant to be,
  with the connection closed; a well-formed request is served as
  before. Commits `06bb735`, `5253aeb`, `9ad11c4`; the `.wolfi`
  hashes in `b256d2e`.
- **The tests** (`7cdd901`): `tests/http/split_scalar.lu` (the
  shapes), `tests/http/scalar_fuzz.lu` (two-, three- and four-byte
  scalars spliced at every offset of every seed, 1,881 runs, on
  native, checked and lupin) and `tests/serve/split_scalar_e2e.lu`
  (a server takes each shape and still answers a clean request).
  Each traps at `20a952b` and passes at the fix.
- Not a wolf defect: `str` slicing is defined to fault off a
  boundary, and `str.get` is its recoverable twin.

## 2026-10-11 — the request parser in one walk (lobo#68)

- **Three levers, each its own commit, measured alone** (user
  instructions a keepalive request, one process, the 16-cpu Linux host): the head
  cut finds the blank line in one byte walk (`12ef27e`, 18,046 →
  17,016); `parse_request` walks the head once with no line split
  (`f769541`, → 16,207); the serving step takes the pass's clock
  (`409f1d0`, `20a952b`, → 15,866). nginx: 13,598. System calls a
  request are unchanged (3.04 keepalive, 6.08 a connection per
  request).
- **Two equivalence tests** hold the new parser to the old one
  (`tests/http/parse_walk_equiv.lu`, `parse_walk_rows.lu`: 92,231
  and 3,501 cases).
- **Parity** at four workers on one runner VM (run 38122969213):
  connection-per-request 1.030x, keepalive 0.913x.
- **lobo#72** was not reproduced in 300 loaded rounds; its one
  capture points at a stall in the runtime, not at a wait in lobo's
  loop. An idle lobo makes 1,727 system calls a second against
  nginx's 23, nearly all the runtime's (wolf-lang#710).

## 2026-10-11 — the pin at 0.2.27; the file memo (lobo#67): one stat a request where there were four file calls; keepalive at four hands inside the bar on every host measured

- **The pin: wolf 0.2.27 (`0ddda6b`), lupin 0.1.50 (`32b970d`), std
  holds at `14f0ab2`.** Archives by digest (`5e17eebe…`,
  `e2867a35…`); nothing refused, zero diagnostics on both tiers, no
  local name among the seventeen new prelude names, no manifest
  change. 0.2.27's archive carries a `std/` of its own (wolf-std
  `87ba162`): lobo stages named members and its own std pin, and CI
  builds `wolf` from source, so no mixed tree arises
  (`wolf-toolchain.toml` says what to do if that ever changes); lobo
  built against either tree is byte-identical. The pin alone, same
  source, on the 16-cpu Linux host (`taskset -c 0-3`, 4 × `ab -c 8`, the parity
  file; counts, so the box's load does not move them much):

  | | wolf 0.2.26 | wolf 0.2.27 |
  |---|---|---|
  | user instructions a request, keepalive (1 process / 4 hands) | 19,677 / 21,431 | **18,290 / 19,867** |
  | user instructions a request, connection-per-request | 19,590 / 21,819 | **18,271 / 20,417** |
  | syscalls a request, keepalive / connection (1 process) | 6.05 / 9.08 | 6.05 / 9.09 |
  | RSS growth a keepalive request / a connection | 4.9 / 70 B | 4.6 / 67 B |
  | RSS after 400,000 keepalive requests | 6.1 MB | 6.0 MB |
  | release binary (text) | 12,804,744 B (1,661,106) | 13,495,664 B (1,667,954) |

  wolf-lang#649's arena is worth about 7 % of lobo's user instructions on
  both shapes, not the 10–13 %
  predicted (lobo#71's regions had already taken what the arena's lock
  cost on this path). On a CI runner VM the pin alone reads nginx ÷
  lobo **1.090x** keepalive and **1.062x** connection-per-request at
  four hands, against 1.173x and 1.076x for the 0.2.26 tree beside it
  (run 38112700746): keepalive inside the bar by a hair, on one VM.
  The memory gate holds (22/22; 4 KB, 228 KB, 0).
- **lobo#67: the file memo.** A static file cost four file calls a
  request (open, fstat, read, close), as it does nginx. A small
  file's bytes are now kept, per hand, beside the identity `fs_stat`
  answered for its path, and a request for a kept file makes ONE
  call, a stat by path: when the path still names a regular file with
  the same device, inode, size, modification time and status-change
  time (to the nanosecond), the body is the kept bytes and the
  response is one `writev`. Anything else takes the old path,
  unchanged. So a file replaced by a rename, truncated, grown,
  rewritten in place, deleted, made unreadable (the status-change
  time moves; the open then answers 403) or swapped for a symlink to
  another file is seen on the next request, as nginx at its defaults
  sees it. What one stat record cannot tell apart is two contents
  written inside one timestamp tick, so a file is admitted only when
  it has been unchanged for three seconds; the fill reads through a
  descriptor between two stats that must agree. Bytes rather than an
  open descriptor: a descriptor still needs the path stat (a
  permission change, a rename and a deletion are invisible through
  it) and then a read, and pins a deleted file's blocks.
  - *The bound and the eviction.* 256 direct-mapped slots of at most
    32 KiB a file, inside the memo region's 1 MiB, at which the whole
    table is let go (as the head memo always was); dropped at every
    reload that takes. A path is admitted on its second miss in a row
    for its slot, so a cold walk over many files pays no extra stat,
    and an entry is displaced at most once a second.
  - *What is served from it.* GET and HEAD of a regular file of at
    most 32 KiB with no `Range`, over plaintext, with no memory
    budget. Ranges, TLS, budgeted locations and larger files take the
    old path.
  - *Named limits.* The admission rule needs the file's timestamps
    and the process's clock to be one clock (a network filesystem
    whose server runs more than three seconds ahead, or a wall clock
    stepped back by more, reopens the same-tick window); a filesystem
    with no status-change time is never admitted; and a file being
    rewritten through a shared `mmap` moves its times when the kernel
    first sees the page dirtied, not at every store, so it can be
    answered from bytes as old as the writeback interval. Publish a
    file by writing beside it and renaming.
  - *Counted* (the 16-cpu Linux host, one process and four hands, `strace -c` by
    difference of two drives; the CI runner agrees: 3.24–3.27 against
    nginx's 6.14 on keepalive, 7.37 against 10.13 on
    connection-per-request, runs 38114237409 and 38115586226; the
    box had other lanes building on it, so the microseconds are as
    taken, one server after another):

    | | the pin alone | lobo#73 | nginx |
    |---|---|---|---|
    | syscalls a keepalive request (1 / 4) | 6.05 / 6.31 | **3.04 / 3.25** | 6.03 / 6.16 |
    | syscalls a connection-per-request request | 9.09 / 9.94 | **6.08 / 7.12** | 10.00 / 10.13 |
    | user instructions a keepalive request | 18,290 / 19,867 | 18,070 / 19,717 | 13,599 / 13,672 |
    | user instructions a connection-per-request request | 18,271 / 20,417 | 18,226 / 20,421 | 14,321 / 14,418 |
    | CPU a keepalive request (user + system) | 4.67 / 5.62 µs | **3.83 / 4.85 µs** | 4.42 / 5.38 µs |
    | CPU a connection-per-request request | 7.35 / 11.10 µs | **6.60 / 10.30 µs** | 8.65 / 10.50 µs |
    | RSS growth a keepalive request | 4.6 / 5.4 B | **0.7 / 0.9 B** | 0 |
    | RSS after 400,000 keepalive requests | 6.0 MB | **4.6 MB** | 3.7 MB |

    Three syscalls fewer, as predicted. User instructions did NOT
    fall the 8–14 % predicted: the four runtime calls the memo
    removes were cheap in instructions and dear in kernel time, and
    the one that replaces them, `fs_stat`, builds a twenty-word list
    a push at a time (about 1,700 instructions, 9 % of a request;
    wolf-lang#690). The first build of the memo cost 5 % MORE
    instructions than the pin; folding the URI instead of the whole
    path, once, and reading the clock once took that back
    (`req_mark`, `head_warm_at`). The runtime's 4 bytes per `fs_open`
    (wolf-lang#661) stop accruing on a kept file.
  - *Held by* `tests/serve/file_memo.lu` (the table's states against
    a real filesystem: off until on, a mark on the first miss, a
    young file refused for a second, an aged one admitted and hit;
    seven changes each ending a hit; two paths in one slot) and
    `tests/serve/file_memo_e2e.lu` (the same seven changes between
    two requests, two of them on one keep-alive connection, then
    again three seconds on; HEAD and If-Modified-Since on a kept
    file; a reload that moves `root`): one list of requests and
    expected answers against the pinned nginx, lobo's debug tier and
    lobo's release tier. A memo that skips the comparison is red in
    both, on linux and macOS (run **38117753437**: the unit
    test at its in-place rewrite, the server test at the same change
    on its keep-alive connection).
- **The memory gate takes both paths on purpose.**
  `tools/lobo-membudget` ages its files four seconds, so the three
  flat rows run with the memo (0 KB, 72 KB, 0 KB where the pin read
  4, 228 and 0), gains a fourth (4,000 requests for a kept 16 KiB
  file: 0 KB), and drives its body differential on a 48 KiB file,
  over the memo's bound, so the per-response region is still what it
  measures. 23/23.
- **A body proc never outlives its join** (the lane's survey for
  wolf-lang#665). lobo has no channel and no send (the two replay
  tests send the literal `1` on a `channel[int]`), so #665's shape
  is absent. Its neighbour is not: `budget.run_small` and
  `run_stream` spawn a proc with a path and a head built in the
  request's region and join it with a 600 s patience; on that arm
  the helper returned with the proc alive, and wolf does not refuse
  a `spawn proc` argument whose bytes live in a region the proc can
  outlive (0.2.27 prints the freed bytes, with or without a helper:
  filed as wolf-lang#678). Each write the proc makes is bounded by
  the socket's 60 s budget, so the small body's proc cannot live
  600 s, and the streamed body's reads its path only in its first
  statement: no freed byte was reachable in practice, but that was
  arithmetic and statement order, not a rule. Both helpers
  now kill and JOIN the proc on that arm (`budget.end_body`). The
  join is the point: on native and release a killed proc parked in a
  read comes back and runs on to its next park (wolf-lang#683;
  lupin runs nothing, as the spec says), which also corrects a
  sentence in `stream_kill`. Witness
  `tests/serve/body_join_kill.lu`. The other spawns take integers
  (`sig_forwarder`, `stream_body`) or strings of the process's own
  lifetime (`acme.daemon_start`). #660's shape: every `in life` and
  `in memo` call takes scalars, bytes it copies and does not keep
  (`carry_put`), or strings built inside the block; the memo's two
  new blocks build the path and the body inside `in memo`.
- **Parity (nginx ÷ lobo; 1.10 or under is the bar).** Keepalive at
  four hands is inside the bar on every host measured, with the pin
  alone beside it on the same box each time:

  | host | hands | keepalive: lobo#73 (the pin alone) | connection-per-request: lobo#73 (the pin alone) |
  |---|---|---|---|
  | CI runner VM, run 38114237409, load 1.83 | 4 | **0.918x** (1.101x) | **1.022x** (1.069x) |
  | CI runner VM, run 38115586226, load 1.77 | 4 | **0.934x** (1.113x) | **1.031x** (1.075x) |
  | CI runner VM, run 38116620581, load 1.64 | 4 | **0.927x** (1.094x) | **1.038x** (1.067x) |
  | CI runner VM, run 38116627609, load 1.58 | 4 | **0.914x** (1.097x) | **1.027x** (1.060x) |
  | CI runner VM, runs 38115586226 and 38116627609 | 2 | **0.821x, 0.842x** (1.079x, 1.076x) | **0.964x, 0.965x** (1.005x, 1.006x) |
  | CI runner VM, the six one-hand cells | 1 | 0.808x–0.894x (1.004x–1.072x) | 0.702x–0.723x (0.808x–0.831x) |
  | the 16-cpu Linux host, four of 16 cpus, load 2.4 and 2.3 at the start, other lanes building | 4 | **1.025x, 1.004x** (1.104x, 1.097x) | **1.026x, 1.015x** (1.067x, 1.038x) |
  | the 16-cpu Linux host, load 2.4 at the start | 2 | **0.955x** (1.086x) | **0.969x** (0.999x) |
  | the 16-cpu Linux host | 1 | 0.895x–0.904x (1.051x–1.053x) | 0.806x–0.820x (0.882x–0.895x) |

  Every set is five interleaved pairs, three fresh servers a pair
  (this branch, the pin alone, nginx) on one box. Two sets were
  refused and are not rows: a two-hand set on one runner VM (the
  oracle's own spread, 1.167) and a two-hand set on the 16-cpu Linux host (the
  box's load, 5.04). The pin alone, against the 0.2.26 tree on a
  fifth VM (run 38112700746): 1.090x and 1.062x, where 0.2.26 read
  1.173x and 1.076x. macOS was not measured (the gauntlet runs there
  in CI; no parity set was taken).

- `sock_read` stays: `net_read` copying into the caller's region is
  on wolf-lang trunk and not in 0.2.27; `src/conn/conn.lu`
  carries a dated note naming the pin that removes it.
- Tools: the bench file ages four seconds before a drive
  (`lobo-parity`, `lobo-syscalls`, `lobo-profile`,
  `lobo-prefork-bench`), because a file written a moment ago is
  served the old way; the CI parity leg takes `parity_n` (a list of
  hand counts, one set each on one VM).
- Found on the way: `tests/serve/carry_e2e.lu` is red about
  one run in ten on a loaded box at lobo#71's code as at this head
  (22 green of 25 at each): a `status` asked before the last close
  is counted, fixed here by asking until it settles; and a server
  that stops answering its control socket (one hang in 40 runs at
  the pin, the test parked in `status`, the control connection never
  accepted), not located and filed as lobo#72.
- lobo#68 (parsing, the loop's bookkeeping, head and route) was not
  taken: three rewrites, each with its own profile. What the memo
  took from it on the way is `classify` on a kept file and most of
  `head_warm`'s fold (6.1 % of user instructions → 2.7 %).

## 2026-10-10 — the returned memory (lobo#66), one owner for the renewal daemon (lobo#69)

- **lobo#66: a serving lobo's memory is flat.** Through lobo#70 the
  serving loop built everything in a region that lives as long as
  the process: 2,060 bytes of RSS a keepalive request, 9,940 a
  connection, 4.3 KB an idle pass (819 MB after 400,000 requests;
  about 1.5 GB a day with no client). Now a pass of the loop runs in
  `region pass` and a connection step in `copy region step`
  (`src/main.lu`), both freed at their closing brace, and what the
  loop keeps is stored in place: the connection table is compacted by
  index every pass and never rebuilt, a generation's counts are index
  stores, a connection's unserved bytes are kept as bytes in a buffer
  from a pool, the head-and-date memo lives in a region that is let
  go when it passes 1 MiB, and a request reads the memo and the
  resolver and hands back what it would have stored
  (`serve.MemoUpd`, `serve.StepOut`). Measured on the 16-cpu Linux host (linux
  x86-64, `taskset -c 0-3`, 4 × `ab -c 8`, the parity file):

  | | lobo#70's trunk | lobo#71 |
  |---|---|---|
  | RSS growth, a keepalive request (1 process / 4 hands) | 2,060 / 3,515 B | **4.6 / 6.6 B** |
  | RSS growth, a connection | 9,940 / 12,386 B | **70 / 63 B** |
  | minor faults, a keepalive request | 0.503 / 0.858 | **0.0011 / 0.0015** |
  | minor faults, a connection | 2.42 / 3.02 | **0.009 / 0.016** |
  | idle 20 s, no connection / 32 kept alive | 344 / 1,024 kB | **0 / 0 kB** |
  | RSS after 400,000 keepalive requests | 819 MB | **6.0 MB** |
  | CPU a request, keepalive (1 / 4) | 5.30 / 6.85 µs | **4.65 / 5.85 µs** |
  | CPU a request, connection-per-request (1 / 4) | 9.65 / 14.20 µs | **7.15 / 10.85 µs** |
  | user instructions a request, keepalive (1 / 4) | 19,730 / 22,240 | 19,650 / 21,340 |

  What is left is the runtime's and is filed: its file table takes 4
  bytes per `fs_open` and its socket table about 57 bytes per accepted
  connection, and neither reuses a slot (wolf-lang#661, measured with
  no lobo code). No wire behaviour changes: the corpus, the
  differential and the control rows hold as they were.
- **The memory gate can fail.** `tools/lobo-membudget`'s named skip
  ("full O(1) is upstream-gated — wolf-lang#191", printed on every run
  since `206f5ab` and never red; #191 closed on 2026-09-13) is three hard
  rows: RSS growth under 512 KB over 4,000 keepalive requests, under
  512 KB over 2,000 connections, under 128 KB over 10 idle seconds
  with 16 connections attached. Red at trunk's code on linux and
  macOS (80 MB, 64 MB, 320 KB; run 38081745433), green after
  (about 100 KB, 180 KB, 0). `docs/BUDGET.md` says what may still grow
  and what bounds each.
- **Socket reads no longer land in the process root.** wolf 0.2.26's
  `net_read` places its bytes in the root arena whatever region is
  open (wolf-lang#374), so a region around a step returned everything
  but the request it read. Every read on a serving path goes through
  `conn.sock_read` (`net_read_bytes` + `str_from_utf8`: the same rows,
  the bytes in the caller's region).
- **lobo#69: one process owns the renewal daemon.** Under
  `worker_processes N` every hand ran its own `cert auto` flow, so N
  hands placed N orders for one certificate (two loud failures in 7 s
  against a silent CA with two hands; against a CA that issues once,
  the hand that lost the race never took the certificate up and three
  of six handshakes were answered without it). The daemon now runs in the single
  process or in hand 1; the other hands serve the http-01 challenge
  as before and take a new certificate up from the store, which they
  look at once a second. `tools/lobo-acme` gains the two cases, red
  on the code before the fix (run **38086265653**) and green after.
- Found on the way and filed: wolf-lang#660 (under `in r { f(mut
  outer, s) }` a callee can keep a string built in the enclosing
  region block; every compiler tier then reads freed bytes, lupin
  traps), wolf-lang#661, wolf-lang#662 (a spawned, monitored and
  joined proc leaves about 280 bytes: what a budgeted response still
  costs), and lobo's numbers on wolf-lang#374.
- Parity (nginx ÷ lobo, bar 1.10): three valid sets on three CI runner VMs, trunk beside this branch on each (runs 38085780224, 38088570687, 38089299844), at four workers: connection-per-request **1.104x, 1.062x, 1.075x** (trunk 1.211x, 1.125x, 1.134x) — inside the bar on two VMs, four thousandths outside on the third; keepalive **1.130x, 1.082x, 1.111x** (trunk 1.247x, 1.144x, 1.196x) — inside on one, outside on two. On a quiet 16-cpu Linux host, four cpus: 1.142x → **1.034x** (met there) and 1.263x → **1.130x**; at one process 1.142x → 0.929x and 1.210x → 1.099x. The connection-per-request shape is at the bar; keepalive is not yet.
- Left for the next lane: lobo#67 (the static file's four calls a
  request). At 0.2.26 a path stat is two calls (`fs_size`,
  `fs_modified_ms`) and answers neither the inode nor the kind, so a
  memo validated by it could serve a replaced file; the one-call
  `fs_stat` record with the inode is in wolf-lang trunk and
  arrives with the next pin.

## 2026-10-10 — the open two (lobo#62, lobo#65), and the gap after wolf-lang#649: kernel time, from memory never returned

- **lobo#62: `worker_shutdown_timeout` ends a streamed response on
  time.** A stream parked in a write to a slow client could not be
  reached by the 1 ms budget the loop armed at the timeout (a budget
  rules a write that begins after it, `[os.net.io]`), so the abort
  waited for the kernel to call the socket writable: 26.8 s after a
  2 s timeout with a 32 KB/s reader, 13.8 s at 64 KB/s (a third of
  the 2.6 MB loopback send buffer each time), never for a client that
  reads nothing; the pinned nginx's old worker is gone after 2.15 s.
  The loop now starts each stream itself and keeps its proc and its
  file in a slot (`budget.StreamSlot`); at the timeout it kills the
  proc, waits for it, closes socket and file and retires the row as
  aborted: `age-ms=2005` (release), 2030 ms for the client that reads
  nothing. Every stream line carries an id the loop minted, so a late
  line cannot be read as a newer stream's. Witnesses:
  `tests/serve/stream_abort_e2e.lu` and control-differential row 8
  (nginx beside lobo), red at `6f4920c` (CI run 38077091798;
  `corp-red-corp.log`, `rig-red-ctl.log`) and
  green from `31614a8`.
- **lobo#65: an ACME transaction no longer holds the serve loop.**
  The renewal daemon runs in one proc beside the loop
  (`acme.daemon_start`), owns the issuance flow, and reports `acme
  issued` / `acme failed <why>` down the stream pipe. A static GET
  sent while a transaction waits out a silent CA answered in 5006 ms
  at trunk and answers in under 10 ms now (`acw-trunk.log`,
  `acw-head.log`). The acme rig gains the wedged-CA case
  (`tests/rig/wedge.lu`: a CA that takes the dial and never answers),
  red at `edc2a16` (CI run 38077177455, 5005 ms) and green from
  `90a8e13`; its coexistence case is green under `taskset -c 0`,
  `0-3` and all cores and on macOS. The daemon takes one place in the
  stream room. A host with no stream pipe keeps the tick in the loop
  and says so at start.
- **The profile on wolf-lang trunk (`76436101`, wolf-lang#649; the 16-cpu Linux host, four
  cpus for server and generators).** lobo spends 16,990 user
  instructions a keepalive request (19,564 at the 0.2.26 pin) against
  nginx's 13,605, and makes the same system calls as nginx (6.06
  against 6.04 a request; 9.14 against 10.00 a connection on close).
  The gap is KERNEL time (0.90 of the 1.23 µs at four hands on
  keepalive), and it is page faults: lobo's memory grows 2,054 bytes a
  request and 9,941 a connection and is never returned (816 MB after
  400,000 requests; 4.3 KB every idle pass), where nginx faults
  nothing. With malloc's heap on huge pages (no code change, the same
  bytes retained) nginx ÷ lobo moves 1.192x → 1.118x on keepalive and
  1.138x → 1.081x on close at four hands. Six levers are ranked with
  bounds in docs/PROFILE.md and filed: lobo#66 (the memory), lobo#67
  (the four file calls a request), lobo#68 (parsing, head and route,
  the loop's bookkeeping), wolf-lang#654 (`str_find`). The bar (1.10)
  is not met by this lane and no serving-path code was changed for it.
- Also filed: lobo#69 (under `worker_processes N` every hand runs its
  own issuance), wolf-lang#655 (`List[Proc[T]]` and `spawn proc
  module.f` refused where their wrappers compile), wolf-lang#656 (a
  parked write can only be ended by a kill).
- Gauntlet GREEN on the 16-cpu Linux host at `0374b1c` (corpus 318/318, four more
  lane-runs than trunk, all this lane's; control 20/20, one more row;
  the same 2 named SKIP lines; `g-head1.log` 02a58dca…). CI green on
  linux and macOS at `45b7052` (run 38078339632).

## 2026-10-09 — the pin at 0.2.26 (nothing refused; the runtime moves the binaries); the manifest governs src/ with its capabilities; the ACME daemon schedules from the clock after its step

- **The pin moves to wolf 0.2.26 (`89dc139`) / lupin 0.1.49
  (`f516a5f`); std holds at `14f0ab2`.** Taken from the release
  archives by digest (linux x86-64 `05acdc5e…` and `84911a35…`; macOS
  arm64 `8ea7ef3b…` and `ad188d58…`), members by name in
  `wolf-toolchain.toml`. 0.2.26 carries five compiler changes (the
  byte surface, the papercuts, the descriptor map and pipe,
  `copy region` and P0 #618, the derived capabilities) and
  ten new prelude names, none of which lobo declares. std was
  re-derived first (B151): trunk's source at 0.2.26 against `14f0ab2`
  and wolf-std trunk `0f74ec5` builds with zero diagnostics on both
  tiers and gives byte-identical binaries, so the std pin holds.
  Measured on the 16-cpu Linux host at one tree (trunk's source, `92d860f`):

  | | wolf 0.2.25 | wolf 0.2.26 |
  |---|---|---|
  | release binary | `95efcac4…`, 12,454,344 bytes | `3085ddcf…`, 12,783,576 bytes |
  | release, debug info and build-id stripped | `0234cd40…`, text 1,634,846 | `583b0e95…`, text 1,640,810 (+5,964, +0.36 %) |
  | a second release build | — | `3085ddcf…`, the same bytes |
  | debug binary (one checkout path) | `7abf7aa0…` | `29ed1a6d…` |
  | the same at std `0f74ec5` | — | `29ed1a6d…` / `3085ddcf…`, the same bytes |
  | diagnostics, both tiers, `--error-limit=0` | 0 | 0 |

  The growth is the runtime, not lobo's code: `libwolf_rt.a` was
  rebuilt (the byte surface routes descriptors 0–2 through the host's streams under
  `print`'s lock, the descriptor map adds the spawn-with-map and pipe symbols; the
  crate's hash, and so every runtime symbol's mangling, changed).
  `builds-trunk.log` 57a3ccdc….
- **The manifest moves to `src/wolf.pkg` and declares
  `capabilities: [env, exec, fs, net]`** (the derived capabilities met). `wolf
  build` reads the manifest beside the entry, and lobo builds
  `./src/main.lu`, so the root `wolf.pkg` governed no build and
  `wolf audit --ci` refused it ("the package root has no wolf source
  files"). Beside the entry it governs both tiers: with no
  capabilities both are refused with one E1504 per capability, with
  any one of the four dropped both are refused naming it, with all
  four the build is clean (`mf.log` 46ea177b…, the release refusals appended).
  The gauntlet's manifest step now runs `wolf audit --ci --dir src`.
  `docs/CAPABILITIES.md` argues each capability call by call (fs 87
  calls, net 156 and six import reaches, exec 11, env 4; of the std
  modules lobo imports only `std.net` and `std.x.tls.client` reach
  anything, `net`). The move changes no release byte (`3085ddcf…`
  both ways) and no `.wolfi`; the debug binary's bytes move (same size)
  because every file index shifts by one and the debug tier names its
  per-file path symbols `_W.site.<file index>`
  (`mfd.log` 1cee4cad…; the build interns the
  manifest into the source map before the entry).
- **The ACME daemon schedules from the clock after its step**
  (`src/acme/flow.lu`). `tick` scheduled the next action from the
  pass's `now_ms`, read at the top of the pass, before its wait (up to
  250 ms) and before the step, which blocks in its CA transactions up
  to each one's deadline. So the authz poll that must leave the CA
  800 ms to dial back the challenge ran early (623 ms after the
  challenge POST in one trace), straight into the CA's validation, and
  after an attempt that blocked the backoff the error line promises was
  never waited: the retry fired at once into a CA still busy. Found because the macOS gauntlet went red at 0.2.26
  on the acme rig's coexistence case (CI runs 37976767680,
  37978554212, 37981049172; traces from two diagnostic runs on a
  throwaway branch, 37993340947 at 0.2.26 and 37993343981 at 0.2.25,
  where the same first-attempt deadlock appears but resolves inside the
  5 s transaction deadline). Witness `tests/acme/tick_clock.lu`: a CA
  that takes the connection and never answers; RED before the fix (the
  second tick retried at once, 10 s), GREEN after
  (`tickw.log`). With the fix the macOS case is
  green in CI (run 37995891208) and in three diagnostic repeats at
  0.2.26 (run 37995901836), where every first attempt now validates. Linux never showed the red, under
  any of `taskset -c 0`, `0-1`, `0-2`, `0-3`, `0-15` at either pin
  (`acmets.log` 633e111b…). What remains is filed
  as lobo#65: each ACME transaction still blocks the serve loop up to
  its deadline, and the rig's coexistence case is a timing race.
- **The gauntlet, on the 16-cpu Linux host** (strict env,
  `WOLF_PAIRING_REQUIRE_SIBLING=1`, stdout and stderr together, mask
  SigBlk 0x10000 / SigIgn 0x7): trunk at 0.2.25, the pin commit
  `468ffac` and the manifest head `17ade8e` at 0.2.26 are all GREEN
  with the same counts: corpus 313/313 lane-runs, control 19/19,
  signal 21/21, prefork 38/38, membudget 17/17, resolver 9/9, the
  differentials, dryrun, metrics, replay, TLS, ACME and dist green, the
  census clean, and the same two named SKIP lines (signal's linux-only
  header, membudget's wolf-lang#191 gate). `g-before.log` e7a4bbf2…,
  `g-pin.log` adae4323…, `g-head.log` ca698bc6…. At the ACME fix
  (`389de6f`) the corpus is 314/314 (the new witness) and every other
  count is the same (`g-head2.log` d480a151…).
- **membudget**: retention **20 / 20 KB a request** (plain / capped)
  at both pins; growth plain 8028 / 8052 KB at both, capped
  8268 / 8220 -> 8264 / 8216 KB.
- **The stream-cap witness** under `taskset -c 0`, `0-3` and `0-15`,
  against both binaries, at both pins: twelve of twelve green, rooms
  4 / 10 / 46, the same bodies started (3/3, 9/9, 45/45; 7/12, 15/20,
  63/68). `cap-before.log` a26f0079…, `cap-pin.log` b269677f….
- **Runner parity** (run 37979191081, two trees on one VM, VALID):
  0.2.26 ÷ 0.2.25 is **1.001x** close and **0.999x** keepalive at
  N = 4; the bar stays NOT MET (nginx ÷ lobo 1.153x / 1.254x on this
  slow VM). `docs/PARITY.md` has the row.
- **CI**: a planted break (`1c36f9f`, `exec` dropped from
  `src/wolf.pkg`) red at the manifest step on linux and macOS in run
  37979239121, reverted at `e109715`.

## 2026-10-09 — the open five (lobo#48–#52) and the gap to nginx, measured (two lobo-side costs taken; the rest is the runtime's)

- **lobo#48 — `alias` to a file in an exact location serves it.** An
  empty remainder after the matched prefix maps to the alias itself
  (it was `<alias>/`, a 404), and a static response is now typed by
  the URI as nginx types it (`location = /hello { alias x/index.html; }`
  answers nginx's default type, `text/plain`). Rows:
  `tests/differential/cases/alias_exact_file.case` (RED at trunk on
  lobo: 404 → GREEN, byte-equal to the oracle) and
  `alias_exact_file_slash.case` (404 on both, both ways).
- **lobo#49 — `-t -q` prints neither success line**, as the oracle;
  errors, `test failed` and `[warn]` lines still print. `config.check`
  gains `quiet` (`interface(config)`). Rows: three output-gated
  probes in `tools/lobo-shell` (the good config RED at trunk: lobo 2
  lines, nginx 0).
- **lobo#50 — `worker_shutdown_timeout` is the draining generation's
  own**, frozen at load beside its Limits, as the oracle's old worker
  keeps the value it was started with: a reload that adds it does not
  bite the generation it drains, one that removes it still does.
  `docs/DRAIN.md` says so. Rows: `tools/lobo-control-differential`
  7a–7c (7b RED at trunk, GREEN at the fix, also under `taskset -c
  0-3`). Found beside it and filed as **lobo#62**: a STREAMED response
  (> 64 KiB) is aborted ~25 s after a 2 s timeout (nginx: 2 s) — the
  stream's parked write keeps its own budget — so row 7 reads the
  deadline lobo applies (`shutdown-in-ms`), not the stream's abort.
- **lobo#51 — a finished drain stays scrapeable.**
  `lobo_drained_connections_total{outcome}` (every generation that
  ever drained, summed) and `lobo_generations_retired_total` outlive
  the generation; `lobo_connections_retired_total{gen,outcome}` keeps
  its meaning and its HELP says it leaves with its generation. Rows:
  `tools/lobo-metrics`' finished-drain clause (RED at trunk: the series
  do not exist).
- **lobo#52 — `user` on a host with no /proc.** wolf 0.2.25 has no uid
  surface at all (filed **wolf-lang#633**), so where
  `/proc/self/status` is absent lobo asks the host (`id -u` through
  `/bin/sh`, read off the exit code): unprivileged, nginx's `[warn]`
  and the config loads; root or no answer, the existing `[emerg]`.
  Rows: a NEW `gauntlet-macos` CI job (the pinned toolchain built from
  source on macos-latest, the oracle against Homebrew's openssl@3, GNU
  coreutils for the rig's `timeout`), RED at confcheck on trunk's
  source with lobo#53's five configs (run 37948755649: `identical loads
  moved: 2 vs ratchet 4`), GREEN at the fix: the whole gauntlet on
  macOS arm64 in CI for the first time (run 37956609778 at `d7b9223`,
  confcheck 27 exit-parity with 4 identical loads, 0 red).
- **The parity gap, profiled before anything changed**
  (lobo#63, `docs/PROFILE.md`'s lobo#63 addendum):
  on the runner lobo's user space is a fifth of a request and the whole
  keepalive gap; its largest leaf is the runtime's string arena lock
  (**wolf-lang#635**, with zeroed read buffers and a growing writev
  buffer); the herd is the close cell's +2.78 calls a connection; the
  keepalive spread at N=4 is 1.01x (the 4.1x was sixteen hands). Two
  lobo-side costs measured with `perf stat -e instructions:u`
  (`st-*.log`): **F0** — lobo#48's first spelling
  cost +645 user instructions a keepalive request; the memo check now
  tries `ends_with` first (back to trunk's 20,098); **F1** —
  `proxy.resolve_need` answers at once on a server with no
  `proxy_pass`: **−2.6 %** (19,577 keepalive, 21,283 close). F2 (skip
  the generation-table rebuild) measured nothing and was dropped.
- **Runner parity** (run 37956342486, two trees on one VM, VALID, the
  slow class): head ÷ trunk **1.009x** close / **0.997x** keepalive;
  nginx ÷ head **1.140x / 1.260x** — the bar stays NOT MET. trunk's
  source alone on a fast VM the day before (run 37779490101): 1.166x /
  1.185x. Both rows are in `docs/PARITY.md`; README's table, which
  stopped at lobo#45, carries them.
- **The gauntlet** on the 16-cpu Linux host (strict env, `WOLF_PAIRING_REQUIRE_SIBLING=1`,
  stdout and stderr together, SigBlk 0x10000 / SigIgn 0x7) GREEN at
  trunk and at every step of the branch (`g-base.log`
  72e132a4…, `g-w4849.log` 205ad601…, `g-w505152.log` 79301ded…,
  `g-wperf.log` 963a963f…): corpus 313/313, differential 24/24, control
  19/19, shell 18 probes 0 red, signal 21/21, metrics green, the same
  two named SKIP lines. **membudget**: plain retention 19 → **20 KB a
  request** (round B 7964 → 8052 KB over 400 requests, +0.22 KB a
  request, from the #50/#51 commits; the ratchet is 64), capped 20 KB
  unchanged.
- **CI**: both jobs green at `d7b9223` (run 37956609778); a planted
  break (`e4cb035`, lobo#49's fix undone) red at the shell step in run
  37956466421 (linux job 113908130761: 2 probes red), reverted at
  `d7b9223`.

## 2026-10-07 — the pin at 0.2.25 (nothing refused, nothing to revert; both binaries change by reloads)

- **The pin moves to wolf 0.2.25 (`6710f9e`) / lupin 0.1.48
  (`531bf05`); std holds at `14f0ab2`.** Taken from the release
  archives by digest (linux x86-64 `9d91f533…` and `81cfd77a…`; macOS
  arm64 `202c8d6c…` and `27d86060…`), members by name in
  `wolf-toolchain.toml`. 0.2.25 fixes three silent wrong answers on
  the compiled tiers (wolf-lang#598, #601: a store or load of foreign
  memory forwarded across a call that writes it; #600: release deleting
  a branch on the top half of `u64 >> k`). lobo's source has none of
  those shapes (no module `var`, no `extern "c"` item, no raw pointer,
  no shift), so no lobo answer was wrong and none moves. std was
  re-derived first (B151): trunk's source at 0.2.25 against `14f0ab2`
  and wolf-std trunk `2f389a7` builds with zero diagnostics on both
  tiers and gives byte-identical binaries, so the std pin holds.
  Measured on the 16-cpu Linux host at one tree (trunk's source, `21c6f8e`):

  | | wolf 0.2.24 | wolf 0.2.25 |
  |---|---|---|
  | release binary | `fe2ee1cf…`, 12,449,832 bytes | `f1dbe21b…`, 12,450,040 bytes (+208) |
  | release text / data / bss | 1,629,974 / 25,832 / 2,291 | 1,630,434 / 25,832 / 1,827 (text +460) |
  | a second release build | — | `f1dbe21b…`, the same bytes |
  | debug binary | `fcdf4f49…`, 14,120,424 bytes | `ef15e652…`, 14,120,632 bytes (+208) |
  | the same at std `2f389a7` | — | `ef15e652…` / `f1dbe21b…`, the same bytes |
  | diagnostics, both tiers, `--error-limit=0` | 0 | 0 |

  The growth is reloads after calls (wolf-lang#607 counted lobo native 1/1 and
  release 2/2 objects changed, by added loads only). At the head the
  stamp strings change the bytes again (`b3507b98…` release).
- **The gauntlet at the bump, both ways on the 16-cpu Linux host** (strict env,
  `WOLF_PAIRING_REQUIRE_SIBLING=1`, stdout and stderr together, mask
  SigBlk 0x10000 / SigIgn 0x7): trunk at 0.2.24 and the pin commit
  `0fc57e1` at 0.2.25 are both GREEN with the same counts: corpus
  313/313 lane-runs (lupin's 70 included), differential 22/22, proxy
  8/8, control 16/16, logdiff 4/4, signal 21/21, prefork 38/38,
  membudget 17/17, resolver 9/9, dryrun, metrics, replay, TLS and ACME
  green, the census clean, and the same two named SKIP lines (signal's
  linux-only header, membudget's wolf-lang#191 gate).
  `g-before.log` 219e4aa7…, `g-pin.log` 1743edd6….
- **membudget**: retention **19 / 20 KB a request** (plain / capped)
  at both pins; growth plain 7904 / 7964 KB at both pins (the same
  numbers), capped 8144 / 8160 KB -> 8016 / 8096 KB (−1.6 % / −0.8 %).
- **The stream-cap witness** (`tests/serve/stream_cap_e2e.lu`, lobo#59)
  run outside the corpus under `taskset -c 0`, `0-3` and `0-15`,
  against the debug and the release binary, at both pins: green in all
  twelve runs, rooms 4 / 10 / 46, every body inside the room started
  (3/3, 9/9, 45/45) and past the pool the probe and `status` answered
  in 0–1 ms with 7/12, 15/20 and 63/68 bodies started, the same numbers
  at both pins. `cap-before.log` e4857f31…,
  `cap-pin.log` a270543e….
- **Runner parity** (run 37701293832, two trees on one VM, VALID): 0.2.25
  ÷ 0.2.24 is **0.999x** close and **1.000x** keepalive at N = 4; the bar
  stays NOT MET (nginx ÷ lobo 1.208x / 1.239x on this VM, 1.205x /
  1.244x for the 0.2.24 tree beside it). `docs/PARITY.md` has the row.
- **CI**: the gauntlet green at the pin (run 37701296978); a planted
  break (`781873a`, the stamp constants left at 0.2.24) red at
  `lobo-stamp` in run 37702325002, reverted at `56b44c4`.

## 2026-10-07 — the release tier with wolf's mid-end on; a relative root and alias resolve against -p (lobo#55)

- **The release tier runs wolf's mid-end** (the #146 flip-back, owed
  since wolf-lang#146 closed on 2026-09-15). `tools/lobo-gauntlet`,
  `tools/lobo-dist` and `ci.yml` no longer pass `WOLF_MIDEND=0`, and
  they clear an inherited one, so `--release` runs the mid-end and
  the whole-program phase as wolf ships it (wolf's driver at 0.2.24
  calls `WOLF_MIDEND=0` a measurement mode, never a supported build
  mode). The pin does not move (wolf 0.2.24, lupin 0.1.47, std
  14f0ab2). Measured on the 16-cpu Linux host at one tree (`07ad3d6`, trunk's source):

  | | `WOLF_MIDEND=0` (through lobo#59) | mid-end on (now) |
  |---|---|---|
  | release binary | `3330959c…`, 12,472,648 bytes | `e8d2ff85…`, 12,444,936 bytes (−0.22 %) |
  | text / data / bss | 1,610,434 / 25,832 / 1,347 | 1,625,358 / 25,832 / 2,819 (text +0.93 %) |
  | a second release build | — | `e8d2ff85…`, the same bytes (#503 holds) |
  | debug binary | `9054863d…` | `9054863d…`, the same bytes |
  | gauntlet | GREEN, 297 s | GREEN, 351 s |
  | corpus, differential, proxy, control, logdiff, signal, membudget, resolver | 311/311, 22/22, 8/8, 10/10, 4/4, 21/21, 17/17, 9/9 | the same counts, and the same verdict on every corpus lane-run |
  | membudget growth, plain (A / B) and capped (A / B) | 7904 / 7964 KB, 8152 / 8104 KB | 7904 / 7964 KB, 8016 / 8288 KB |
  | retention, plain / capped | 19 / 20 KB a request | 19 / 20 KB a request |

  Logs: `builds-base.log` 7d5ea79d…,
  `g-base.log` e2c8b82b…, `g-flip.log` b593e1c3…. The bench, as
  the two-tree delta on the CI runner (run 37683057126, VALID,
  `docs/PARITY.md`): mid-end on ÷ off is **1.004x** on close and
  **1.025x** on keepalive at N = 4, 1.011x and 0.998x at N = 1; the bar
  stays NOT MET (nginx ÷ lobo 1.151x / 1.255x). Two 16-cpu Linux host sets were
  refused by the tool on load and on nginx's spread (indicative deltas
  0.997x / 1.006x and 0.990x / 1.020x).
  `lobo -V`'s tier line no longer says `WOLF_MIDEND=0`.
- **A relative `root` or `alias` resolves against `-p`** (lobo#55).
  lobo kept both as written and opened them against the folder it was
  started from, so `lobo -p P` started anywhere but `P` answered 404
  for `root www`. They now resolve under the prefix at load, as the
  pinned nginx does, and as `pid`, the logs, the control socket and the
  certificate paths already did. `-p P` and `-p P/` are the same
  prefix. Under the default prefix (`.`, no `-p`) every path stays as
  written, so a server started from its own folder prints what it
  printed before. Measured beside nginx 1.30.4, both started from a
  folder that is not the prefix (`tools/lobo-control-differential`
  row 6, which replaces the named delta D5):

  | row | config, `-p` | nginx | lobo at `605e185` (before) | lobo now |
  |---|---|---|---|---|
  | 6a | `root www;`, `-p P/` | `P/www` | 404 | `P/www` |
  | 6b | `root www;`, `-p P` | `P/www` | 404 | `P/www` |
  | 6c | `alias alt/;` in `location /al/`, `-p P/` | `P/alt/` | 404 | `P/alt/` |
  | 6d | `alias alt/;` in `location /al/`, `-p P` | `P/alt/` | 404 | `P/alt/` |
  | 6e | an absolute `root`, `-p P/` | as written | as written | as written |
  | 6f | an absolute `root`, `-p P` | as written | as written | as written |

  `tests/config/root_prefix.lu` holds the load-time half (red at
  `605e185` on both lanes, `trap(assert)` at its first prefix
  assertion). Two
  fixtures followed: `tests/shell/reload_swap.lu` wrote its roots
  relative to the folder it ran from under a prefix of the same name
  (the shape #55 fixed), and now writes them under the prefix; the
  `distro-default` dry-run probe (`-p tests/config-corpus/distro-default`,
  `root html`) now names `tests/config-corpus/distro-default/html/`.
  Logs: `g-red.log` d4158f98… and `cd-red.log` 8b947a26… (row 6 red,
  4 of 16 rows) at `605e185`; `g-fix.log` eae20c10… (GREEN, 313/313,
  control 16/16) at `cc5db03`; the oracle probe `oprobe.log` a95856c1….
  A planted break (the resolution skipped) went red in CI, run
  37682188234; its revert is green, run 37683050295.

## 2026-10-06 — the pin at 0.2.24; the stream room re-measured after wolf-lang#570

- **The pin**: wolf 0.2.24 (294d626, release 404332628) and lupin
  0.1.47 (b3228cb, release 404283632), from the release archives by
  digest; std holds at 14f0ab2 (trunk's source built at 0.2.24 against
  14f0ab2 and wolf-std trunk 2f389a7 gives byte-identical binaries on
  both tiers, zero diagnostics). The stamp constants and every `.wolfi`
  header follow; no export hash moves.
- **The stream room rises.** 0.2.24 fixes wolf-lang#570 in the
  runtime's pool (wolf-lang#588: an idle extra worker retires only out of
  surplus unblocked workers). `stream_room` goes from `cpus / 2 - 2` to
  `3·max(cpus, 2) - 2`. Measured on the 16-cpu Linux host with
  `tests/serve/stream_cap_e2e.lu`'s sweep (`LOBO_STREAMS=N`): N
  downloads of a 24 MiB file read at 64 KB/s under `memory_budget
  128k`, then a GET / (its small body in a capped proc while the loop's
  streams are inside the room) and `lobo status`, each within 1000 ms,
  and a count of the downloads whose body has started. Test and server
  under the same `taskset`; release builds; N from 0 to 4·t + 8 where
  t = max(cpus, 2).

  | cpus | t | room opened, 0.2.23: GET / answers beside | room opened, 0.2.24 | bodies that start, both pins | room at trunk | room now |
  |---|---|---|---|---|---|---|
  | 1 (`-c 0`) | 2 | none (late at N = 0) | up to 6 (late from 7) | 7 | 0 | 4 |
  | 4 (`-c 0-3`) | 4 | up to 1 (late from 2) | up to 14 (late from 15) | 15 | 0 | 10 |
  | 16 (all) | 16 | up to 14 (late from 15; one green at 31) | up to 62 (late from 63) | 63 | 6 | 46 |

  "Opened" is the build with `stream_room` answering 100000, so every
  budgeted small body gets its proc and the pool alone decides. At
  0.2.24 the probe's proc runs beside exactly `4·t - 2` streams, which
  is wolf-lang#588's derived figure, and a download's body starts for the first
  `4·t - 1` at either pin. The room leaves a quarter of that in hand
  (it counts streams strictly below it, so the probe's proc runs beside
  at most `3·t - 3`). The shipped builds (trunk at 0.2.23 with its
  room, and this head at 0.2.24 with the new one) answer GET / and
  `status` within 1000 ms at every N swept on all three cpu counts.
  Logs: `sweep-trunk-open.log` 7c0c2d25…,
  `sweep-bump-open.log` d8c1bdcf…, `sweep-trunk.log` f54365bc…,
  `sweep-head.log` 89790824….
- **The witness** (`tests/serve/stream_cap_e2e.lu`, native and
  checked): phase A parks `room - 1` downloads and needs every body
  started and GET / and `status` inside 1000 ms; phase B parks
  `4·t + 4` and needs the same answers (past the room, without the
  proc). Green at head under `taskset -c 0`, `-c 0-3` and all 16 cpus
  (`wit-head.log` 0a01fe0f…); RED with this room at the 0.2.23 pin,
  phase A late by its 3000 ms and 2000 ms deadlines on all three
  (`wit-room0223.log` 0c727894…); green at trunk with trunk's room
  (`wit-trunk.log` a4aa81b1…), which was safe for the pool it was
  measured on. Which path the probe took is not visible from outside
  (both write paths measure their region, so `mem-rt-hw` moves either
  way), so the two reds, this one and the planted one in CI, are what
  tie the room to the pool.
- **The prediction** (5ae4473): right that the 0.2.24 limit is
  `4·t - 1` (7, 15, 63) and that the shipped builds always answer;
  wrong about 0.2.23 (predicted late from 1, 1 and 7; measured none, 2
  and 15) and about bodies (predicted at most 2 started on 4 cpus at
  0.2.23; 15 start at both pins: the proc that starves is the budgeted
  small body's, whose join the loop waits in, not the streams'). The predicted room `3·t` failed
  its own margin rule on 1 cpu (6 against a measured 6), so the room
  is `3·t - 2`.
- **Corrected here**: the 0.1.2 limit said lobo "streams at most
  `cpus / 2 - 2` bodies"; the room never bounded streams, only when a
  budgeted small body stops getting its proc (restated in place below).
  `wolf-toolchain.toml`'s [std] note said wolf-lang#146 is open; it has
  been closed since 2026-09-15, and the WOLF_MIDEND flip-back it gates
  is still owed and not taken here.

## 2026-10-04 — lobo 0.1.2: the pin at 0.2.23, the release stamp, the reel at 0.1.2

- **The pin**, from the release archives by digest on the 16-cpu Linux host: wolf
  **0.2.23** (`8edac3e`, release 403069562, linux x86-64 `6f505eb5…`)
  and lupin **0.1.46** (`f9269e3`, release 403040421, `d13a0379…`).
  Members by name: `wolf` `97b5404b…`, `libwolf_rt.a` `5af08d0e…`,
  `wolf-cimport-worker` `23599021…`, `lupin` `fa4e6c35…`; `_wolf` is
  unchanged. Pairing gap zero; lupin 0.1.46's conformance pin is
  v0.2.22, so the lane gap stays one release.
- **Nothing in lobo moved.** Trunk's `src/` (`e814513`) built at 0.2.23
  on both tiers with zero diagnostics at `--error-limit=0`, and the
  probe was seen to fire: the shape (an else-less `if` whose
  then-block raises by a call, at a fallible fn's tail) planted into
  `main.lu` is silent at 0.2.22 and `W0601` at 0.2.23
  (`plant-tc-0222.log`, `plant-tc-0223.log`).
  wolf-std holds at **`14f0ab2`** (B151): against trunk `6a0df5e` the
  same source gives byte-identical binaries at 0.2.23 (debug
  `2cb64daa…`, release `0726de4a…`). The bump is stamps only: the pin
  file, fourteen `.wolfi` stamps (re-emitted by `tools/lobo-interface
  --emit`; no hash moved) and two `shell.lu` constants.
- **The gauntlet at the bump** (`d7900b3`, the 16-cpu Linux host, 278 s): GREEN,
  309/309 corpus lane-runs, the differential 22/22, the proxy
  differential 8/8, the control differential 10/10, the log
  differential 4/4, the signal witness 21/21, prefork 38/38,
  membudget 17/17 (round B 7964 KB over 400 requests: 19 KB/req, as
  before), resolver 9/9, TLS interop, renewal and ACME green. The one
  skip line in the whole log is the standing named gate
  (`lobo-membudget`'s O(1) line, wolf-lang#191).
- **wolf-lang#570 is still in 0.2.23.** Its repro (`p6.lu`, the issue
  body verbatim) under `taskset -c 0-3`: one or two parked procs and the
  next proc runs; three or four and it never runs in 5 s, at 0.2.22
  and at 0.2.23 alike (`p570/result.txt`). The
  `cpus / 2 - 2` room lobo#56 measured stands, and the "at the 0.2.22
  pin" notes in `src/` and `docs/` stay true.
- **The release stamp**: `wolf.pkg`, `release_version`, the wire token
  and the four `version_text.lu` literals to 0.1.2 in one commit, the
  channel `""`; the CHANGELOG's `## 0.1.2`; the version lines in the
  README, GETTING-STARTED and the `version_report` doc example.
- **The reel** (`demo/reel/`): SHOTLIST and README say lobo 0.1.2 needs
  no wait and no `cd`; 0.1.1's workarounds stay, named; `lib.sh`'s
  preflight default is `lobo/0.1.2` (`REEL_LOBO_VERSION` still
  overrides it).

## 2026-10-04 — the pin at 0.2.22; the three bugs the demo reel worked around (lobo#46, #47, #54)

- **The pin**, from the release archives by digest on the 16-cpu Linux host: wolf
  **0.2.22** (`8e36bc1`, release 402696856, linux x86-64 `df0f2fea…`)
  and lupin **0.1.45** (`9f4e4a1`, release 402670966, `907cfb1a…`).
  Members by name: `wolf` `56f90a92…`, `libwolf_rt.a` `dbf8ccb5…`,
  `wolf-cimport-worker` `2437fe56…`, `lupin` `6b88de73…`. lobo skips
  0.2.21, so the bump carries two releases. **Nothing in lobo moved**:
  trunk's `src/` built at 0.2.22 on both tiers with zero diagnostics
  at `--error-limit=0`, and the gauntlet at the bump (`cf03734`) was
  green, 303/303 corpus lane-runs. wolf-std stays at **`14f0ab2`**:
  its trunk has moved to `6a0df5e`, and lobo built against
  each tree gives byte-identical binaries (debug `a2d77fed…`, release
  `28d8f68b…`). The bump is stamps only: the pin file, fourteen
  `.wolfi` stamps, three `shell.lu` lines.
- **lobo#46: a slow download no longer holds the server.** A
  plaintext body over 64 KiB was written inside the poll loop's step,
  so the loop waited until the rest of the file fitted the kernel's
  socket buffers or the write budget fired. It now streams beside the
  loop (`budget.start_stream`: one proc writes the chunks and reports
  one line down a second self-pipe in the loop's wait set), budgeted
  or not; TLS keeps the inline write. Measured on the 16-cpu Linux host (`lobo-release`,
  5 runs each, GET / issued 0.5 s after a 64 KB/s `curl` starts): a
  24 MiB file, **more than 30,008 ms** at trunk (curl's 30 s cap;
  `lobo status` empty, exit 0, at 2003 ms) against **8 to 10 ms** at head (status 1 to 7 ms). A
  1.3 MB file answers in 4 ms on both, because linux's loopback buffers
  hold it whole; the 3 to 8 s the reel measured is macOS's, and no
  lane can build a macOS lobo to re-measure it. Witness:
  `tests/serve/slow_stream_e2e.lu` (a client that stops reading a
  24 MiB download; GET / and `status` within 1000 ms, then the whole
  body and a keep-alive request; unbudgeted and under `memory_budget
  128k`), red at trunk at 3003 ms and 2002 ms (the probes' own
  deadlines), green at head at 0 and 1 ms, on 1, 2, 4, 8 and 16 cpus.
- **The runtime's pool limits it, filed as wolf-lang#570.** At 0.2.22 a
  proc parked in `net_write` holds its pool worker: on 4 cpus, after
  two or three parked procs the next proc spawned never runs (a
  50-line repro in the issue). CI's 4-vcpu runner found it (run
  37173076304): the stream's watch proc and its body parked, the next
  budgeted request's small-body proc never ran, and the loop waited in
  its join. So a stream is ONE proc (no watch, so a stream that traps
  leaves its row to its generation's drain), its chunks are not under
  the region cap, and the loop counts its streams against `cpus / 2 -
  2` (measured with this binary: a budgeted GET / beside N parked
  streams answers up to N = 0 on 2 and 4 cpus, 2 on 8, 4 on 12, 6 on
  16); past it a budgeted small body is written without its capped
  proc, as an unbudgeted one is. The meter still rules every site;
  only the cap's backstop is skipped, and only then. A download past
  the room still leaves the loop and gets its head, and its body waits
  for a worker.
- **lobo#47: a master that does not answer is exit 1, by name.**
  `lobo status`, `lobo control <verb>` and `lobo -s <verb>` read an
  endpoint that took the line and answered nothing in 2000 ms as an
  empty reply: a blank line, exit 0. They now print `the master at …
  did not answer within 2000 ms` and exit 1. Witness:
  `tests/shell/control_silent_e2e.lu`, red at trunk (all three exit 0
  after 2003 ms), green at head.
- **lobo#54: the control socket lives under `-p`.** `control
  unix:logs/control.sock;` was bound and dialled against the current
  folder. It now resolves under the prefix for the server and every
  client; the pid file records the address as configured, so the
  socket path is never longer than before. Witness:
  `tests/shell/control_prefix_e2e.lu` (the server started in its prefix
  and from elsewhere, every verb from other folders), red at trunk
  ("not responding"; and "the directory holding logs/c.sock does not
  exist" for a server started elsewhere). `tools/lobo-control-differential`
  gains row 5: the pinned nginx, started elsewhere, writes `pid
  logs/rel.pid` under `-p` and reloads from `/`; lobo must do the same
  with its pid and control socket (red against trunk's binary, green
  at head; 10/10). Found beside it and filed as **lobo#55**: a relative
  `root` still resolves against the start folder; the differential
  prints it as named delta D5.
- **The reel** (`demo/reel/`): scene 4 needs no wait and scenes 4 to 6
  no `cd` with a lobo#56 lobo; the 0.1.1 workarounds stay, named, and
  `REEL_PORT` moves a rehearsal copy off 8088. Rehearsed on the 16-cpu Linux host on
  port 18088 (scenes 0 to 6, every command from another folder): 4.3
  ran 502 ms after 4.2 began and took 21 ms; the download arrived
  whole. Preflight, scene 7 and teardown need the Mac's tunnel.

### The predictions (the contract commit `05d6897`, §3)

- Held: zero diagnostics at 0.2.22; no E0817, no E1010; the else-less `if` rule
  absent from 0.2.22; stamps only; gauntlet green at the pin; the 1.3 MB
  file does not stall on linux; the 24 MiB stall at trunk past every
  probe's bound and under 50 ms at head; #47 and #54 red at trunk as
  predicted.
- Wrong, and caught by CI: the first #46 design (a watch proc and a
  body proc per stream, the body under the region cap) passed every
  run on the 16-cpu Linux host's 16 cpus and stalled the budgeted server on the
  runner's 4 (wolf-lang#570, above). The contract did not predict the
  pool at all.
- Wrong, and caught before a commit: the first #54 design made the
  socket path ABSOLUTE (the prefix joined to the start folder) and
  recorded that in the pid file; the gauntlet's dist smoke went red on
  it (a 108-byte path under the unpacked archive, past sun_path). The
  path is now the prefix's spelling plus the configured one, the pid
  file keeps the configured address, and every reader resolves it
  under its own `-p`, nginx's model.

## 2026-10-02 — the parity ledger at wolf 0.2.20; six issues (lobo#32–#34, #36–#38)

- **The bar re-taken at the pin** (`docs/PARITY.md`, three entries).
  The CI runner (4 cpus, slow class, run 37056568350): **NOT MET**,
  close **1.151x**, keepalive **1.240x** (lobo#13 at 0.2.11: 1.139x /
  1.282x). This Mac (18 cpus, load 2.80, shared): **MET**, close
  **1.031x**, keepalive **1.037x** (lobo#7 at 0.2.8: 1.033x / 1.072x).
  the 16-cpu Linux host (16 cpus, new to the ledger): three sets **refused** on
  nginx's own spread at N=16; indicative ~1.84x / ~2.04x there and
  ~1.17x / ~1.20x at one hand. README's table carries the new rows and
  keeps the old ones as history.
- **Where the time goes** (`docs/PROFILE.md`, lobo#45's addendum): on the
  runner the one-hand keepalive gap is still 5.2 µs a request of lobo's
  user space (dso split 75.1 / 17.7 / 6.8, unchanged since 0.2.9;
  syscalls a request 6.30 vs 6.14), and four hands pay what one does
  not. On the 16-cpu Linux host, at sixteen hands, close costs 66 µs of cpu a
  connection against nginx's 17 (the herd, lobo#5), and keepalive
  hands sit idle three quarters of the time with connections spread
  4.1x unevenly.
- **lobo#36**: a `)` right after a closing quote starts a new word, as
  nginx's lexer does, so `if ($x ~ "re")` loads. The issue's `\(` was
  incidental: `if ($x ~ "abc")` refused the same way.
- **lobo#37**: `client_max_body_size` reads an nginx offset (k, m, g);
  the size directives still refuse `g`, as nginx does.
- **lobo#38**: a `map` source or value naming a variable no nginx
  module defines is refused at load (`unknown "arg" variable`, located
  at the row); an `ssl_dhparam` that cannot be read or holds no DH
  PARAMETERS block refuses a server with a certificate. Both corpus
  configs move to "both refuse"; `LOBO_LENIENT` 2 → 0; the ratchet is
  15 / 6 / 19. certbot-vhost's `--sni` dry-run probe now predicts
  nothing (the config refuses), so no dry-run probe exercises `--sni`.
- **lobo#34**: the five lane predictions move from `docs/` to
  `notes/`; `tools/lobo-dist` refuses a lane's working file in `docs/`
  by name.
- **lobo#33**: the release smoke downloads the published archive with
  plain `curl` and no token; the header says lobo is public.
- **lobo#32**: an erratum under 0.1.0: `try_files` was never served.

## 2026-10-02 — the pin at 0.2.20 (nothing refused, nothing to revert; `kill -QUIT` under a blocked mask arrives)

- **The pin**, from the release archives by digest on the 16-cpu Linux host: wolf
  **0.2.20** (`cdde128`, release 401498582, linux x86-64
  `24855d5e…`) and lupin **0.1.43** (`6d6cde5`, release 401010971,
  `e957c8de…`). wolf-std stays at **`14f0ab2`**. Members by name:
  `wolf` `3fb48c1d…`, `libwolf_rt.a` `c011f2ae…`,
  `wolf-cimport-worker` `13a61554…`, `lupin` `3b0702c0…`; `_wolf` is
  unchanged. The pairing gap is zero. lupin 0.1.43's conformance pin
  is v0.2.19, so the lane gap stays one release.
- **The std pin was re-derived at 0.2.20 before the bump (B151).**
  `14f0ab2` is still wolf-std's trunk. Trunk's source built against it
  at 0.2.20 exits 0 on both tiers with zero diagnostics at
  `--error-limit=0`, and the same tree at 0.2.19 reproduces lobo#43's
  release binary `46565129…` byte for byte.
- **What 0.2.20 newly refuses, in lobo: nothing — 0 new diagnostics,
  as wolf-lang#485, wolf-lang#488 and wolf-lang#495 measured upstream.** Trunk's `src/` compiles
  with zero diagnostics on both tiers, and the gauntlet's 299 corpus
  lane-runs are green, lupin 0.1.43's lane included. The release
  refuses four shapes 0.2.19 compiled: a write, move, re-claim or lend
  of a `mut`-claimed place or `mut` receiver inside a later argument
  of the same call (E1002, wolf-lang#476/#487), a moded fn used as a
  value (#484), a nested fn called without its parameter's mode
  (E1007, #466), and a read after the struct field shorthand moved the
  local (E1001, #486). Each shape planted into a copy of `main.lu`
  compiles at 0.2.19 and is refused at 0.2.20, so the probe fires:
  `recv` E1002 ("`xs` is the call's `mut` receiver here"), `shorthand`
  E1001, `nested` E1007, `fnval` exit 4 ("cannot compile this yet — a
  fn with `mut` or `take` parameters used as a value").
- **What 0.2.20 newly accepts, for lobo: nothing waiting.** 0.2.20 now
  makes a direct read of a claimed place in a later argument legal
  (`grow(mut xs, xs.len)`, E1002 through 0.2.19) and EG3 proves an
  offset pair distinct (`add2(mut xs[i], mut xs[i + 1])`). Both plants
  are E1002 at 0.2.19 and compile at 0.2.20. lobo's nine two-phase
  read sites (`src/main.lu:1013`, eight in `src/acme/flow.lu`) were
  already in their natural spelling (restored once the rule was settled),
  so there is nothing to revert. Portable searches, each seen to fire
  on a planted line: **0** element claims, **0** nested `fn`, **0**
  struct-literal shorthands (the one match is a comment at
  `src/acme/acme.lu:661`).
- **The bump is stamps only.** It is the pin file, fourteen `.wolfi`
  stamps (no hash moved) and two `shell.lu` constants (`std_rev`
  holds). The gauntlet was GREEN at the bump commit `9a04fc8` on
  the 16-cpu Linux host in 414 s: 299/299 corpus lane-runs, the differential 22/22,
  the proxy differential 8/8, the control differential 9/9, the log
  differential 4/4, the signal witness 21/21, membudget 17/17, TLS
  interop 8 cases with 0 red, `lobo-stamp: ok`.
- **wolf-lang#483 is fixed for lobo, and the mask says why.** lobo#43
  found that a lobo which inherited SIGQUIT blocked never answered
  `kill -QUIT`; wolf-lang#489 has the runtime's `wolf-signal` thread unblock
  exactly the signals the program arms. Measured as a 2×2 of build ×
  mask on trunk's source, SigBlk recorded for every run
  (`sigctl/summary.txt`, `sigctl/signal-*.threads`):

  | build | clean mask | SIGINT+SIGQUIT blocked |
  |---|---|---|
  | 0.2.19 (`46565129…`) | 21/21, exit 0 | **timeout 124**, `kill -QUIT` never answered; every thread `SigBlk 0x6`, `wolf-signal` included |
  | 0.2.20 (`6d0fca17…`) | 21/21, exit 0 | **21/21, exit 0**; `wolf-signal` at `SigBlk 0x2`, every other thread still `0x6` |

  The fix is exactly as wide as its clause: lobo arms HUP, TERM, QUIT
  and the USR2 probe, so `wolf-signal` drops SIGQUIT (0x4) from its
  mask and keeps SIGINT (0x2), which lobo never arms, blocked. No
  lobo change was needed and none was made. The head gauntlet,
  launched under the ordinary `setsid` mask (`SigBlk 0x10000`,
  SIGCHLD), is 21/21 as before.
- **Retention on `tools/lobo-membudget`, five runs per cell, the 16-cpu Linux host.**
  The access-log column is lobo#41's scratch variant (one `access_log`
  line, 900 log lines per run, never committed).

  | tree | plain KB/req (round B) | cap KB/req (round B) | access-log variant KB/req (round B) |
  |---|---|---|---|
  | trunk `35f93a3`, 0.2.19 | 19 (7952–7964) | 20 (8216–8284) | 24 (9680–9684) |
  | bump `9a04fc8`, 0.2.20 | 19 (7952–7956) | 20 (8160–8244) | 24 (9680–9688) |

  Nothing moved. The release binary did (`46565129…` → `6d0fca17…`),
  the bytes it serves did not, and two builds of the bump tree at
  0.2.20 (`sigctl/build-0220.log`, `instr-bump/`) gave the same
  `6d0fca17…` with the mid-end off.
- **Named, not changed:** `README.md:25` and
  `docs/GETTING-STARTED.md:41` quote a sample `-v` line at wolf
  0.2.16; the pin does not name it and three pin lanes left it.
  `replace_int`/`replace_str` (lobo#43's note) stand. The `WOLF_MIDEND`
  flip-back is still owed and wolf-lang#503 (release IR
  nondeterministic with the mid-end on) is one more reason it waits.

### The predictions (lobo#44)

| # | predicted | measured | verdict |
|---|---|---|---|
| P1 | the pin, 14 stamps with no hash moving, 2 constants | exactly that; `lobo-stamp` ok | right |
| P2 | gauntlet GREEN at the bump, 299/299 | GREEN, 299/299 lane-runs, 414 s | right |
| P3 | zero new diagnostics; six plants move as stated | 0 and 0 on both tiers; all six moved | right |
| P4 | nothing to revert | nothing | right |
| P5 | 19/20/24 KB/req, round B within ±150 KB of 7956/8240/9682 | 19/20/24; within 80 KB | right |
| P6 | 0.2.19 blocked times out, 0.2.20 blocked 21/21; SIGINT stays blocked | exactly that, per thread | right |
| P7 | the binary moves, the served bytes do not | `6d0fca17…`; every differential green | right |

## 2026-09-30 — the pin at 0.2.19 (nothing refused, nothing to revert)

- **The pin**, from the release archives by digest on the 16-cpu Linux host: wolf
  **0.2.19** (`c2401f0`, release 400208356, linux x86-64
  `9f3873d8…`) and lupin **0.1.42** (`8e2516d`, release 400022505,
  `9856335a…`). wolf-std stays at **`14f0ab2`**. Members by name:
  `wolf` `3821bfaa…`, `libwolf_rt.a` `f7e7236d…`,
  `wolf-cimport-worker` `65498b6a…`, `lupin` `03f4a710…`; `_wolf` is
  unchanged. The pairing gap is zero. lupin 0.1.42's conformance pin
  is v0.2.18, so the lane gap closes from two releases to one.
- **The std pin was re-derived at 0.2.19 before the bump (B151).**
  `14f0ab2` is still wolf-std's trunk. Trunk's source built against it
  at 0.2.19 exits 0 on both tiers with zero diagnostics at
  `--error-limit=0`.
- **What 0.2.19 newly refuses, in lobo: nothing.** Trunk's `src/`
  compiles with zero diagnostics, and the gauntlet's 299 corpus
  lane-runs are green, lupin 0.1.42's lane included. The only narrowing
  is #469: under `--deny-warnings`, #464's shape now reports E1001 at
  mem, not a promoted W1002. It is a reject either way, and it was seen
  to fire on a planted copy of `main.lu`.
- **What 0.2.19 newly accepts, for lobo: nothing waiting.** The release
  adds element-granular `mut` claims (EG2), an element beside its
  container's member under a claim (#472), and header reads beside a
  moved element (#474). Each shape planted into a copy of `main.lu` is
  refused at 0.2.18 and compiles at 0.2.19, so the probe fires. lobo
  has **no** element claim, no two-field claim in one call, no `move`,
  no element `take`, no `Map` and no `Pool`. The search used portable
  patterns, each seen to match a planted line: on macOS `git grep -E`
  never matches `\b`, so a `\b` pattern there is dark.
- **#470 (a release-tier ICE) could not have reached lobo.** Its
  witness ICEs at 0.2.18 only with the mid-end on and prints `2 12`
  under `WOLF_MIDEND=0`, which is how lobo builds. 0.2.19 prints `2 12`
  both ways. The flip-back is still owed and not taken here.
- **The bump is stamps only.** It is the pin file, fourteen `.wolfi`
  stamps (no hash moved) and two `shell.lu` constants (`std_rev` holds).
  The gauntlet was GREEN at the bump commit `358d1ca` on the 16-cpu Linux host in
  258 s: 299/299 corpus lane-runs, the differential 22/22, the proxy
  differential 8/8, the control differential 9/9, and TLS interop 8
  cases with 0 red.
- **Retention on `tools/lobo-membudget`, five runs per cell, the 16-cpu Linux host.**
  The access-log column is lobo#41's scratch variant (one `access_log`
  line, 900 log lines per run, never committed).

  | tree | plain KB/req (round B) | cap KB/req (round B) | access-log variant KB/req (round B) |
  |---|---|---|---|
  | trunk `bfa9ad6`, 0.2.18 | 19 (7952–7956) | 20 (8088–8104) | 24 (9680–9684) |
  | bump `358d1ca`, 0.2.19 | 19 (7952–7964) | 20 (8096–8160) | 24 (9680) |

  Nothing moved. The release binary did (`932b158d…` → `46565129…`),
  and the bytes it serves did not.
- **Found on the way: a quit that never arrives (wolf-lang#483).** The
  first head gauntlet hung in `lobo-signal`: `kill -QUIT` stayed pending
  because the job had inherited SIGQUIT *blocked* from its launcher
  (`ssh -f` under fish), and the runtime arms a meaning with `sigaction`
  alone and never unblocks it. The 2×2 control makes it the mask, not
  the compiler. Both builds, 0.2.18 and 0.2.19, are 21/21 green under a
  clean mask and both time out with the signal blocked. nginx sets its
  own mask, so it answers either way. This is filed upstream as a
  runtime gap. It is not a 0.2.19 change, and lobo cannot unblock a
  signal without a wolf surface. The head gauntlet was re-run under a
  clean mask, recorded beside its log, and was GREEN.
- **Named, not changed:** `src/main.lu`'s `replace_int`/`replace_str`
  still rebuild a list because "index assignment is a one-lane shape".
  That predates this release and is not a pin bump's to
  rewrite.

### The predictions (lobo#43)

| # | predicted | measured | verdict |
|---|---|---|---|
| P1 | the pin, 14 stamps with no hash moving, 2 constants | exactly that; `lobo-stamp` ok | right |
| P2 | gauntlet GREEN at the bump, 299/299 | GREEN, 299/299 lane-runs, 258 s | right |
| P3 | nothing to revert | nothing | right |
| P4 | 19/20/24 KB/req, round B within ±150 KB of 7956/8096/9680 | 19/20/24; within 64 KB | right |
| P5 | the binary moves, the served bytes do not | `46565129…`; every differential green | right |

## 2026-09-28 — the pin at 0.2.18 (nothing refused, nothing to revert)

- **The pin**, from the release archives by digest on the 16-cpu Linux host: wolf
  **0.2.18** (`ec56a08`, release 397723077, linux x86-64
  `da027bf9…`) and lupin **0.1.41** (`0cfc0cf`, release 397709135,
  `18848901…`). wolf-std stays at **`14f0ab2`**. Members by name:
  `wolf` `a9556245…`, `libwolf_rt.a` `5360ecd6…`,
  `wolf-cimport-worker` `b2525d00…`, `lupin` `c5a65edf…`; `_wolf` is
  unchanged. The pairing gap is zero. lupin 0.1.41's conformance pin
  is still v0.2.16, so the lane gap is now two releases.
- **The std pin was re-derived at 0.2.18 before the bump (B151).**
  `14f0ab2` is still wolf-std's trunk. Trunk's source built against it
  at 0.2.18 exits 0 on both tiers with zero diagnostics at
  `--error-limit=0`.
- **What 0.2.18 newly refuses, in lobo: nothing.** The release
  refuses a `mut` parameter left moved-out at a return (#464) and
  an index store that revived a moved sibling element (#460). Trunk's
  `src/` compiles at 0.2.18 with zero diagnostics, and the gauntlet's
  299 corpus lane-runs (every `tests/` file, on every lane it declares)
  are green. The zero was believed only after the probe fired. Each
  witness was planted into a copy of `src/main.lu`, and each is E1001 at
  0.2.18 and compiles at 0.2.17 (#464's with its W1002).
- **What 0.2.18 newly accepts, for lobo: nothing waiting.** Moves out
  of a literal-index element now leave the siblings readable, and R1/R3
  revive through any `Copy` key local. lobo has no `move`
  expression, no element `take`, no `] = take` store, no `Map` and no
  `Pool` (`git grep` over `src/` and `tests/`, each pattern seen to
  match a planted line), so no workaround waited on either. The 21
  `copy <place>[…]` sites are copies out of a `read` parameter (lobo#27's
  lend rule) or of an `int` element, and they stay.
- **The bump is stamps only.** It is the pin file, fourteen `.wolfi`
  stamps (no hash moved) and two `shell.lu` constants (`std_rev` holds).
  The gauntlet was GREEN at the bump commit `6699b17` on the 16-cpu Linux host, with
  299/299 corpus lane-runs.
- **Retention on `tools/lobo-membudget`, five runs per cell, the 16-cpu Linux host.**
  The access-log column is lobo#41's scratch variant (one `access_log`
  line, 900 log lines per run, never committed).

  | tree | plain KB/req (round B) | cap KB/req (round B) | access-log variant KB/req (round B) |
  |---|---|---|---|
  | trunk `8e9aaab`, 0.2.17 | 19 (7952–7956) | 20 (8132–8160) | 24 (9680–9684) |
  | bump `6699b17`, 0.2.18 | 19 (7952–7960) | 20 (8096–8160) | 24 (9680–9684) |

  Nothing moved. The release binary did (`2db67fbc…` → `932b158d…`),
  and the bytes it serves did not.

### The predictions (lobo#42)

| # | predicted | measured | verdict |
|---|---|---|---|
| P1 | the pin, 14 stamps with no hash moving, 2 constants | exactly that; `lobo-stamp --check` ok | right |
| P2 | gauntlet GREEN at the bump, zero red rows | GREEN, 299/299 lane-runs, 261 s | right |
| P3 | nothing to revert | nothing | right |
| P4 | 19/20/24 KB/req, round B within ±150 KB of 7952/8160/9680 | 19/20/24; within 64 KB | right |
| P5 | the binary moves, the served bytes do not | `932b158d…`; every differential green | right |

## 2026-09-26 — the pin at 0.2.17 (the #449 workarounds come out; the pass record moves)

- **The pin**, from the release archives by digest on the 16-cpu Linux host: wolf
  **0.2.17** (`02afce8`, release 397045016, linux x86-64
  `a95d0f0f…`), lupin **0.1.40** (`54f85e6`, release 397033025,
  `509929e6…`), wolf-std **`14f0ab2`**. Members by name: `wolf`
  `5cdd936e…`, `libwolf_rt.a` `c5384a5c…`, `wolf-cimport-worker`
  `7031dd13…`, `lupin` `18d64444…`; `_wolf` is unchanged. Pairing gap
  zero; lupin's conformance pin is v0.2.16, one release behind.
- **The std pin was re-derived at 0.2.17 before the bump (B151).**
  `070884c..14f0ab2` touches one file under `std/`, `map/map.lu`, which
  nothing lobo imports can reach. Trunk's source built at 0.2.17
  against either tree gives byte-identical binaries (`d54ed342…`).
- **The bump itself moved no source for the compiler's sake.** The
  pin file, fourteen `.wolfi` stamps (no hash moved) and three
  `shell.lu` constants. The gauntlet was GREEN at the bump commit
  `04656b5` on the 16-cpu Linux host.
- **wolf-lang#449's workarounds are gone — ten shapes, not sixteen
  sites.** The "16" was a count of diagnostics. lobo#27's commits hold
  nine shapes: four in `main.lu` where the message was chosen before
  one claim (`serve_main` and `master_main`'s signal word,
  `spawn_worker`'s two spawn handlers), and five helpers whose `mut`
  parameter moved last (`ev_event`, `write_all`, `fill_req_acc`,
  `pending_drop`, `apply_segment`). lobo#40 added a tenth, `put`, whose
  doc blamed #449's leg. All ten are back in their natural shape, one
  commit each. Each commit builds at 0.2.17 with zero E1002.
  **The same reverted tree built with the 0.2.16 archive is refused:
  30 E1002 at 21 distinct lines**, every one inside a reverted shape.
  That covers lobo#27's `main` 5, `serve` 10 (the six `send_err` and four
  `req_out` of the #449 comment), `resolver` 4 and `http` 1, plus
  `put`'s 1. The reds only appear once the helpers take `mut` first
  again, because the rotation was the part that hid them. One shape
  was never red: `spawn_worker`'s inherit-set handler is not flagged
  by 0.2.16 in the reverted tree, nor with its sibling handler's
  workaround put back. lobo#27 rewrote it because the reports "pair with
  whichever claim is nearest". It is reverted anyway, and both
  compilers accept it.
- **The pass record moves (B156).** `pass_accs` took a `copy` of the
  access record and then pushed the row plainly, which was two deep
  copies of its header lists per logged request. The counters are now
  folded first, and the row is pushed with `take` and no copy. The
  census of plain pushes of a heap-reaching element in `src/` goes
  from 1 to **0**; all 15 such sites say `take`.
- **Retention on `tools/lobo-membudget`, five runs per cell, the 16-cpu Linux host.**
  The instrument itself configures no access log, so it never reached
  `pass_accs`. A scratch copy that adds one `access_log` line (900 log
  lines per run, never committed) is the second column.

  | tree | plain KB/req (round B) | cap KB/req | access-log variant KB/req (round B) |
  |---|---|---|---|
  | trunk `3fbe943`, 0.2.16 | 19 (7952–7964) | 20 | 24 (9916–9924) |
  | bump `04656b5`, 0.2.17 | 19 (7952–7964) | 20 | 24 (9924) |
  | reverted `0732e75` | 19 (7952–7956) | 20 | 24 (9924) |
  | head `cf57e51` (B156) | 19 (7952–7960) | 20 | 24 (**9680–9684**) |

  The pin and the revert move nothing. B156 takes **240 KB off 400
  logged requests (about 0.6 KB/req)**. The access-log path still
  retains about 4.3 KB/req, which is the rendered line (#191's
  strings).

### The predictions (lobo#41)

| # | predicted | measured | verdict |
|---|---|---|---|
| P1 | 0 E1002 at 0.2.17; 16–22 at 0.2.16, all inside the ten shapes | 0 at 0.2.17; **30** at 0.2.16 (21 distinct lines), all inside the shapes | **WRONG on the count**: it predicted distinct lines and counted diagnostics |
| P2 | the bump is the pin, 14 stamps and 2 constants; zero red rows | GREEN; **3** constants (`std_rev` too) | right on the rows, one constant short |
| P3 | retention 19/20 unchanged through bump and revert | 19/20; round B within 12 KB | right |
| P4 | access-log variant drops 40–400 KB | −240 KB | right |
| P5 | heap-reaching plain pushes 1 → 0 | 0 | right |

## 2026-09-25 — Range as nginx serves it; `user` gated; thirteen blockers refused by name; the sendfile ask carries a number

- **Byte ranges.** A static GET or HEAD with `Range` is answered as
  nginx 1.30.4 answers it: a 206 with `Content-Range` for one part,
  `multipart/byteranges` for several (a per-process boundary counter;
  a fresh server's first boundary is nginx's, `00000000000000000001`),
  a 416 with `Content-Range: bytes */N` and the default page, a full
  200 when the unit is not `bytes` or the parts sum past the file,
  `If-Range` by ETag or by the exact Last-Modified string, and a
  matching `If-Modified-Since` still answering 304 first. `max_ranges`
  is implemented (0 turns ranges off and drops `Accept-Ranges`), with
  nginx's `invalid number` at `-t`. The differential gains nineteen
  `range_*` cases, a per-case `--- server` section and one checked-in
  body rule (`@error-footer`, for a 416 page's identity footer). Before
  the implementation, 15 of the 19 were red against lobo (CI run
  36087334136). Named deltas: an If-Range date in RFC 850 or asctime
  form is not parsed (a full 200). A range starting at byte N reads and
  drops N bytes first, because there is no seek at this pin
  (wolf-lang#426). Under `memory_budget` a Range is ignored. The
  CVE-2017-7529 exploit's ranges get the whole file, as the pinned
  nginx gives it.
- **`user`.** It loads now. When lobo is unprivileged it prints nginx's
  own warning (`the "user" directive makes sense only if the master
  process runs with super-user privileges, ignored`). As root, or on a
  host where `/proc/self/status` is absent, it is refused by name,
  because lobo cannot drop privileges and would run as root. Five
  corpus configs load, and two of them load identically:
  `IDENTICAL_LOADS` 2 → 4. The confcheck line is `25 exit-parity (4
  identical loads), 15 named exit deltas (2 lobo-lenient), 0 red`. It
  was seen red first on the ratchet (CI run 36086771893).
- **Thirteen `named_error` rows** for lobo#39's next blockers: `deny`,
  `allow`, `uwsgi_pass`, `uwsgi_param`, `uwsgi_read_timeout`,
  `charset_types`, `http2`, `http2_max_concurrent_streams`,
  `proxy_buffer_size`, `proxy_buffers`, `ssl_ecdh_curve`,
  `ssl_session_tickets` and `auth_request`. `-t` refuses each one by
  name with a reason. The classification ratchet goes 11/6/23 → 16/6/18.
- **A named_error row now refuses the start and a reload, not only
  `-t`.** Before this, a running server ignored such a row. That was
  inert while the rows were lua, perl and `daemon`. It became a hole
  when `deny` got its row: a live lobo served a file under `location /
  { deny all; }` with a 200 (`tests/shell/named_refusal_e2e.lu` is red
  on the tree before the fix).
- **The table's counts are derived.** The table has 122 rows: 48
  implemented, 49 planned and 25 `named_error`. `tools/lobo-directives`
  now writes the README's sentence from the generated page and reds
  when the README drifts from it.
- **The sendfile ask** (wolf-lang#417) now carries a measurement.
  `tools/lobo-mib-bench` ran on the 16-cpu Linux host, five interleaved rounds. A
  1 MiB response costs lobo **187 µs** of server CPU. nginx costs
  **34 µs** with `sendfile on` and **161 µs** with it off. So lobo's
  copy is within 16 % of nginx's own copy loop, and 5.5× what sendfile
  costs. The `sendfile` row now cites the issue.

## 2026-09-25 — the configs carry (the real-config corpus from 8 to 40; 2 identical loads, ratcheted; the blocked-directive table)

- **The corpus.** `tests/config-corpus/` goes from 8 configs (7 of
  them synthetic) to **40**. The 32 new ones are real configs from
  permissively licensed repositories: nginx's own packages, h5bp, the
  Ubuntu 14.04 tree, Nginx Proxy Manager, NetBox, Superset, gunicorn,
  njs-examples, crossplane, and the Flask, Puma, Laravel, Synapse,
  JupyterHub and uWSGI docs. Each carries its source at a pinned
  commit, its licence and its edits. `tests/config-corpus/INDEX.md` is
  the index.
- **The measurement.** A config loads identically when the pinned
  oracle's `-t` and lobo's `-t` both exit 0. That holds for **2 of
  40**. 7 more load on lobo and on a stock nginx build, and the pinned
  build refuses them because it has no rewrite, gzip or PCRE. 21 are
  refused by lobo although a stock nginx loads them. 8 are refused by
  both. **2 are lobo-lenient**: lobo loads them and every nginx build
  refuses them (lobo#38). One of the two is the seed's `certbot-vhost`,
  whose annotation claimed a stock nginx accepts it; that was never
  measured.
- **The ratchet.** `tools/lobo-confcheck` pins `IDENTICAL_LOADS=2` and
  `LOBO_LENIENT=2`. `tests/config/corpus_ratchet.lu` gains a
  refused-by-name class (a refusal with a message and a file:line; one
  without either is the silent class, still pinned at zero) and counts
  11 parse-clean / 6 named-delta / 23 refused-by-name / 0 silent. It
  runs native only now. At 40 configs the checked tier answers
  `unsupported — step budget exhausted`, so `corpus_ratchet_seed.lu`
  keeps the checked lane on the eight seed configs it already covered.
  Every new config has a dry-run probe: 41 in total.
- **The blocked-directive table** (in the index, ordered by configs
  blocked) is the next implementation lane's input. `user` blocks 18
  configs and is the only blocker in 5, two of which would be identical
  loads. After it come `deny` (5), `uwsgi_pass`/`uwsgi_param` (4), and
  `charset_types`, HTTP/2 and `worker_rlimit_nofile` (3 each).
- **Filed, not fixed:** lobo#36 (a quoted `\(` inside an `if` condition
  lexes as a close paren), lobo#37 (`client_max_body_size 4G`), and
  lobo#38 (the two lobo-lenient configs). No directive was implemented
  and nothing in `src/` changed.

## 2026-09-24 — the generation table (lobo#28: the rebuilds move their rows; 24 → 19 KB/req)

- **The fix.** Every `List[GenRow]` rebuild in `src/main.lu` now takes
  its list and moves its rows: `bump_live`, `on_conn_close`,
  `retire_zero`, `start_reload` and `mark_draining` declare `take gens`
  (`note_request` already did), their nine call sites spell
  `take gens`, and all **13** pushes are `push(take g)` or
  `push(take GenRow { … })`. At 0.2.16 a plain push copies a non-`Copy`
  element (`[mem.region.edge.elem]`, wolf-lang#385), and a `GenRow`
  carries a whole `config.Conf`, so the old spelling deep-copied the
  model once per row per rebuild. The one copy left is spelled:
  `start_reload`'s new row is `copy newconf`, because the reload path
  still reads `ng.conf` after it — once per reload, the copy the plain
  push used to make silently.
- **Which rebuild the instrument was seeing.** lobo#28 blamed the
  per-connection pair (`bump_live`, `on_conn_close`).
  `tools/lobo-membudget` sends 400 requests over **one** connection per
  round, so that pair runs twice per round. It could not add 5 KB per
  request. A throwaway probe build, with one `eprint` per rebuild and
  never committed, counted the calls on the plain server during one
  instrument run: **`retire_zero` 1,807**, `bump_live` 3,
  `on_conn_close` 3, `note_request` 2. The capped server counted
  1,916 / 7 / 7 / 4. `retire_zero` runs at the end of **every poll
  pass** and rebuilt the table whether or not anything retired, so
  each pass deep-copied the model, about two copies per request. With
  the change the counts are the same (1,807 / 1,917) and the copies
  are gone.
- **Measured on lobo's own instrument, five runs each side, the 16-cpu Linux host:**

  | | trunk `1055f84` | this change |
  |---|---|---|
  | per-request retention ratchet | **24 KB/req** ×5 | **19 KB/req** ×5 |
  | …through the capped proc | **26 KB/req** ×5 | **20 KB/req** ×5 |
  | round B growth (plain server) | 9,684–9,692 KB | 7,956 KB |

  This is lobo#27's pre-pin 19 / 20 again. The ratchet stays 64 KB/req
  and 17/17 checks are green on both sides.
- **Nothing served changed.** The full gauntlet is green at 28 steps,
  with 282/282 corpus lane-runs and the nginx, proxy, control and log
  differentials all byte-compared against pinned nginx/1.30.4.
- **The push census, re-run** (lobo#27's method): 807 `.push(` sites
  (406 `src/`, 401 `tests/`), of which 15 reach heap storage. Before
  this change **14 of the 15** were plain pushes, so each one copied.
  Now **1** is: the `List[AccRow]` pass record in the serving loop,
  whose element is already spelled `copy`. It only runs when an access
  output is configured, and this change reports it without touching
  it. `push(take …)` sites: 1 → 14.
- The prediction was committed before the
  edit. All six parts held: P1 the shape, P2 the 13 sites and the one
  `copy`, P3 19 ± 1 and 20 ± 1, P4 no served byte moved, P5 the call
  counts unchanged, P6 14 → 1.

## 2026-09-24 — the pin at 0.2.16 (the push that copies, the lend rule that refuses, and a CI that can no longer green-skip)

Three items. The prediction for all three was written down
and committed (`4dad50b`) before `.wolf-bin`
held the new pair; **two of its five predictions were wrong** and the
numbers below say by how much.

- **Item 1 — the pin, both halves, from the release archives by
  digest.** `[wolf]` moves 30731a6 (v0.2.14) → **93a5fe5 (v0.2.16**,
  r21, release 395302343) and `[lupin]` 6e94436 (0.1.36) → **ba357aa
  (0.1.38**, release 393623352), both staged from the release
  ARCHIVES, hashed by member name, never a clone and never
  `~/.local/bin`. The x86_64-linux archives measured on the 16-cpu Linux host are
  `84e30c05…` (wolf) and `828b5c55…` (lupin), each equal to the
  release asset's own digest.
  - **The member hashes, and the trap they carry.** `_wolf` —the zsh
    completion script— hashes `2d1e4801…` at 0.2.14 **and** at 0.2.16,
    and `wolf.bash` (`29eb2d75…`) and `wolf.fish` (`51a1b6a8…`) are
    likewise constant. The members that move are `wolf`
    (`8a70caaf…` → `b53b5328…`), `libwolf_rt.a` (`92741bfe…` →
    `c4c5f670…`), `wolf-cimport-worker` (`d46990be…` → `cf2c47a9…`),
    `wolf.1` and `README.md`. A check that hashes "the first binary it
    finds" reads the same constant at every pin on every platform and
    cannot go red at any release (an earlier lesson, re-measured here).
  - **The pairing gap is ZERO and the lane gap is one release.**
    wolf 0.2.16 declares lupin **0.1.38**; lupin 0.1.38's conformance
    pin is `2e4ca76` = **v0.2.15**, 148 commits behind this `[wolf]`
    and an ancestor of it. 0.1.38 is the first lupin any downstream
    could pin since 0.1.36 — 0.1.37's pin sat off the released line.
  - **`[std]` had to move too, and that is drift against the
    contract's "both halves".** The 2d10219 tree lobo carried **does
    not compile at 0.2.16 at all**: `wolf build` stops with **100
    diagnostics**, the first `E1014` at `std://x/tls/cert/cert.lu:846`
    under wolf-lang#401's lend rule (wolf-lang#366). wolf-std's own answer is
    commits `9ca0139` and `cccd2fd`, neither of which is in 2d10219, so
    `[std]` moves to trunk **070884c** (whose vendored binary pin is
    wolf 0.2.15 / lupin 0.1.37). Three artifacts moved, not two.
  - **wolf-lang#146 is CLOSED and the twenty-first probe agrees.**
    `wolf build --release ./src/main.lu` with **no `WOLF_MIDEND=0`**
    exits 0 at this trio — twenty measurements running said `ICE:
    mid-end broke the module` on `sc_muladd`. The probe cannot say
    which of the two moved artifacts carried the fix, so **the
    flip-back is owed and is not taken here**: the gauntlet, the dist
    tool and ci.yml still pass the flag, the shipped binary is
    unchanged, and retiring it is its own lane.

- **Item 2 — the `push` census, and the copies it implies.**
  `[mem.region.edge.elem]` at 93a5fe5 (wolf-lang#385 option 3, shipped
  in 0.2.15) makes a plain `push` **COPY** a non-`Copy` element. This
  is the first pin bump that changes what an accepted lobo program
  COSTS rather than what it means.
  - **The count, and the two numbers that were wrong before it.** The
    wave-45 plan said "12 `push` sites"; the orchestrator's grep said
    "0". Trunk carries **807** — 406 under `src/`, 401 under `tests/`
    — because lobo's sources are `.lu` and a grep scoped to the usual
    extensions cannot reach them (the seventh false-signal shape). A
    third reading was available and also wrong: the planning host's
    lobo checkout sits at `9a4a9051`, an older commit still pinning
    0.2.9 / 0.1.29.
  - **807 is not the interesting number.** The clause prices a plain
    push at nothing for a scalar, a `str`, or a struct of them, and at
    one allocation plus a byte copy per list or map reached otherwise.
    Classed by the receiver's element type against the checked-in
    `.wolfi` shapes: **15 of 806 resolved sites reach heap storage**,
    all of them in `src/`, **none in `tests/`** —

    | element type | sites | cost at 0.2.16 |
    |---|---|---|
    | `List[str]` | 128 | free (a `str`'s bytes are immutable and shared by the copy) |
    | `List[int]` | 112 | free |
    | `List[byte]` | 87 | free |
    | `List[VarSpec]`, `List[Spec]`, `List[SinkRow]` | 55 | free (structs of `str`/`int`/`bool`) |
    | `List[bool]` | 5 | free |
    | **`List[GenRow]`** | **13** | **a deep copy of a whole `config.Conf` (~30 lists) per push** |
    | **`List[AccRow]`** | **1** | an `obs.Access`; already spelled `copy` |
    | **`List[List[byte]]`** | **1** | **the whole response body — the per-response gathered write** |

    (Four sites the resolver could not type are listed in the census
    output and read by hand: two `"index.html"` into a `List[str]` and
    two bytes into a `List[byte]`, all free.) **Zero `push(take …)`
    existed in this repo before this bump.**
  - **The one on the serving path is fixed, not shrugged at.**
    `serve.lu`'s `(mut parts).push(body)` feeds `net_writev_head`, so
    at 0.2.16 a plain push would copy **the whole response body, per
    response**, on exactly the path earlier work and lobo#22 spent two sprints
    clearing of copies. `body` is dead after the push, so it takes
    `take` (`b6a9240`) and costs nothing.
  - **The cost that remains, measured on lobo's own instrument.**
    `tools/lobo-membudget`, same checks, same config, before and after:
    per-request retention **19 KB/req → 24 KB/req**, and through the
    capped proc **20 → 26 KB/req**. Both are inside the 64 KB/req
    ratchet and 17/17 checks stay green. The +5 KB is the generation
    table: `bump_live` and `on_conn_close` fire per connection and
    rebuild `List[GenRow]`, so each accepted connection now pays a deep
    copy of the config model per row. Routed as **lobo#28**, not fixed
    here: making the five rebuilds take their list and MOVE their rows
    is a refactor, not a pin bump's side effect.
  - **wolf-lang#438's index-store question is still open**, so
    lobo's index stores are counted and reported, not changed: there
    is **no `Map` anywhere in `src/`**, and no `xs[i] = v` store of a
    non-`Copy` value.

- **Item 3 — the CI that reported success having run nothing.**
  `ci.yml`'s acquire step answered `toolchain=none` and exited 0 when
  `WOLF_CI_TOKEN` was absent, and every step after it was guarded on
  `== 'full'`.
  - **Seen, before it was fixed.** The secret name was deliberately
    misspelled on this branch (`17cbeaf`) and the job **went green in
    nine seconds**: run **35957256102**, job `gauntlet` `success`,
    04:49:06Z → 04:49:15Z, with **twelve of sixteen steps skipped** —
    `build pinned wolf`, `stage .wolf-bin`, `build pinned nginx`,
    **`lobo-gauntlet` itself**. lobo's only automated gate could be
    switched off by a secret lapsing, and the check mark would look
    exactly like the 6–8 minutes a real run takes.
  - **The fix is wolf-lsp#28's shape**: one composite action,
    `.github/actions/acquire-toolchain`, that reads the three revs from
    `wolf-toolchain.toml`, clones each sibling at its pinned rev,
    **keeps git's stderr on every failure path** and **treats absence
    as failure**. There is no output value meaning "no toolchain"; a
    job that reaches the next step has one. Every `if:
    steps.acquire.outputs.toolchain == 'full'` guard is gone.
  - **Seen red before it was trusted.** The same misspelled secret
    against the new action reds at the acquisition: run
    **35957399446**, `failure`, annotation *"the pinned toolchain
    cannot be acquired — the sibling repositories are private and this
    job has no token for them"*. The real secret is restored in
    `f587b21` and the head's run acquires and runs the gauntlet in
    full.

### What the pin cost this repository, honestly

**27 distinct sites in seven files did not compile at 0.2.16**, and
they are two different things that a report must not blend:

- **11 are TRUE finds** under wolf-lang#366's lend rule (0.2.15), every
  one a place lobo handed a value out of something it was only lent —
  `conf_for`, the four `ReqOut`/`ConnStep` constructors,
  `conn.tls_conn`, `shell.gen_new`, `shell.reload`, and two in the
  tests. Fixed with `take` where the caller gives the value up (free)
  and with `copy` only where it genuinely escapes. The two SERVING
  callers of `conf_for` take neither: they read the Conf through the
  new `conf_index` and LEND it into the call, because the compiler's
  own `copy` fix-it there is a deep copy of the whole model **per
  connection step**. `note_request` grew a `note_needed` companion for
  the same reason — the per-request path pays a comparison, as its doc
  comment has always claimed.
- **16 are wolf-lang#449, an OPEN 0.2.16 regression.** The new E1002
  exclusivity leg flags a `mut` claim that is not in the outer call's
  argument list at all: a claim inside a branch or a handler arm is
  reported as "a second claim inside the outer call's extent" of a call
  that comes LATER in the same function. Every release through 0.2.15
  compiles the same code and lupin 0.1.38 runs it. boreutils hit it at
  12 sites in 7 of 15 utilities and filed it; lobo is the second
  downstream. Worked around under the issue's number — the message is
  chosen before the one claim, and the `mut` parameter moves LAST on
  the five helpers the bad walk names (the issue's own `l2` control) —
  and every workaround is marked to be reverted when #449 lands.

**A 22-line witness, narrowed here and added to #449:** the trigger
needs **both** arms of an `if`/`else` to claim the same **non-`Copy`**
place, and a later claim after the branch. `if` without `else`
compiles; the same shape on an `int` compiles; 0.2.14, 0.2.15 and
lupin 0.1.38 all print the right answer.

### The predictions, and the two that were wrong

| # | predicted | measured | verdict |
|---|---|---|---|
| P1 | ≤ 12 heap-reaching push sites in `src/` | **15** | **WRONG** — by three, and the error is the whole `List[GenRow]` family |
| P2 | zero of them on the per-request serving path | **one** — `serve.lu`'s gathered write | **WRONG** — and it was the most expensive one in the tree |
| P3 | `[conf.exit]` moves no gauntlet row | zero rows moved | right |
| P4 | no `move` on a `Copy` place, so no new refusal | zero `move` expressions in `src/` or `tests/` | right |
| P5 | source motion is the 13 `.wolfi` stamps + 2 constants, ≤ 2 red rows | **27 sites in 7 files, plus a forced `[std]` bump** | **WRONG** — the bump was nothing like mechanical |
| P6 | the token-absent run is green in under 60 s having run nothing | green in **9 s**, 12 of 16 steps skipped | right |

Three of six right. P5's failure is the interesting one: the
prediction was written from the pin file's own ritual, which has
described every bump since 0.2.8 as a stamp change — and the ritual
was true right up until a release changed the lend rules.

## 2026-09-15 — the race (lobo#23: the master removes a killed hand's socket; lobo#24: the test's own startup race; lobo#20: the ref tree takes its own pin)

- **lobo#23, measured first.** `control_unix_e2e.lu` was run in a loop
  on the M5 Pro laptop (macOS arm64, v0.2.14): twelve copies of the tree at once
  beside twelve busy loops, 50 runs each, both lanes. **At trunk
  `cdf9149`: 0 of 1,200 lane-runs red on the race** (20:52:59–20:59:30Z,
  load(1m) rising to 35.4). The 3 reds were native 180 s ceilings, which
  turned out to be lobo#24 below. Pilots agreed: 0 of 40 at 18 spinners,
  0 of 60 in parallel, and 0 races in 480 lane-runs with twelve
  file-churning loops added. So under load alone N is past 1,200
  lane-runs on this box, and lobo#22's one red in three gauntlets does not
  reproduce by load alone.
- **The window, read off the runtime.** `NetTable::close` does
  `drop(listener)` and THEN `remove_file(path)`. From the drop on, the
  master's 50 ms `control_reachable` probe is refused, so the shutdown
  tail stops waiting and `os_kill`s a hand that is alive and has not
  unlinked. The 1 s budget running out is the second way to get there.
  Both leave `<sock>.wN` behind. To make N measurable, a DYLD interpose
  (scratch, never committed) delayed `unlink(2)` of a `.w1` path by
  **100 µs** inside the real binary. **At trunk: 572 of 600 lane-runs
  red** (285 checked with `worker-exited worker=1 reason=signal` and the
  `:207` trap, 287 native `trap(assert)`, 1 native ceiling), 27 green
  (21:25:50–21:30:26Z). A 300 µs delay and up read 120 of 120 red.
- **The fix is the master's, as the issue proposed.** `forget_endpoint`
  in `src/main.lu` removes a reaped hand's `unix:` endpoint path, after
  both reaps: the shutdown tail's, and the supervision loop's (an
  unreachable hand, under `quit` or before a respawn). The master MINTED
  that path (`worker_endpoint`, which already removes a SIGKILLed
  predecessor's file by the same rule), and the hand that bound it is
  dead when this runs. A loopback endpoint has no file. **After, the
  same loops: 0 race reds in 600 amplified lane-runs** (599 green, 1
  native ceiling from lobo#24; 21:35:41–21:40:12Z) **and 0 in 1,200
  unamplified** (21:40:30–21:43:29Z, load(1m) to 30.5).
- **A witness that does not wait for the scheduler:**
  `tests/shell/control_unix_killed_hand.lu` SIGSTOPs hand 1 (found by
  this checkout's binary path and its `--worker-control` argument),
  sends `stop`, and requires the master to kill it (`worker-exited
  worker=1 reason=signal` in the error log) and leave no `.w1`. **At the
  unfixed binary it is red on every run** (checked trap at `:167`, the
  `.w1` assert, with the kill in the log); after the fix it is green on
  both lanes. Corpus 280 → **282** lane-runs.
- **lobo#24 (filed here): a second race in the same file, in the test.**
  `wait_alive` waits for the MASTER to answer, and the test then asserts
  on the hands (`:175` their socket files, `:182` their `serving` rows)
  before they have exec'd and bound. Under load that is 4 checked reds
  in 1,200 lane-runs of the post-fix loop. And an assert that traps
  after the spawn orphans the master, whose inherited stdout (`lsof`:
  fd 1 a `PIPE`, PPID 1) holds `conform-run`'s pipe open, so the native
  lane read a 180 s ceiling with no line. The test now waits for both
  hands to serve, and every post-spawn failure goes through `bail`,
  which stops and kills the master before it asserts. **1,200 of 1,200
  lane-runs green** in the same loop (21:51:53–21:54:36Z, load(1m) to
  26.4). A planted failure at `:124` now reds in 1.9 s on both lanes
  with no process left, where it was a 180 s ceiling. `bail` asserts
  `"{msg}"`, not `msg`: the native tier refuses a bare name as an assert
  message and accepts an interpolation, **wolf-lang#398**.
- **lobo#20, the ref tree takes its own pin.** `tools/lobo-stage-ref`
  stages a second tree's `[wolf]`/`[lupin]`/`[std]` from ITS OWN
  `wolf-toolchain.toml`. Matching pins keep the one link. Otherwise
  it uses the tag's release archive checked against the asset's sha256
  digest (`--from archive`), or a build at the rev with ci.yml's version
  stamp (`--from source`), plus `git archive` for std. The ref's own
  `lib-toolchain.sh` has the last word. ci.yml's ref step calls it with
  `--from source`. **Two CI runs red on the way, both at the step's
  first network call:** 35029511177 read no digest, and 35030562781,
  once the tool printed gh's own error, named the cause: the org forbids
  a fine-grained token with a lifetime over 366 days the REST API, and
  `WOLF_CI_TOKEN` is one, while git over HTTPS still serves it
  (registered in the lobo#26 report for the token's owner).
- **The proof run: run 35032387634**, keepalive N=1, one hand,
  `ref_tree=6b74032` (trunk at lobo#19, **wolf 0.2.12**) against lobo#26
  (**wolf 0.2.14**). The ref step printed `the ref tree accepts its
  toolchain — wolf 0.2.12 (wolfgang, pin a7f517e)`, and both legs ran.
  Predicted before dispatch, then measured: syscalls per request
  identical (six rows 1.000, `poll` 0.031/0.033, `brk` 0.010/0.010);
  **µs cpu a request 26.7 → 26.5**; req/s 1.040 and 0.995 in the two
  windows; `net_writev` → `net_writev_head` the one renamed row; every
  other leaf inside the ~0.3-point floor. **The compiler bump is not
  visible on this path.** One prediction was wrong: the dso split moved
  by 1.2–1.3 points on kernel and libc against "within 1 point".
  docs/PROFILE.md's lobo#26 addendum has the table.
- **Filed, not left as sentences:** lobo#24, wolf-lang#398. The token's
  REST refusal goes to the orchestrator in the report; it is the org's
  secret, not lobo's code.

## 2026-09-14 — the lobo half (the pin at v0.2.14 with the string runtime; lobo#21's one word; the head enters the gather as a `str`; #298's number re-read and not moved)

- **The pin moved first and alone.** `[wolf]` a7f517e (v0.2.12) →
  **30731a6 (v0.2.14)**, `[lupin]` 0.1.33 → **0.1.36**, `[std]`
  bd12ef5 → **2d10219**, every binary from the release archives by
  digest (`80407e31…` darwin / `13b4de6d…` linux for wolf, `41f21002…`
  / `31f97dac…` for lupin), whole archive pair, no source build.
  **wolf-std's own trunk pin is v0.2.12** (`vendor/upstream/PIN` =
  a7f517e): no wolf-std commit pins 0.2.14 when this lane runs, so
  `[std]` is the nearest read-not-guessed sha, one release behind
  `[wolf]`, and the note says so. Predicted before the first build,
  measured after it: **exactly one row** moves under the new compiler
  (lobo#21), **0 of 150** files re-lay under the formatter, **#146 is
  still open** (twentieth measurement: the same `sc_muladd` ICE
  without `WOLF_MIDEND=0`), and both std trees compile under 0.2.14
  with that one lobo row as the only error — the std move is a choice,
  not a necessity. **One prediction was wrong:** the `.wolfi` were
  called stamp-only and moved 34 lines, not 14 — `[std]`'s dep hashes
  for `std.net` and `std.x.tls.client` reach five surfaces' hashes
  through the dep list. `[wolf]`'s half moved no hash (#292, third
  bump to test it).

- **lobo#21 — the one word.** `acc.addr = copy pl.pt.authority`. The
  row is the pool-resolved-to-nothing 502 arm — no success path, never
  the profiled static path — so the copy's cost is one ambient
  allocation of the authority's length per such 502, beside a
  gateway-error body that already allocates. Decided from where the
  row sits rather than from taste; restructuring not warranted.

- **The head enters the gather as a `str`** (wolf-lang#299 consumed,
  `[os.net.writev.head]`). `serve_file`'s plaintext arm calls
  `net_writev_head(sock, head, parts)` where it built `head.bytes()`
  into a two-part `net_writev`. Predicted −288 B and one list per
  response in `region resp`'s ledger and 0 change in retained bytes;
  **measured −288 B to the byte** (`region_bytes(resp)` re-read after
  the write on a probe build: 1,472 → 1,184) and retained bytes moved
  +12 B on a run whose nginx control read 8 — the instrument's floor.
  The wire is unchanged: `tests/serve/writev_sizes.lu` and the
  differential guard it, both green.

- **#298's number, re-read, has not moved — the issue stays open.**
  `tools/lobo-strings`, keepalive, three trees on one box: trunk @
  0.2.12 **2,386 B/request**, the pin @ 0.2.14 **2,389**, head @ 0.2.14
  **2,393**, nginx 0/8. Against 6,373 / 2,315 that is the same
  retention lobo#10 left, and neither of wolf-lang#373's clauses could have moved
  it here: #191 frees `str` work built inside regions, and lobo's
  static path builds none there; #299 removes a region-charged copy
  this number never saw. What still allocates, by leaf, is on #298
  with the run ids: the runtime's list headers and `net_read`'s copy —
  #298's own items 1–3 and #374. The count is not instrumented in this
  repo; wolf-lang#373's materialization-counter ask stands (registered below).
  The profile leg ran on the CI runner in the earlier legs' shape: run
  34901037713, keepalive N=1, lobo#22 vs its own pre-item-3 commit
  `4bf3721` on the same pin (lobo#20's constraint, handled as lobo#19
  did); the rows are in docs/PROFILE.md's lobo#22 addendum.

- **W8 not re-run, not re-argued** (B1). Nothing here can move it.

- **Registered, not left as sentences:** the `control_unix_e2e`
  shutdown race (the master's 1 s post-`stop` budget before `os_kill`
  leaves a hand's socket file behind under load — one red in three
  gauntlets, 5/5 green re-runs) — lobo#23; the
  materialization counter #298 needs before its headline can be
  re-derived — wolf-lang#380.

## 2026-09-12 — the residue (the pin at v0.2.12 with the pass B3 owed; the route below the profile's resolution; one fix measured and reverted)

- **lobo#16 — the pin moved, and the formatter pass finally ran.**
  `[wolf]` c9237c1 (v0.2.11) → **a7f517e (v0.2.12)**, staged from the
  release archive by digest (`sha256 6be493a9…`), whole archive pair,
  no source build; v0.2.13 was not tagged when this lane ran.
  **FOUR formatter commits ride the span, not the one lobo#16 named** —
  #303 (`0c47664`), #314 (`491b65f`), #339 (`e47567b`), #340
  (`5a27527`). lobo#16 expected #339 at a later pin ("a second pass,
  not this one"); its fix is inside this tag, so the second pass IS
  this pass, and **#339, not #303, is what moved the tree**.
  **Measured with the RELEASE binary: 30 of 149 `.lu` re-lay**
  (PREDICTED 28). Exactly one file, `src/main.lu`, carries #303's
  mixed-shape chains — the three at 1377/1385/3018 lobo#16 tabulated;
  the other 29 are #339's, almost all the orphaned receiver-dot line
  rejoining its call. #314 and #340 move nothing here. Zero behaviour:
  the gauntlet is green on both sides and every `.wolfi` hash is
  unchanged across the re-lay.
  **The prediction was wrong by two, and the error was upstream's.**
  v0.2.12's release notes record "lobo `1148318` 28 files" — this
  repo's exact trunk sha, measured off a branch build. wolf-std logged
  the identical +2 in the same span (F-0124: 33 predicted, 35
  measured, twice). Filed as **wolf-lang#363**; the note's *effect*
  claims reproduce exactly here (string-free over-width code lines
  **8 → 0**), so only the file count is wrong. The rule for the next
  bumper: a re-lay count is only as good as the binary it was taken
  with.
  **What else the new binary changes here: nothing, measured.**
  #329's W0318 and #326's W0601 are new warnings and this corpus
  denies warnings on every declared lane — 300+ lane-runs green,
  neither fires. All 14 `.wolfi` moved by exactly one line (the
  stamp) with **every export_hash and pkg_hash byte-identical** across
  both the bump and the 30-file re-lay — the first test of #292's
  content-only rule over a layout change, and it holds. #146 is
  **still open** at v0.2.12 (nineteenth measurement): a release build
  without `WOLF_MIDEND=0` still ICEs on `sc_muladd`. wolf-lang#357's list
  literals and wolf-lang#358's papercuts are 0.2.13's, not in this tag.

- **lobo#18 — half the route's residue taken, half measured and given
  back.** lobo#17 left 0.31% of a keepalive hand in two rows, neither a
  scan. `build_index` now resolves **one route row per location** —
  the effective `alias`/`root`/`index`/`proxy_pass`, under the same
  innermost-wins rule the per-request readers applied — plus a
  trailing row for "no location matched", which is the server's own
  answer because `match_location` reports the server as the location
  then. `http.decide` reads three fields where it made five bucket
  walks; `proxy.plan` reads one instead of a sixth.
  **Measured, two trees on one VM** (profile run 34676662943,
  keepalive N=1): `config.child_row` **0.14% → gone** (under the 0.1%
  cut), the predicted direction. `proxy.plan` **was already under the
  cut on the base tree** — the row lobo#17 sized at 0.13% at the 0.2.11
  pin does not read 0.13% at 0.2.12 — and the early-return hoist left
  it at **0.11%**, no better. **The hoist did not pay and was reverted
  (`93babac`)**: `plan` returns `Plan` by value, so every path builds
  the twelve-field literal anyway, and a 0.13% row does not earn a
  public `any_pass`, a `Conf` field and a branch. lobo#18's second
  half is reported NOT TAKEN, by measurement.
  **The route is now below this profile's resolution, and that is the
  close of the arc.** `wolf_rt::str::str_find` — which neither tree
  changed — reads 0.89% on base and 0.61% on lobo#19 in these same two
  windows, so run-to-run noise is ~0.3 points, larger than either
  residue row. No precise delta is claimed and the 0.31% → N
  arithmetic lobo#17's table invited is explicitly not done. A further
  lever needs a sharper instrument before it can be priced at all.
  `tests/config/route_row.lu` holds every resolved row against the
  five calls it replaces — each `ref_*` reader is the pre-change code
  verbatim — over eight config shapes including the parity bar's own,
  two live generations and the out-of-range reads; three lanes green.

- **The W8 bar was not re-argued and not re-run** (lobo#19 item 3). It
  stays at defaults (B1). Nothing here moves a W8 number: both rows
  sit far under the parity instrument's floor, as lobo#14's did.

- **The profile rig cannot span a pin bump** — filed as **lobo#20**.
  The ref-tree leg symlinks ONE `.wolf-bin` into a ref worktree
  whose own `wolf-toolchain.toml` then refuses on identity drift, so
  `ref_tree=1148318` died at "build the ref tree" (run 34676503607).
  The baseline used instead is this branch's own pre-item-2 commit
  `5163f11`, already past the bump — which isolates the source change
  exactly but says nothing about what the compiler bump did to the
  hand. A pin-bump lane is precisely the one that most wants that
  comparison, and it is the one that cannot have it.

## 2026-09-11 — the route (the per-request config scan indexed once at load; B1 ruled; B3 measured as a no-op at this pin)

- **lobo#14 — the route stopped re-reading the configuration.**
  `serve.handle_request` ran `proxy.plan(c, norm)` on every request and
  `http.route`'s `match_location` beside it, so a STATIC request walked
  the whole `c.names` arena four ways to learn that nothing proxies it
  (lobo#13 priced the printed rows at 0.6–1.0% of a 34.2 µs keepalive
  request). The fix is a **table built once at load and carried by the
  `Conf`**, not the per-path memo the issue proposed: the model is
  immutable after parse and a reload builds a NEW `Conf`, so the index
  needs no generation key, no invalidation and no staleness witness —
  it IS the generation. `build_index` adds `ix_http`/`ix_server`, the
  first server's `location` blocks in ROW order
  (`loc_row`/`loc_mod`/`loc_prefix`) and every row's direct children
  counting-sorted into buckets (`kids`/`kid_at`/`kid_n`). `proxy`,
  `http` and `config/logconf` dropped their private copies of the four
  scanners.
  **Measured, two trees on one VM** (profile run 34631696981, parity
  34631705651): `proxy.first_http` 0.26%, `http.child_arg1` 0.23%,
  `http.first_server` 0.14% and `http.index_list` 0.13% are **gone**;
  what stands where they stood is `config.child_row` 0.18% and
  `proxy.plan` 0.13% — **0.76% → 0.31% of the hand's cpu**, 0.45 points
  recovered (PREDICTED "under 0.15%": right on shape, optimistic on
  size; `docs/PROFILE.md` names the two residues and the follow-ups
  they want). No syscall row moved, on either tree. **The parity leg
  says the change is NOT VISIBLE — lobo#17 ÷ trunk 0.990x / 0.990x /
  0.992x / 0.983x on the four cells, every median inside the predicted
  [0.98, 1.02] and every bracket at 1.00 — which is what it predicted
  and what it was run to establish: the profile can see this change and
  the bar cannot. The count does not claim the bar.**
  **Nothing routes differently, and the test is the proof**:
  `tests/config/route_index.lu` carries the pre-index scanners verbatim
  as `ref_*` and holds the index against them — the location table
  (rows, order, modifier, prefix), `child_row`/`child_arg1` over every
  block × a twelve-name battery plus the top level and out-of-range
  keys, and the buckets partitioning the rows — across seven configs,
  including two generations alive at once each answering under its own
  table. All three lanes.
- **B1 — the parity bar's configuration: ruled (2026-09-11).** The bar
  stays at the DEFAULT on both sides and the `reuseport`-flagged number
  is reported beside it on the same VM, labelled as flagged: a flag must
  not be able to hide a regression on the default path. `tools/lobo-parity`
  is unchanged; `docs/PARITY.md` records the ruling where the bar is
  defined, and the gating row on every shape is the default's.
- **B3 — the `wolf fmt` pass: 0 files, measured.** lobo's `[wolf]` pin
  is 0.2.11 (`c9237c1`, 04:57) and wolf-lang#303's chain fix is
  `0c47664` (09:15), four hours later, so the pinned formatter still
  lays a chain per arm. `wolf fmt --check src tests` exits 0 over all
  148 `.lu`, and #303's own witness reproduces at the pin. The three
  mixed-shape chains waiting for the pass (all in `src/main.lu`) and
  the pass itself are **lobo#16**, owed by whichever lane next moves the
  pin past `0c47664`.
- Gates: gauntlet GREEN exit 0 at `b6f29f2` (277/277 lane-runs, the
  three new ones this lane's) on macOS arm64 and on the ubuntu runner
  (run 34631690844).

## 2026-09-11 — the herd (the two candidates measured alone; `listen … reuseport` taken as nginx's flag; the cross-hand split; #302 idle held)

lobo#5's two candidates, each ALONE against trunk `d3dec23` on one
VM, predicted first (`docs/PROFILE.md`'s lobo#15 addendum).

- **(a) a zero accept budget is an unbudgeted park**, not a try-once:
  v0.2.11's `set_deadline` clears at `ms <= 0` and `try_then_park`
  parks unbounded. A probe branch (never merged): the count
  moved no per-connection row (`accept4` 1.07, `poll` 1.27); at idle
  ONE hand of four answered the master (three parked mute, `futex`
  784 → 1,373/s — one ~196/s clock per parked wait, posted on
  wolf-lang#302); the parity set REFUSED on a keepalive run stalled
  at 0.446x (a hand parked with its connections); the gauntlet RED at
  the corpus (`prefork_e2e.lu`, `control_unix_e2e.lu`: a hand's own
  endpoint mute after one GET). wolf-lang#267's try-once accept is
  the surface that would make the candidate exist; posted there.
- **(b) `listen ADDR reuseport;` — nginx's opt-in flag, taken.** Each
  hand binds its own `SO_REUSEPORT` member (`bind_listener`), the
  master binds nothing; `unsupported` (windows) falls back to the
  bind without it and stands by, said once; macOS honored as nginx
  honors it (the newest member takes all — `docs/WORKERS.md`).
  Count, close N=4: `accept4` 1.09 → 1.00, `epoll_ctl`/`epoll_wait`/
  the eventfd pair → 0, `futex` 0.35 → 0.12, `poll` 1.27 → 1.58 (the
  probe finds an empty own queue), **10.29 → 9.76 vs nginx 10.13**.
  Parity (VALID): **N=4 close lobo#15 ÷ trunk 1.044x** [1.028, 1.053],
  79.6 → 73.3 µs a connection; **nginx ÷ lobo#15 1.089x MET** beside
  nginx ÷ trunk 1.138x; keepalive 1.016x. Profile over all four hands:
  zero EAGAIN, no `wolf-reactor` thread. The default stays nginx's
  (the inherited socket): the bar's gating row is 1.138x NOT MET, the
  flagged row 1.089x MET, both in the ledger. Witness
  `tests/shell/reuseport_e2e.lu`.
- **Item 2 — the cross-hand split.** `tools/lobo-profile … N all`:
  perf over every hand, `--sort pid`/`--sort cpu`, and a tracer-free
  per-hand `/proc` split (cpu, `syscw` as requests, µs a request,
  voluntary/involuntary switches). Keepalive N=4: the four hands
  within **1.01x** of each other at 31.6–32.0 µs; **0.35 involuntary
  switches a request** (close 0.04–0.10); the switch/wake rows ~10
  points of the union. The ~6 µs is preemption, paid evenly — named,
  partly priced, not a row lobo owns; the lever is lobo#13's user-space
  rows. `--sort cpu` read `-001` until `--sample-cpu` (50bf8ce).
- **Item 3 — #302 idle at the release pair**: 6,273 `futex` / 8 s,
  784/s, ~196/s per hand, all errors; nginx 0. Holds.
- Tools: `LOBO_LISTEN_ARGS` / `LOBO_REF_LISTEN_ARGS` per binary in the
  parity, count and profile legs; ci inputs `listen_args`,
  `ref_listen_args`, `profile_hands`.
- Gates: gauntlet GREEN exit 0 at d3dec23 and 7bd615f (274/274
  lane-runs; macOS arm64); CI gauntlet green; lobo#5 closed.

## 2026-09-11 — the gap closed (the release pair by digest; the pairing one release each way; the linux profile that names what remains of W8)

Three items; the count settled at lobo#12, so this sprint's deliverable
is the timing profile — every number was written down before its run.

- **Item 1 — the release pair.** `[wolf]` moves fc07cc5 (the lobo#12
  dev sha) → **v0.2.11** (`c9237c1`, r16, release run 34596068449)
  and `[lupin]` 0.1.29 → **0.1.33** (`18de030`), both staged
  from the RELEASE ARCHIVES by digest — darwin `a91b77c0…` /
  `685fa60f…`, x86_64-linux `c638856e…` / `31c2075c…` — and the whole
  archive pair (the driver, `libwolf_rt.a`, `wolf-cimport-worker`),
  never a build on this box (the disk held ~9 GB beside two compiler
  lanes). The main checkout's `.wolf-bin` is restaged the same way
  (the fc07cc5 pair kept in the lane's scratch), which every lane's
  worktree symlinks; the main checkout at trunk refuses its own tools
  until fast-forwarded, as lobo#10–lobo#12 recorded. `OPENSSL_BIN` was in
  the lane's shell from the first gauntlet; lobo#12's red did not recur.
  - **The pairing shape, stated.** wolf 0.2.11 declares lupin
    **0.1.32** (pin e0ce018 — the release was cut before 0.1.33
    tagged); lupin 0.1.33 declares wolf **662b14c = v0.2.10** (wolf-lang#306
    through wolf-lang#328 are past it). **One release each way at the tags**:
    lobo#12's gap was two releases at a dev sha; this is narrower, and it
    is NOT called closed. What IS measured: the 63 lupin-lane files of
    this corpus agree with their headers on both machines (272/272
    lane-runs at the release pair, 63 of them lupin's), and nothing in
    `src/` or `tests/` spells a clause on either side of the gap
    (wolf-lang#315's fn values and channel payloads, wolf-lang#317's `then`, wolf-lang#324's
    `Map`, wolf-lang#322's built-`str` site, wolf-lang#328's operator dispatch here;
    the leading `else`, range arm, `then`, E0409 either side,
    E0416, one `T` per call, E0206 there — all grepped at the bump). A
    sentence about lobo's corpus, not about the pairing; the pairing
    closes when a lupin tag declares v0.2.11 and a wolf tag declares
    it back.
  - **What the pin carries, classed at the bump and PREDICTED in
    `docs/PROFILE.md`'s lobo#13 addendum before `.wolf-bin` held it.**
    The runtime's delta `crates/wolf_rt/src/` fc07cc5..v0.2.11 is five
    files — `lib.rs`, `map.rs` (new, wolf-lang#324), `list.rs` (+23:
    `alloc_in` widened for the closure seam, `list_from_bytes` for
    `pairs()`), `native.rs` (+18: `__wolf_rt_closure_alloc`),
    `task/chan.rs` (+151: payload boxes) — and NONE of `fs.rs`,
    `net.rs`, `str.rs`, `signal.rs`, `reactor.rs`, `poll.rs`: the
    serving path and the parked signal proc run fc07cc5's code byte
    for byte. wolf-lang#315 (every fn value a pointer to a callable record;
    payloads in boxes): ZERO in lobo's source — no fn-typed value, no
    channel. wolf-lang#317 (`then`): zero — no bare `if`. wolf-lang#324 (`Map`): zero —
    the kind table, the head memo and the connection table are lists.
    **wolf-lang#322 (`[mem.region.escape]`, the one rule that could red the
    build)**: read against all four region blocks — `serve.serve_file`'s
    `resp` and `chunkr`, `budget.body_small`'s and `body_stream`'s
    capped pair — each builds `List[byte]` only, every `str` inside
    is lent from outside, every tail is a scalar (`206f5ab`'s `wcode =
    wcode`), so no built-`str` site can escape: PREDICTED ZERO. wolf-lang#328
    (operator dispatch): zero — no trait, no impl. #146 re-probed an
    EIGHTEENTH time at this pin: `WOLF_MIDEND=1` still ICEs on
    `sc_muladd`'s dominance (`%19 is not dominated by its
    definition`); `WOLF_MIDEND=0` stays.
  - **The census, predicted then measured.** Predicted: every gauntlet
    row identical to trunk's. Measured (the two gauntlet logs' 75
    summary rows diffed, fc07cc5 pair GREEN 12:09–12:13Z, release pair
    GREEN 12:15–12:21Z, both exit 0 on macOS arm64): **identical** —
    corpus **272/272** lane-runs (63 lupin), differential 3/3, proxy
    8/8, control 9/9, logdiff 4/4, signal 21/21, prefork ok, replay
    2/2 byte-identical, membudget 17/17, resolver 9/9, tls-interop 8
    cases 0 red, tls-renewal, acme, dist smoke — only pids, which hand
    a held connection landed on, and the stamp strings differ. E1010:
    **zero**, both tiers build. fmt: zero (wolf-lang's own wolf-lang#317
    measurement over this tree, confirmed by the gauntlet's fmt
    step). **The `.wolfi` motion is the first test of #292's
    content-only rule at a pin bump**: predicted fourteen files, one
    line each, every hash unchanged; measured **14 insertions, 14
    deletions, `toolchain 0.2.10 → 0.2.11` and nothing else** — lobo#12's
    "the next pin moves only the header stamp" came true.
  - **The IR, predicted then measured — wrong by one site, not
    lobo's.** Predicted byte-identical modulo stamps (the WIR at
    fc07cc5 carries zero closure records). Measured: WIR of
    `src/main.lu` 174,425 → 174,426 lines, **9 diff lines** — the two
    stamp strings, one length constant, and `std.str.each_word`'s
    callback call taking wolf-lang#315's record-leading shape (`%138 =
    load.ptr %1, %3; call.ind %138(%1, %137)` where fc07cc5 wrote
    `call.ind %1(%137)`): the one `fn`-typed parameter in the PINNED
    STD TREE that this program links, and nothing in lobo calls it.
    Release LLVM IR 349,020 → 349,025 lines, 35 diff lines with
    metadata numbers normalized — the same site, plus `!noalias`
    scopes on eight byte loads in that function. **Zero motion on the
    serving path**, 1,191 WIR functions / 1,192 LLVM defines both
    pins. The lesson for the next pin's prediction: "no fn values in
    lobo" is a sentence about `src/`; the linked std tree has one.
  - **The count at the release pair, predicted then measured** (run
    34598620069): predicted keepalive 6.25 ± 0.02 / close 10.16 ± 0.10
    because the runtime's delta touches no file on the path; measured
    **6.27 vs nginx 6.14** and **10.20 vs 10.13** — every per-request
    row (`statx`, `openat`, `read`, `recvfrom`, `writev`, `close`,
    `accept4` 1.08, `poll` 1.28 a connection) to a hundredth, the two
    and four hundredths the `futex` clock read on a slower VM (nginx's
    traced rate 13,740 → 10,720). Right.

- **Item 2 — the profile that names what remains of W8 on linux.**
  `tools/lobo-profile` gains a fifth argument **N** (`worker_processes`;
  at N > 1 a real master with N hands and worker 1 sampled, so the
  herd is in the picture), two user-space leaf tables **by dso down to
  0.1%** (`lobo-release` = lobo's frames + the runtime; libc), and a
  by-thread report (`--sort pid`; `tid` is not a perf 6.17 key — the
  first run printed nothing and said so, fixed the same hour); ci.yml
  a `profile_n` input. Four cells on the runner (keepalive/close ×
  one hand/four), each predicted in `docs/PROFILE.md` before the
  first run:
  - **By dso** (kernel / lobo-release / libc): keepalive N=1 **74.9 /
    18.5 / 6.0** (31k req/s under perf; a second VM at 47k read 79.7 /
    14.3 / 5.7 — the split is a VM-class number too, compared within
    a run only), close N=1 **81.3 / 13.1 / 5.4**, close N=4 **74.0 /
    17.2 / 8.2** with the `wolf-reactor` thread at **1.60–1.74%** of the
    hand, keepalive N=4 **74.6 / 18.3 / 6.6**. Predicted 73–76 / 17–19
    / 6–8 and 77–80 / 12–14 / 7–9 at one hand (right within a class),
    "within 2 points" at four hands (wrong: user space grows 4–5
    points at four hands — the pass's bookkeeping amortized over
    fewer requests).
  - **The timing beside it** (parity run 34598621850, VALID, the slow
    class, cores ÷ req/s = cpu a request): N=4 close **1.139x** (78.9
    vs 61.3 µs a connection, +17.6), N=4 keepalive **1.282x** (39.1 vs
    28.0 µs, +11.1), **N=1 close 0.994x — AT PARITY, 65.1 µs both
    sides**, N=1 keepalive 1.171x (34.2 vs 29.0, +5.2). Predicted
    ~1.16x / ~1.29x at N=4 — right; the one-hand close cell at parity
    was not predicted and is the sprint's finding.
  - **The top five, keepalive at one hand, priced in µs of 34.2**
    (1% ≈ 0.34 µs; the gap is 5.2): (1) the transmit path, `writev`
    inclusive ~41% ≈ 14 µs — both sides, not a gap row; (2) **lobo's
    own frames ~8–10% ≈ 2.8–3.3 µs** — `serve_main` 1.29 (the pass:
    seven per-pass lists and the walk), `serve_request` 1.12,
    `parse_request` 0.84, `head_warm` 0.61, `split_lines_strict` 0.59,
    `serve_file`/`conn_step`/`step_serve`/`handle_request` ~1.4,
    `lower_token`/`contains_fold`/`is_canonical` ~0.8, the access
    record and histogram ~0.6, and **the route's config scan**
    (`proxy.plan` + `first_http` + `first_server` + `child_arg1`,
    ~0.6–1.0% on a config with no `proxy_pass` — a row nobody had
    named, **lobo#14**); (3) **the runtime's allocations and the pages
    they fault in ~4.5% ≈ 1.5 µs** — `ambient_alloc`/`list_new`/
    `list_push` 1.23, libc `malloc`/`calloc`/`cfree` 0.75 (`calloc` IS
    `net_read`'s zeroed 4 KiB `Vec`, #298 item 3), the fault path
    ~2.5 (`do_user_addr_fault`, `clear_page_erms`: 2,315 retained B a
    request is 0.57 fresh pages, #191) — **#298/#191**; (4) **the
    `find` family 1.9% ≈ 0.65 µs** — `StrSearcher::new` 0.69 +
    `TwoWaySearcher::next` 0.90 + `str_find` 0.30, a Two-Way searcher
    built per `find` for one-to-four-byte needles — the runtime's
    shape under lobo's calls, **filed wolf-lang#335**; (5) the
    runtime's syscall wrappers 1.3% ≈ 0.45 µs (`net_writev`,
    `writev_ready`, `read_shim`, `fs_open`, a `CString` per open).
    **#299**: no row at 0.1% (a 241-byte copy is ~20 ns; its header is
    in row 3). **#302**: 0.01% of the hand (the by-thread table), the
    hand's own strace 1,529 `futex` in 8 s. **Sum: lobo ~3 µs, the
    runtime ~2.6 µs, against a measured 5.2 µs gap** — the one-hand
    keepalive gap is user space, split near evenly.
  - **Close at four hands** (+17.6 µs a connection where one hand is
    +0.0): the herd's cpu on the sampled hand ~3–5% ≈ 2–4 µs (the
    reactor thread 1.6%, the losers' `accept4` — worker 1 alone
    answered 7,012 EAGAIN in 28,779 against 21,726 connections won —
    the park's `futex`/`epoll_ctl`/eventfd, the `poll` probe, and
    `__wolf_rt_net_wait` 0.59 + `wait_ready`'s `Vec` 0.21 at 1.28
    passes a connection); the other ~13 µs is not a cpu row of one
    hand but the four hands' wall (every SYN wakes four `net_wait`s)
    and four arenas faulting at once — **lobo#5 stands**, the numbers
    posted there. `ambient_alloc` read 3.41% on one four-hand VM and
    0.87% on another: reported, not filed. Keepalive at four hands
    (+11.1 where one hand is +5.2): no row grew by more than half a
    point and the pass frequency is nginx's own (`poll` 0.15 beside
    `epoll_wait` 0.13) — the ~6 µs four hands pay and one does not
    has no row in a one-hand profile; named, not explained (a
    cross-hand instrument is the next reading).
  - **No lobo-side row taken.** The rule was lobo's and under a day:
    the pass (1.3–1.5%) is a restructure of the connection table past
    a day; the config scan (~1%, lobo#14) and `head_warm`'s key (0.6%)
    are a morning each but under the parity instrument's floor
    (lobo#12's no-op read 1.005x [0.998, 1.006]) — the share table on a
    two-tree run is what would read them, and neither was taken
    blind.

- **Item 3 — wolf-lang#302, said and confirmed.** The runtime's delta
  fc07cc5..v0.2.11 touched `task/chan.rs` alone under `task/` and
  nothing in `signal.rs`/`reactor.rs`/`poll.rs`, so the parked proc
  was not re-measured on purpose; the count leg's idle shape ran
  regardless and read **`futex` 6,269 in 8 s over four hands, all
  errors — ~196/s per hand** (lobo#12: 6,262), nginx 0, the master's
  probe 4 calls a probe, 870.5 calls/s in all (lobo#12: 872). Posted on
  #302 with the profile's price (0.01% of a hand's cpu).

- **Gates.** Local gauntlet at the fc07cc5 pair on trunk (GREEN, exit
  0, 12:09–12:13Z); local gauntlet at the release pair (GREEN, exit 0,
  12:15–12:21Z; corpus 272/272, 63 lupin lane-runs); `tools/lobo-stamp
  --check` at the pin; `tools/lobo-profile … keepalive 4` smoke on
  macOS (worker 1 selected); CI gauntlet on `92c373b` (34598610694)
  and `f9f95e7` (34598994323) green, the docs head's run in the PR;
  the count leg, the parity leg, and eight profile legs on the runner
  (four at `92c373b`, four at `f9f95e7`, two at `cf1141f` — plus four
  the lane mis-dispatched with `profile_shape="keepalive 1"`, which
  the tool refused by name, as designed). `OPENSSL_BIN` in the lane's
  shell from the first gauntlet; lobo#12's red did not recur.

## 2026-09-11 — the router takes the syscalls (wolf pinned at fc07cc5; one open that cannot park; the count and the parked task's futex measured)

Three items; two runtime syscalls become one router site; every
number was written down before its run.

- **Item 1 — the pin, and the one site.** `[wolf]` moves 4c60946
  (v0.2.9) → **fc07cc5**, wolf-lang#306 merged on trunk, dev-stamped `wolf
  0.2.10+dev.fc07cc5 (wolfgang, pin fc07cc5)` — the dev-stamp shape,
  since v0.2.10 is 62 commits behind it and wolf-lang#306 is the reason. Built
  with `cargo xtask dist` in a scratch worktree (the archive is named
  0.2.10; the binary says `+dev.fc07cc5`) and staged into the main
  checkout's `.wolf-bin`, which every lane's worktree symlinks; the
  main checkout at trunk therefore refuses its own tools on identity
  drift until it is re-staged or re-pinned, as recorded before. The
  sixty-two commits are classed in `wolf-toolchain.toml`: wolf-lang#306 is the
  point (#289 `fs_open_mode` 5, a read open carrying `O_NONBLOCK`;
  #290 `accept4(SOCK_NONBLOCK|SOCK_CLOEXEC)` and `TCP_NODELAY` paid at
  the write Nagle could hold, not at every accept); wolf-lang#296's #292 makes
  every `.wolfi` hash re-derive ONCE (the hashes are over the
  interface now, not the release string — this is the last pin bump
  that moves them); #293's E0416 (`s[a..b] = …` refused) is zero here,
  grepped; wolf-lang#288's W0601 (a `!()` tail in a unit context is a warned
  discard) is measured by the gauntlet, which denies warnings, and it
  fired nowhere; the range arms and #284's two clauses move
  nothing. The pairing gap is **two releases, named and not closed**:
  wolf@fc07cc5 declares lupin 0.1.31, `[lupin]` stays at 0.1.29 (this
  lane's contract pins `[wolf]`; the disk held one toolchain build);
  neither 0.1.30 nor 0.1.31 names the fs tier, so no lupin lane
  reaches the code the bump moves. #146 re-probed a SEVENTEENTH time
  at this pin: `WOLF_MIDEND=1` still ICEs on `sc_muladd`'s dominance
  (`%19 is not dominated by its definition`); `WOLF_MIDEND=0` stays.
  - **The site count, read off the tree**: wolf-lang#306's hand-off said one
    site; it is one serving-path site with two halves and one mirror.
    `serve.is_file_warm` (`fs_is_file` behind lobo#9's one-second kind
    table, the guard) and `serve_file`'s `fs_open` + `fs_fstat` (the
    open it guarded) become **`serve.classify`**: ONE `fs_open_mode(p,
    5)` and ONE `fs_fstat` on the handle, the kind decided off what
    came back — 0 serve through the open handle, 1 the router's
    directory arm (a 301 without a second stat), 2 a fifo, a device or
    a socket (refused: nginx's "is not a regular file", 404), `denied`
    403 (nginx's EACCES answer; a stat-first router said 404 to an
    unsearchable parent, now it says what nginx says), the open's `io`
    (ENOTDIR through a file, ELOOP, a name too long) 404 as before.
    The kind table's kind half is retired with the stat it remembered
    — there is nothing left to remember and no second in which a swap
    for a fifo could park a hand; lobo#10's head cache and date memo stay
    on the same struct. The mirror is `dryrun.stat_note` (`-t
    --request`'s prediction), which classifies the same way so the
    prediction and the demonstration keep agreeing; it is not on the
    serving path. `budget.lu`'s open (the capped proc's, on a path the
    router already classified) and `obs.lu`'s log open do not move.
    **A path with a trailing slash asks its index candidates directly
    and never opens the directory** — nginx's index module's shape —
    so `GET /` costs what it did, not an extra open+fstat+close.
  - **The witnesses.** `tests/serve/classify.lu` (a regular file is
    kind 0 with an open handle whose read is the file; a directory 1;
    a missing path 3; a file that appears or goes is seen AT ONCE —
    lobo#9's test pinned a one-second memory of a deleted file, and that
    memory is what this sprint retired; a FIFO made by `mkfifo(1)`
    answers kind 2 in 0 ms). `tests/serve/fifo_e2e.lu` (a real lobo
    with a writerless fifo under its root answers `GET /hole.html`
    **404 at once** and serves the file beside it after: the hand was
    never parked). `tests/serve/classify_e2e.lu` (lobo#9's
    `file_kinds_e2e.lu` rewritten: a swap for a directory is nginx's
    301 at once, not a 404 inside a window). The negative control was
    run by hand: `fs_open_mode(fifo, 0)` — the old open — parks until
    `timeout` kills it (exit 124); mode 5 answers a handle in 0 ms,
    kind 2.
  - **The census, predicted then measured.** Predicted: the corpus row
    moves by one witness, every other row identical. Measured
    (gauntlet at the pin, macOS arm64, GREEN exit 0): **corpus 270 →
    272 lane-runs** (the new witness on its two lanes; the two
    rewrites are one-for-one), differential 3/3, proxy 8/8, control
    9/9, logdiff 4/4, signal 21/21, prefork 38/38, membudget 17/17,
    resolver 9/9, replay 2/2, metrics, dryrun, shell, confcheck, tls,
    acme, dist — identical. Two `.wolfi` motions, each its own
    `interface(…)` commit: the stamp `0.2.9 → 0.2.10` in every header
    with every hash re-derived once (#292), emitted from a worktree at
    the pin commit so the intermediate tree is self-consistent; then
    `serve` gaining `classify`/`Classified` and losing `is_file_warm`
    and the two kind lists.

- **Item 2 — the count, PREDICTED against trunk, then measured.**
  wolf-lang#306's own prediction (keepalive 7.41 → 6.41, close 13.36 → 10.34)
  was against lobo#9's PRE-kind-table table; this sprint's prediction
  (`docs/PROFILE.md`, lobo#12 addendum, committed before the pin was
  staged) was against trunk, and said the pin buys the keepalive
  table NOTHING at two decimals and the close table exactly the
  accept side: **6.26 → 6.26** and **12.27 → 10.27**. Measured, one
  instrument, one day, one runner class (CI runs 34553773533 before
  at wolf 0.2.9, 34554207566 after at fc07cc5):
  - **keepalive 6.29 → 6.25** against nginx 6.14 → 6.15 (gap +0.15 →
    **+0.10**) — right: `ioctl` leaves the table (raw 221 → 0),
    `setsockopt` stays 0.00 (raw 221 → 114 — paid at a stream's SECOND
    write, so the master's one-write probe connections never pay and
    only `ab`'s do; the prediction said ~231 and counted every accept),
    and every per-request row (`statx` 1.00, `openat`, `read`,
    `recvfrom`, `writev`, `close`) holds to a hundredth.
  - **close 12.27 → 10.16** against nginx 10.13 (gap +2.13 →
    **+0.03**; **1.21x → 1.003x in calls**) — right on the mechanism,
    0.11 better than the figure: `ioctl` 1.00 → gone, `setsockopt`
    1.00 → gone, the accept side per connection **3.08 → 1.08**
    (predicted 3.08 → 1.08), `accept4` 1.08 → 1.08 (the herd, lobo#5,
    untouched), `poll` 1.28 → 1.28 (per connection, and it holds).
    The 0.11 is three per-time rows reading lower on a faster box
    (`futex` 0.39 → 0.32, `read`, `close` a hundredth each).
  - **The per-time drift, named before and measured after.** nginx's
    traced rate went 8,672 → 13,740 req/s keepalive (+58%) and 5,210
    → 7,320 close (+40%) between the two boxes. Read raw: keepalive
    `futex` 6,846 → 6,976 a drive — FLAT under 46% more requests (a
    clock), `poll` +51% (the pass's wait, scales with requests); close
    `futex` +32% under +61% more requests (the clock plus the
    reactor's parks), `poll` +61% (per connection). lobo#11's amendment
    read exactly as written: the per-request rows hold, the per-time
    rows move with the box, and this sprint's change is in neither —
    it is two per-CONNECTION rows going to zero.
  - **Every row that moved**: `ioctl`, `setsockopt` (close). **Every
    row that did not**: the twelve others, both shapes.
  - **The timing, PREDICTED then measured** (the parity leg, run
    34554232695, `ref_tree` = the pin-only tree `08d9362`: the same
    fc07cc5 pin with the OLD router, so the set isolates the router
    half on one VM — the ref tree must pin the toolchain the job
    staged, and a one-VM before/after of a PIN is not something the
    workflow can take; named, not worked around). Predicted on PR #12
    before the set was read: lobo#12 ÷ pin-only ~1.00 both shapes,
    nginx ÷ lobo#12 keepalive ~1.29x, close ~1.08x. Measured, VALID, the
    fast class (nginx close 46.4k): **lobo#12 ÷ pin-only 1.005x close /
    1.004x keepalive** at N=4 — right, the router half is worth what
    the count said (nothing; a lookup, not a syscall); **nginx ÷ lobo#12
    keepalive 1.286x** — right; **close 1.161x — wrong**: lobo#10's ledger
    row was 1.161x on the slow class with the old accept posture,
    this is 1.161x on the fast class with the new one, and a
    cross-class comparison cannot separate them. Cores 1.81 / 1.81 /
    1.62 close, 2.67 / 2.68 / 2.45 keepalive.
  - **W8 restated for linux, the count beside the timing.** Count:
    keepalive **6.25 vs 6.15** (1.02x), close **10.16 vs 10.13**
    (1.003x). Timing: keepalive **1.286x**, close **1.161x** — **NOT
    MET on both shapes**. The count says the remaining gap is not
    syscalls on either shape — on close lobo makes nginx's calls to
    three hundredths and is 16% slower; the timing says the bar is
    not met; the count does not claim the bar. What is left has a
    name on each shape: the string runtime and the transmit path on
    keepalive, the herd's parks on close (`accept4` 1.08,
    `poll` 1.28, the reactor's `futex`/`epoll_wait` — a wait behind
    each fraction of a call; lobo#5, wolf-lang#267). N=1 close 1.065x
    is inside the bar on the non-gating cell. `docs/PARITY.md`'s
    lobo#12 entry carries the table.

- **Item 3 — the parked task's cost, measured on lobo.**
  `tools/lobo-syscalls` grows an **`idle` shape**: the same serving
  processes for the same window with no generator, calls ÷ SECONDS —
  the per-time rows read with the only divisor they have. CI's count
  leg runs it after both drives. Measured before and after the pin,
  same day: **`futex` 6,266 → 6,262 calls in 8 s over four hands, every
  one an error return — ~196/s per hand, and the pin did not move it**
  (wolf-lang#306 touched `fs.rs` and `net.rs`, nothing in `task/`). Predicted
  ~100–110/s: **wrong by half** — lobo#11's ~106 was a subtraction of two
  drives whose "before" carried the old self-raise probe's own
  handoffs. Under the keepalive drive the idle clock is ~90% of every
  `futex` the hands make. nginx's four workers make **zero** syscalls
  in the same window. Posted on wolf-lang#302 with both raw tables;
  the runtime lane reads it there. A row the prediction did not know:
  the master's 200 ms liveness probe costs each idle hand six syscalls
  a probe before this pin and **four after** (`ioctl` and
  `setsockopt` were the two) — 16 calls/s per hand for supervision
  without a channel, lobo's own design (`docs/WORKERS.md`), named
  because an idle count now exists to show it.

- **Gates.** Local gauntlet at the 0.2.9 pair before Phase A's
  commits (GREEN, exit 0; a first run was red at tls-interop only
  because the lane's shell had no `$OPENSSL_BIN` — LibreSSL refused by
  name, as designed — and was re-run whole); local gauntlet at the
  fc07cc5 pair before Phase B's (GREEN, exit 0, 272/272); the three
  witnesses 6/6 lane-runs; `tools/lobo-interface --check` on the final
  tree; CI gauntlet, the count leg twice and the parity leg on the
  runner (run ids in the PR).

## 2026-09-10 — the probe and the parity lane (the signal poll retired for a parked forwarder; the rig's filesystem half; two stale pages re-read)

Three items, and one of them stops before it starts.

- **Item 1 — lobo#8, the signal self-raise probe: FLIPPED, not
  retired.** A serving hand raised a signal to ITSELF every 25 ms and
  waited once, to learn whether an operator had sent one — `kill` +
  `getpid` + `rt_sigreturn` + the runtime's self-pipe `write`, four
  syscalls a probe, MEASURED at lobo#9 as ~0.12 per request at N=4 and
  re-measured on trunk `9a4a905` at this sprint's open (0.04 keepalive
  / 0.12 close, CI run 34539376264: the figure moves with the rate
  because the cost is per unit TIME divided by requests). **Retiring it
  outright was refused**: the probe is how the loop hears `kill -HUP`
  at all, and a server that does not answer an operator's signal is
  not nginx-compatible — the compat contract is sacred. So it flips to
  the shape `src/main.lu`'s header has promised since `cbf52e7`.
  `sig_forwarder` parks ONE proc in `os_signal_wait` for the process's
  life and writes each meaning down a loopback self-pipe whose READ END
  joins the loop's ordinary wait set: a signal becomes READINESS, like
  every other event, and the loop asks nothing and pays nothing per
  pass. The blocker was wolf-lang#136 (the whole-program cluster partition follows
  CALL edges only, so a task-entry shim could land outside its
  spawner's object and the LLVM tier refused the address); #136 is
  closed and the pin is v0.2.9, and the flip was PROBED on the release
  tier before a line of lobo moved — a spawned proc parks with nothing
  pending, forwards a real meaning, and the process still exits.
  - **The only self-raise left in lobo is the ONE that retires the
    forwarder at shutdown.** ([conc.proc.root] kills a parked proc at
    process exit anyway — measured — but the explicit raise makes the
    teardown ordered, so the forwarder is gone before the log closes
    under it.)
  - **`wait_budget`'s 25 ms signal floor is gone.** That floor was the
    honest limit on how much of wolf-lang#127's win a server that must
    notice a SIGHUP could take, and the function's own doc-comment said
    so. An armed loop now waits the same 250 ms an unarmed one does.
  - **Signal latency IMPROVES**, from within `sig_poll_ms` plus a pass
    to the wait's own return.
  - **D7 moves, and is still one sentence**: the serving LOOP is
    spawn-free, and `sig_forwarder` is the one proc beside it — two
    ints and a socket, touching no server state. The header, `docs/
    ARCHITECTURE.md` and `docs/DRAIN.md` say it that way now.
  - **The witness.** `tools/lobo-signal` goes 20 → 21 checks. The new
    one is the forwarder's own: every other check signals a server the
    harness is also talking to (`poll` opens a control connection every
    100 ms), so the loop's wait keeps returning for reasons that are
    not the signal. This one signals a server with nothing held,
    nothing in flight and nobody polling it — a loop sitting in its
    longest wait — and asks ONCE, after a fixed interval. Drop the
    forwarder's pipe from the wait set and it is the check that hangs;
    that negative control was run, and it does.
  - **The count, PREDICTED then MEASURED** (`docs/PROFILE.md`'s lobo#11
    addendum carries both tables; CI runs 34539376264 on trunk
    `9a4a905` and 34540847393 on `lobo#11@ece69e7`). The acceptance
    criterion is MET: `kill`, `getpid` and `rt_sigreturn` are gone
    from both shapes' tables — not 0.01, not 0.03, absent, because
    the calls are — and `write` falls with them. **The per-request
    totals barely move** (keepalive 6.28 → 6.26 against nginx's 6.15,
    the gap +0.13 → +0.11; close 12.27 → 12.27), and the prediction
    of 6.22–6.24 / 12.15–12.20 was WRONG. Reading the raw column over
    the same 8-second drive says why, and says two things the
    prediction got wrong in opposite directions:
    - the probe is gone — 4,113 and 4,053 calls a drive to zero;
    - **`poll` fell too, and by more than the probe did** (15,241 →
      10,727 keepalive, 60,975 → 45,768 close), which is
      `wait_budget`'s floor lifting 25 ms → 250 ms. Predicted
      unchanged; wrong, and in lobo's favour;
    - **`futex` ROSE** (3,205 → 6,608 and 11,770 → 13,861, with the
      error count going 539 → 6,593), which is the named risk landing
      on a row the prediction did not put it on. A task parked in
      `os_signal_wait` for the process's life costs the runtime's
      blocking compensation ~106 futex/s per process while doing
      nothing at all. **Filed as wolf-lang#302** — lobo has no cheaper
      spelling; the alternatives are the poll this replaced or no
      signal reception.
    - Net: **−5,224 and −17,169 calls a drive**. A win, and a smaller
      one than "the probe is gone" suggests.
  - **An earlier rule wants an amendment, and this entry is where it is
    written.** An earlier entry established the COUNT as the one linux number a
    shared VM holds still (identical across runs whose req/s spread
    13%). That held here for every per-REQUEST row — `read`, `statx`,
    `openat`, `writev`, `close`, `recvfrom` all read 1.00–1.01 in both
    runs, unmoved — and it does NOT hold for the per-TIME rows
    (`poll`, `futex`, `epoll_wait`, and the probe while it existed).
    The after-drive was slower for BOTH servers (nginx itself traced
    23% lower), so per-TIME work divided by fewer requests read higher
    per request and hid a real win. A per-request count is stable for
    work the REQUEST does and is a rate in disguise for work the CLOCK
    does; this is the first sprint to change one of the latter.

- **Item 2 — wolf-lang#306's two syscalls: NOT RUN, and why.** The contract
  makes it conditional on wolf-lang#306's dev sha existing. wolf-lang#296 merged into
  wolf-lang trunk at 23:02 on the day of this sprint and **wolf-lang#306 has no
  branch, no PR and no commit**; there is no sha to take. The item
  stops here, unstarted rather than half-done. `fs_open` with
  `O_NONBLOCK` in the router (`statx` 2 → 1 per request) and the accept
  posture (`ioctl` + `setsockopt` per connection) are still the two
  biggest named rows in the count table, and the next lane with a dev
  sha takes them the way bd7caff was taken.

- **Item 3a — lobo#2, the rig's filesystem half.** `tests/serve/
  budget_cap.lu` wrote its document root as the bare relative path
  `ws13_cap`, so 128 KiB of it landed in whatever the runner's cwd was
  — the REPO ROOT — and survived every corpus run as untracked debris
  one `git add -A` from being committed. It DID call
  `fs_remove_dir_all` at the end; that was never enough, because the
  remove is the last statement and every `?` above it leaves early
  (reproduced: `tools/lobo-corpus tests/serve/budget_cap.lu` left the
  directory on a fully green run). The scratch moves under `target/`,
  the one directory this repo already treats as disposable, in both
  that file and `budget_cap_e2e.lu`.
  - **And the gate, so the next one is caught rather than filed.** The
    gauntlet's census step — the process assertion of lobo#1 — grows
    its filesystem half: `rig_census_fs` fails RED, by name, on a run
    that left a file in the tree. It is a DIFFERENCE, not an absolute:
    an author's new, not-yet-added test file is untracked too, and
    redding on that would make a new file impossible to commit under
    the gauntlet's own before-any-commit rule. So `rig_arm` records the
    untracked set as a run BEGINS and the census names only what
    appeared while it ran. Self-tested both ways.
  - `.gitignore` loses two trailing slashes. `.wolf-bin/` and
    `tests/differential/bin/` matched a directory only, and a lane
    stages both by SYMLINK from the main checkout — so every lane's
    worktree showed them as untracked, and they would have tripped the
    new gate on the first run.

- **Item 3b — lobo#4, the two stale pages: RE-READ, and mostly already
  fixed.** The re-read found the issue's own two items closed on trunk:
  `docs/ARCHITECTURE.md` was rewritten against the tree at `c1dad8c`
  (no `[stub; wsNN]`, no "intended call direction once real", no
  "honest edition: mostly stubs" survive anywhere), and `docs/
  DRAIN.md`'s transport paragraph already says "TWO transports since
  `c893226`" and carries its own note about superseding the `e1c9d31` text. What
  the re-read DID find is that the stale sentences moved into code
  headers nobody re-read with the pages:
  - `src/shell/shell.lu`'s header still said "wolf has no unix-domain
    socket at this pin (measured; wolf-lang#227), which is why the
    listener is loopback TCP on every host" — contradicted six hundred
    lines below by the module's own `is_unix_addr`/`unix_path_of` and
    by `net_listen_unix` in `main.lu`. `[os.net.unix]` landed at the
    `c893226` pin and `unix:<path>` is the recommended default.
  - `src/proxy/proxy.lu`'s header claimed the locked direction
    `serve → proxy → {http, obs}`. lobo has never had the `obs` arrow
    — proxy raises no log line of its own; it answers and its caller
    logs. ARCHITECTURE.md's re-read says so and this header had not
    been re-read with it. It now names the arrows the `use` lines have:
    `{main, serve} → proxy → {config, http, resolver}`.
  - ARCHITECTURE.md's own residue, found by re-reading it rather than
    trusting the last re-read: it was pinned "at v0.1.0 / `94af3b4`" six
    sprints back; `src/main.lu` is ~3,700 lines, not ~3,500; the test
    section linked a `.docs/STYLE.md` that does not exist in the tree
    and listed two rig sub-harnesses where there are five, omitting
    `acmeca/`, `dnssrv/`, `rigback/`, `tests/config-corpus/` and
    `tests/cve-corpus/`; and `PROFILE.md`, `REPLAY.md` and
    `GETTING-STARTED.md` were in `docs/` but in no link table. All
    fixed, and the three GENERATED pages are now labelled with their
    generators so a reader knows not to hand-edit them.

- **The toolchain, again, and it is a standing hazard.** The main
  checkout's `.wolf-bin` held lupin **0.1.27** where `wolf-toolchain.
  toml` pins **0.1.29**, so `lib-toolchain.sh` refused every tool in
  this lane on identity drift — the same shape lobo#10 hit with the wolf
  half. The pair was built as the pin's own notes say (a scratch
  worktree of wolf-interp at the v0.1.29 tag, `cargo build --release
  --bin lupin`, giving `lupin 0.1.29 (wolf-interp, reference
  interpreter at pin e9a17cb)`) and staged into THIS worktree's own
  `.wolf-bin` beside the 0.2.9 wolf pair, the std tree symlinked from
  the main checkout (STD-REV `bd12ef5`, the pin's). `tools/lobo-stamp
  --check` reads `+dev` on the channel, as a lane's build must. A lane
  that takes the main checkout's staging on trust starts red.

## 2026-09-10 — the string runtime (the strings on the serving path, counted; the ones lobo stops paying)

The bar is `docs/PARITY.md` (`94af3b4`, unchanged; its refusal scope
applies). lobo#9 left the linux keepalive cell at 1.72x–1.82x with the
count settled (6.31 calls against nginx's 6.13) and the profile
reading kernel 64 / lobo 22 / libc 13.5, a third of the request user
space and most of that the runtime materializing strings
(wolf-lang#191's seam). This entry counts those strings by source
line, PREDICTED before any run, then says which rows lobo can stop
paying with no new wolf surface, predicts the delta per row, and
measures. Every number below was written before it was measured, and
the entry says which. The macOS box was not confirmed quiet (load
2.2–2.4 at the open with the user's daemons on it), so every macOS
set and profile is INDICATIVE and named so; the linux numbers are
the CI runner's.

- **The toolchain, first.** The main checkout's `.wolf-bin` held the
  0.2.8 pair (wolf 5c729e8, lupin 0.1.27), not the 0.2.9 pair the pin
  names, so `lib-toolchain.sh` refused every tool. The pair was built
  as `wolf-toolchain.toml` says — `cargo xtask dist` in a scratch
  worktree of wolf-lang at the v0.2.9 tag (the release stamp: `wolf 0.2.9
  (wolfgang, pin 4c60946)`, paired with lupin 0.1.29 pin e9a17cb) and
  `cargo build --release --bin lupin` at wolf-interp's v0.1.29 tag —
  and staged into THIS worktree's own `.wolf-bin` (the std tree
  symlinked from the main checkout: STD-REV bd12ef5, the pin's), the
  main checkout's staging left as it was found. Both scratch
  worktrees removed once the pair was staged.

- **Item 1 — the strings on the serving path, counted.** The unit of
  the count is the runtime's, read from `wolf_rt` at 4c60946: a
  materialized `str` is an `ambient_alloc` — a bump in the
  process-lifetime arena behind a mutex, never freed (#191) — and an
  interpolation is `strbuf_new` (a boxed Rust `String`), one
  `push_str` per segment (the `String` growing through `malloc`/
  `realloc`), then `strbuf_finish` (a second copy of the whole result
  into the arena, then the `String` and its box freed). So one
  interpolation of n bytes is **1 arena alloc, ~5 libc calls, 2n bytes
  copied**; `lower()` is a `String` + an arena copy; a slice, `find`,
  `starts_with`, `trim` and `bytes()` in a consuming position are
  views and cost nothing; a `List[byte]` built from `bytes()` in a
  `let` is a copy (`[mem.str.view.lend]`); every list header and
  every list growth outside a `region` is an arena alloc too. The
  request is the parity file's: `ab -k`'s 117-byte head (`GET
  /index.html HTTP/1.0`, Host, User-Agent, Accept, `Connection:
  Keep-Alive`), a 1 KiB `text/html` file, a 241-byte response head
  (nine lines, `lobo/0.1.0` as the token). PREDICTED per keepalive
  request, one row per operation, read from `serve.lu`, `http.lu`,
  `proxy.lu`, `obs.lu` and `main.lu` at c58b4f1 — A = arena allocs,
  M = libc malloc/realloc/free calls, B = bytes copied:

  | # | where | what materializes | A | M | B | what removes it |
  |---|---|---|---|---|---|---|
  | 1 | `net_read(fd, 4096)` | the runtime's zeroed 4 KiB `Vec`, then the 117-byte head copied into the arena | 1 | 2 | 117 (+4,096 zeroed) | a read into the arena or a caller buffer — RUNTIME |
  | 2 | `conn_step`: `buf = "{buf}{piece}"` | the head again, through a strbuf, with an EMPTY carry | 1 | 5 | 234 | `buf = piece` when the carry is empty — lobo |
  | 3 | `conn_step`: `conn_mod_plain` | `tls.no_sess()`'s six empty `List[byte]` headers, built for the error arms only | 6 | 0 | 0 | build the seam in the arms that write — lobo |
  | 4 | `head_cut` ×2 + `carry_has_head` per pass | 4–6 `find`s (a `StrSearcher` each), the bare-LF search over the whole buffer even after CRLFCRLF hit | 0 | 0 | 0 | an emptiness guard; the LF search bounded to `[0..m1]` — lobo |
  | 5 | `serve_request`: `conn_mod_plain`, `access_new` | six + two empty lists | 8 | 0 | 0 | the seam's is needed (the write); stays |
  | 6 | `parse_request` | `split_lines_strict`'s list (2), `empty_request`'s two lists (2), `target.lower()` ×2 for the absolute-form probe (2 A, 22 B), `name.lower()` ×4 (4 A, 30 B), hnames/hvals growth (2), `ci_contains` ×2 lowering `Keep-Alive` (2 A, 20 B) | 14 | 8 | 72 | interned lowercase names for the common set (views into rodata), an ASCII case-insensitive prefix test, an ASCII fold when the value is ASCII — lobo; the four lists stay |
  | 7 | `fill_req_acc` | `"{method} {target} {version}"` — a copy of the raw line the record ALREADY holds (48 B); `access_header` ×4 re-lowering names the parser lowered (4 A, 30 B); two list growths | 7 | 9 | 78 | keep the raw line; push the parser's names — lobo |
  | 8 | `proxy.resolve_need` (the wait check, every request) | `percent_decode`: a `List[byte]` (2) + 11 byte pushes + `str_from_utf8`'s arena copy (11 B); `normalize_path`: the segment list (2) + `"{out}/{s}"` (22 B); `plan`: none | 6 | 5 | 33 | a fast path returning the INPUT as a view when it holds no `%` / is already canonical — the bytes are identical, so exact — lobo |
  | 9 | `serve_request`: `percent_decode` + `normalize_path` again, `proxy.plan` again | the same pair a second time | 6 | 5 | 33 | the same fast path (both callers) — lobo |
  | 10 | `http.route` | `trace_new()`: SEVEN empty lists for a trace `route` never fills; the Decision's index list (1); `index_list` ×2 (2); `join_path(root, path)` — the fs path, ~96 B through a strbuf | 11 | 5 | 192 | the matcher split from the tracer so `route` builds no trace — lobo; the join stays (a new byte sequence; a norm→fs table is config-generation-bound, not this sprint) |
  | 11 | `is_file_warm` (warm) | a byte fold and one compare | 0 | 0 | 0 | — |
  | 12 | `serve_file`, before the head | `fs_open`'s CString (1 M); `fs_fstat`'s `List[int]` (2 A); `http_date(mtime)`: four `pad2` + the date (5 A, 90 B); the ETag: `to_hex` ×2 = 8 + 3 one-digit interpolations, then the tag (12 A, 120 B); `mime_for`: `extension().lower()` (1 A, 4 B); `now_date()` (5 A, 90 B); `"{size}"` (1 A, 8 B) | 26 | ~117 | 312 | a head cached beside the kind table (below); `pad2` as a view into a digit table; `lower()` skipped when the extension has no uppercase — lobo |
  | 13 | `serve_file`, the head | `hline` ×8 (8 A, 440 B); `head = "{head}{…}"` ×9, each copying the WHOLE head so far (9 A; 17+41+78+103+125+171+195+217+239 = 1,186 B into the `String` and again into the arena) | 17 | ~85 | 2,812 | the same cache: a warm file's head is one `str` for the second it is valid in — lobo |
  | 14 | the region block | `read_exact` (the body: a region list + 1,024 B — the file read itself); `head.bytes()` in a `let`: a 241-byte `List[byte]` copy (F-0072); `parts`; `net_writev`'s `Vec` | 0 (region) | ~3 | 1,265 | a `net_writev` that takes a `str` part / a formatted write straight to the socket — RUNTIME |
  | 15 | `main.lu` after the step | `AccRow { a: copy a2 }` — a deep copy of the record's two lists, with NO access output configured; `pass_accs` growth | 3 | 0 | 128 | push only when a sink exists — lobo |
  | 16 | the pass's own lists (`nfds` … `nwait`, `wfds`, `ready`, `pass_accs`) | ~18 arena allocs per pass ÷ ~7 requests per pass | ~2.6 | 0 | 0 | not this sprint |
  | | **per request** | | **~108** | **~245** | **~5.3 KB** (+4 KiB zeroed) | |

  Of the ~108 arena allocs, ~43 are the response head (rows 12–13)
  and ~200 of the ~245 libc calls are its interpolations; of the
  5.3 KB copied, 3.1 KB are the head, 1.3 KB the region block's
  (the body read, which is the file, and the head's byte copy), the
  rest the parse, the record and the two decode/normalize passes.
  The arena's 5.3 KB per request are RETAINED (#191): at 18k req/s
  that is ~95 MB/s of arena, a fresh 64 KiB chunk every ~12
  requests, which is the `brk` in lobo#9's count and the ~3% of page
  faults in its profile. PREDICTED after the no-surface changes
  (rows 2, 3, 4, 6, 7, 8, 9, 10, 12, 13, 15 built): **~30 A, ~10 M,
  ~0.4 KB** per request (the read's 117 B, the region copies, the
  route's join), the arena growing ~0.4 KB per request instead of
  5.3. PREDICTED delta in req/s, two trees on one VM (`LOBO_REF`): the
  string share lobo#9's profile read on this cell (`malloc`/`cfree`/
  `realloc`/`finish_grow`/`reserve` ~4.7%, `ambient_alloc` +
  `strbuf_str` 3.2%, `StrSearcher`/`to_lowercase` 2.2%, the page
  faults ~3.1%: ~13% of a keepalive request at N=1) less what stays
  (~20% of the allocs, ~10% of the bytes, the lists): **N=1
  keepalive +8% [+4, +14]**, **N=4 keepalive +7% [+3, +12]** (the
  per-hand saving, four hands on four vcpus with the generators),
  **N=4 close +3% [0, +6]** and N=1 close +3% [0, +6] (the same
  absolute saving on a request twice as long: accept and teardown).
  The ratio on the fast VM class: keepalive 1.82x → ~1.70x, close
  1.365x → ~1.33x, NOT MET on both shapes still. The syscall count:
  unchanged on every row (nothing here touches a syscall; `brk`
  0.04 → ~0). The head bytes on the wire: identical, byte for byte —
  the differential harness is the guard. RSS growth over a 20k-request
  drive at N=1: ~106 MB → ~8 MB. MEASURED, the count first (host-
  independent; `tools/lobo-strings`, one process, 20,000 keepalive
  requests after a 2,000-request warm-up, RSS off `ps`): the pin
  retains **6,373 bytes per request** on the keepalive shape and
  12,934 on the close shape (the accept path's per-connection lists
  on top); lobo#10 retains **2,315** and **8,779**; nginx 0 on both.
  Before, the prediction (5.3 KB) under-read the list rows — a
  `List[str]` header is 48 bytes rounded and its first buffer 128,
  not the 40 and 0 the table carried — and the arena's 16-byte
  rounding; after, it missed by 1.9 KB and the miss is LISTS, not
  strings: every string row named above is gone (the profile says
  so, below), and the remainder is the runtime's own per-call list
  headers and eight-slot buffers — `tls.no_sess()`'s six (the seam
  the response writes through), the parser's four, the record's two,
  `fs_fstat`'s `List[int]`, the route's three, the loop's per-pass
  lists (~150 B per request amortized), the read's 117-byte arena
  copy — plus one the count FOUND: `metrics.hist_observe` built an
  eleven-element bucket list per observation (2,510 → 2,315 once it
  read its bounds by index; `tests/metrics/registry_shapes.lu` pins
  the two ladders equal). The rows that remain are all the runtime's
  (a wolf program cannot write a list without its header) and #191's
  (retained for the process's life). MEASURED, the macOS profile
  (INDICATIVE — load 3.3 before, 5.4 after; `sample`, one hand under
  `ab -k`, the main thread's INCLUSIVE counts per function): the
  string runtime — `strbuf_*` + `str_case` + `str_find` + `list_*` —
  **26.4% → 3.7%** of the thread (1,795 → 251 of ~6,800 samples), user
  space **36% → 12%**, `strbuf_str` 669 → 45, `strbuf_finish` 413 → 0,
  `str_case` 116 → 0, `ambient_alloc` 252 → 79, `memmove` 336 → 68,
  the `String` frees 425 → 55, `hline`/`http_date`/`to_hex` 375/355/
  248 → 0, `parse_request` 163 → 92, `normalize_path` + `percent_decode`
  120 → ~15; what the memo costs is `head_warm` 32 + `is_file_warm`
  52 + `head_cut` 25; the drive under the profile 58,771 → 71,908
  req/s (a heavier load on the second — the shares are the number,
  not the rate; `docs/PROFILE.md`, lobo#10's addendum, has the table).
  MEASURED, macOS two trees (INDICATIVE — refused on load 5.26 and on
  the oracle's N=18 keepalive spread; the ledger carries it named
  so): lobo#10 ÷ pin **N=1 keepalive 1.280x** [0.918, 1.300] (68,499 vs
  53,528 — past the top of the +8% [4, 14] band, on the one cell the
  profile was taken on; the band is this box's P/E-core swing on
  every N=1 row), N=18 keepalive 1.038x [0.909, 1.054] and N=18 close
  1.017x [0.973, 1.058] (the predicted shape: the hands are not
  cpu-bound here, 8.5 cores for 100k req/s), N=1 close 0.956x [0.868,
  1.096] (noise); fewer cores for the same req/s on every cell (4.54
  vs 4.69, 8.46 vs 8.56, 0.70 vs 0.78). MEASURED, linux (the
  result): run 34536710553 (`parity=true ref_tree=c58b4f1`, the
  profile leg on the keepalive shape and the count leg in the same
  job), a VALID set, load 1.72, on the runner's SLOWEST class (nginx
  close 25.2k — the lobo#9 pin set's class): lobo#10 ÷ pin **N=4 keepalive
  1.306x** [1.288, 1.322] (66,790 vs 51,044), **N=4 close 1.081x**
  [1.074, 1.089] (21,920 vs 20,273), N=1 keepalive **1.551x** [1.534,
  1.624] (29,307 vs 18,394), N=1 close 1.218x [1.190, 1.256]; the
  count leg in the same job: keepalive **6.37** against nginx's 6.14
  and close **12.38** against 10.13 — UNCHANGED (lobo#9 read 6.31 and
  12.41; the difference is `poll` 0.17 vs 0.15), `brk` 0.04 → 0.01
  as predicted (the arena growing at 2.3 KB per request instead of
  6.4); the profile leg: one hand under `ab -k` at **31,047 req/s
  against the pin's 18,625** in the perf window, the dso split
  **kernel 74.4 / lobo 18.2 / libc 6.9** against 64.1 / 22.6 / 13.1,
  `do_syscall_64` inclusive 68.9% against 55.2%, and the leaves that
  named the string runtime gone from the top of the table (`malloc`
  1.87 → under 0.4, `strbuf_str` 1.53 → 0, `to_lowercase` 0.40 → 0,
  `ambient_alloc` 1.71 → 0.85, `TwoWaySearcher` 1.10 → 0.67, `cfree`/
  `realloc`/`reserve`/`finish_grow` ~2.7 → under 0.4 together), the
  memo's own cost in their place (`head_warm` 0.70, `is_file_warm`
  0.67, `lower_token` 0.40). THE PREDICTION WAS WRONG BY A FACTOR OF
  TWO TO FOUR ON EVERY CELL, in the direction of the change: +30.6%
  against +7% [3, 12] on the gating keepalive cell, +55.1% against
  +8% [4, 14] at N=1, +8.1% and +21.8% against +3% [0, 6] on close.
  What it priced was the ~13% of a request that lobo#9's `perf` LEAVES
  summed under the string runtime's names; what it did not price is
  what a leaf table cannot show — ~110 arena bumps behind a mutex,
  ~245 libc calls and 6.4 KB of copies per request, retained forever,
  paid in cache lines and in the kernel's own fault path (`clear_page_
  erms`, `do_anonymous_page`, the `brk`) under kernel symbols the
  leaf count filed as the kernel's. The count that would have priced
  it right was the BYTES count, which this sprint built after the
  prediction was written; the next lane starts from it. The bar on
  this class: nginx ÷ lobo#10 **close 1.161x** [1.134, 1.168], **keepalive
  1.286x** [1.281, 1.298] — NOT MET on both shapes, the keepalive cell
  moved **1.687x → 1.286x** on one VM (the largest single move this
  ledger has recorded since the gathered write) and the close cell
  1.247x → 1.161x. W8's linux standing after lobo#10: NOT MET, close
  ~1.16x and keepalive ~1.29x on the slow class; macOS: lobo#7's MET,
  indicative at lobo#10. What is left on the keepalive cell, read from
  the lobo#10 profile: the kernel's transmit path (`writev` 39.5%
  inclusive, which nginx pays too), the file's open/stat/read/close,
  and ~18% lobo-release of which the runtime's remaining lists and
  `ambient_alloc` are ~2%, the searchers ~1.5%, and lobo's own frames
  (`serve_main`, `serve_request`, `parse_request`, the two tables)
  ~5%.

- **Item 2 — the ones lobo can stop paying without a new surface,
  built.** For each row above, does `std.strbuf`, a byte view or a
  pre-formatted head remove the copy? `std.strbuf` removes NOTHING:
  at this pin its `push_str` is `b.s += s` — the same interpolation
  seam, a full copy per append (its own header says so: "O(n·m) where
  the SSO builder is amortized O(n+m)"), so a head built through it
  costs exactly rows 12–13. A byte view removes rows 8, 9, parts of
  6, 7 and 12 (the answers that are the input's own bytes, or a
  literal's). A pre-formatted head removes rows 12–13. Built, in
  order, each its own commit:
  1. **The head cache, beside the kind table.** `serve.FileKinds`
     grows per slot the last head served for that path and what it
     was built from — the file's size and mtime (the fstat's answer),
     the second (the Date's), the keep token — and `serve_file`
     answers a warm request's head from the slot when THIS request's
     `fs_fstat` says the same size and mtime, the clock says the same
     second and the connection wants the same token; a miss builds
     the head as before and remembers it. Nothing a client sees is
     ever stale: Content-Length, Last-Modified and the ETag are
     validated against this request's own stat, and the Date against
     this request's own clock — the cache is a memo of a pure
     function of (path, size, mtime, second, keep), never a window.
     The Date string itself is cached per second beside the table
     (`http_date` is five interpolations), and `pad2` reads a view of
     a 200-byte digit table instead of interpolating. The wire is
     byte-identical (the differential and `tests/serve/static_get.lu`
     hold it); `tests/serve/head_cache_e2e.lu` is the contract: two
     requests in a second answer one head; a file rewritten to a
     different size answers the new Content-Length/ETag at once; a
     second later the Date moves.
  2. **The reader** (rows 2, 3, 4): `conn_step` adopts the read as
     the buffer when the carry is empty, builds the conn seam only in
     the arms that write, and `head_cut` answers an empty buffer
     without searching and bounds the bare-LF search to the bytes
     before the CRLFCRLF it found (a hit past it is never the marker;
     a hit before it lies wholly before it — exact).
  3. **The parser and the record** (rows 6, 7): header names are
     lowercased by an ASCII fold that answers a LITERAL for the
     twelve names a static request carries (`host`, `user-agent`,
     `accept`, `connection`, `content-length`, `transfer-encoding`,
     `if-modified-since`, `accept-encoding`, `cache-control`,
     `pragma`, `range`, `if-none-match`) and the receiver itself when
     it is already lowercase — a token is ASCII by `is_token`, so the
     fold IS `lower()` there; the absolute-form probe is an ASCII
     case-insensitive prefix test; the `Connection` token tests fold
     ASCII values and fall back to `lower()` for a non-ASCII one (the
     Kelvin sign lowercases to `k`; the fallback keeps that path
     exact). The access record keeps the raw line it already holds
     (identical to the interpolation for every request that parsed:
     the line is method SP target SP version by construction) and
     takes the parser's names without lowering them again.
  4. **The path** (rows 8, 9): `percent_decode` returns its input
     when no byte is `%`; `normalize_path` returns its input when
     every segment is non-empty and neither `.` nor `..` (a trailing
     empty segment is the preserved slash). Both are the identity on
     those inputs by the functions' own definitions —
     `tests/http/path_fast.lu` pins the fast path equal to the slow
     one on both sides of each rule, every lane.
  5. **The route** (row 10): the location matcher is one function
     returning what it matched; `route` builds a Decision from it and
     no trace; `route_traced` builds the trace after it, from the
     same match. The dry-run's trace is unchanged
     (`tests/http/route_trace.lu`).
  6. **The record's copy** (row 15): the entry pushes a pass record
     only when an access output exists to render it.
  PREDICTED per row (A / M / B removed per request): 1 → 43 / ~200 /
  3,124; 2 → 7 / 5 / 234; 3 → 11 / 17 / 150; 4 → 12 / 10 / 66; 5 →
  7 / 0 / 0; 6 → 3 / 0 / 128. Measured as one tree against the pin
  tree (`LOBO_REF`): the deltas above are the sum; the per-row split
  is by the count — `tools/lobo-strings` (new): the arena never
  frees, so a serving hand's RSS growth over a drive at N=1, divided
  by the requests the drive counted, IS the bytes materialized per
  request, on either host, and it is read per tree — not by req/s,
  which a VM cannot hold still row by row.

- **The rows that need a runtime surface, filed with the bytes
  beside them.** Row 14 (the head's 241-byte copy into a
  `List[byte]` so `net_writev` can carry it — 1 list and 241 B per
  request, and the only copy of the response left on the plaintext
  path), rows 1 (the read's 4 KiB zeroed `Vec` and its second copy)
  and the shape under rows 12–13 (an interpolation copies its result
  twice and a chained append copies the whole accumulator every time:
  9 appends of a 241-byte head are 2,372 B and ~45 libc calls; a
  builder whose `+=` appends in place — the planned SSO strbuf — is the
  surface `std.strbuf` is written to sit on) and `lower()` (eight
  calls a request materialize 82 B that are the receiver's own bytes
  seven times in eight; a `lower()` that answers the receiver as a
  view when nothing changes, or an ASCII `eq_ci`) — filed on
  wolf-lang, and the retained bytes per request posted on #191.

- **Item 3 — wolf-lang#289/#290: not landed this wave.** No dev sha
  was messaged; nothing adopted, nothing predicted.

## 2026-09-10 — the linux half (the pin at 0.2.9, the count leg, what one syscall is worth)

The bar is `docs/PARITY.md` (`94af3b4`, unchanged; its refusal scope
applies). Every number below was PREDICTED in this entry before it
was measured, and the entry says which. The macOS box carried the
user's own daemons all day (the Photos indexer again; load 4–6 at
the open, per the orchestrator), no window was confirmed, so every
macOS set is INDICATIVE and named so; the linux numbers are VALID
sets and counts on the CI runner.

- **The pin moves to wolf v0.2.9 (4c60946, the release tag) and lupin
  0.1.29 (99feca3, the pairing wolf declares — the pairing gap is
  zero).** Fifty-one commits over one train (r12: wolf-lang#272, wolf-lang#277, wolf-lang#279),
  classed in `wolf-toolchain.toml` at the bump: wolf-lang#272's `parse` row
  for `str.to_int` — the one source-breaking change in 0.2.9,
  refused by name — is ZERO here (lobo never calls `to_int`; no
  `NotAnInt` in src/, tests/ or the pinned std tree, grepped); wolf-lang#272's
  `{x}` rendering every value and `channel[T]` in a signature are
  ADDITIVE (every hole lobo writes is a primitive or a str); wolf-lang#277's
  leading `else` is GRAMMAR-WIDENING with the formatter unchanged
  (lobo has no leading `else`), its `closed`/`cancelled` and `pop`
  → `none` rulings SPEC-SAYS-WHAT-THE-COMPILER-DID (lobo's `closed`
  rows are the net tier's, its one `pop` takes the row with an
  `else`); wolf-lang#279's `str + char` and closure `return` are ZERO here
  (lobo is spawn-free, D7, has no closure body, and its `else |e| {
  return … }` blocks are the defaulting operator, whose `return` was
  and is the enclosing function's). Runtime motion in the whole
  train: `str.rs` (the char-append path holes already had) and
  `task/conc_abi.rs` (a proc's int result rides its exit reason) —
  neither on the serving path; BEHAVIORAL-COST predicted none. The
  pair was built as the contract says: `cargo xtask dist` in a clean
  wolf-lang worktree at the tag (the release stamp: `wolf 0.2.9
  (wolfgang, pin 4c60946)`, paired with lupin 0.1.29 pin e9a17cb),
  lupin at its tag, both worktrees removed once the pair was staged.
  PREDICTED source motion for the pin's own sake: the `.wolfi`
  toolchain stamp (0.2.8 → 0.2.9 in every header, hashes re-derived)
  and the two `shell.lu` constants, ZERO item lines; `tcp_nodelay`'s
  row text unchanged (it cites #254 and `[os.net.nodelay]`, neither
  respelled). MEASURED: exactly that — fourteen `.wolfi` files, 88
  lines each way, every one a header stamp or a hash (the export,
  pkg and the six std dep-hashes, re-derived under the new driver),
  not one item line; `shell.lu` two lines; `tcp_nodelay`'s row byte
  for byte. wolf-lang#146 re-probed at this pin (the SIXTEENTH
  measurement): still the `sc_muladd` dominance ICE (`%19 is not
  dominated by its definition`, `wir verify error [dominance]`), so
  `WOLF_MIDEND=0` stays on the release step and the archive. THE LANE
  GAP, named: lupin 0.1.29's conformance pin is e9a17cb (past
  v0.2.8; wolf-lang#262's `net_writev`/`net_nodelay` are in its builtin table)
  but it does not name `fs_fstat`, so the static small-file arm stays
  native-only — lupin resolves a builtin at the call (probed
  earlier), no lupin-lane test drives that arm, and the corpus at the
  bump is the measurement.

- **Both hosts re-measured at the pin.** PREDICTED before the
  dispatch: the pin carries nothing on the request path, so the linux
  ratio is the earlier fstat row inside the VM lottery, named by the VM
  class nginx's own close rate reports (28–29k: the slow class; 45k,
  56k, 75k: the faster ones met before). On the 28–29k class, a single
  VALID set at N=4 c=32: close **1.26x** [1.22, 1.32], keepalive
  **1.65x** [1.58, 1.75]; N=1 close 1.35x [1.28, 1.45], N=1 keepalive
  1.60x [1.52, 1.70]; NOT MET on both shapes. macOS indicative (the
  box at load 4–6): close ~1.03x [0.98, 1.10] and keepalive ~1.10x
  [1.05, 1.40] at N=18, the keepalive cell the one the load moves
  (lobo#7: 1.36–1.62x loaded, 1.07x quiet), refused by the tool on
  load. MEASURED: (below, per host, when the sets return).

- **The count leg (`tools/lobo-syscalls`, new): what one request costs
  the kernel on BOTH servers, at the bar's own cell.** An earlier leg counted
  lobo's syscalls on the close shape at N=1 and never nginx's, and
  the profile leg (`tools/lobo-profile`) samples one hand under the
  close shape only; the linux keepalive cell is the larger half of
  the gap and nobody had counted it. The new tool attaches `strace -c
  -f` to every serving process of one server BEFORE the drive and
  detaches AFTER it (so the division calls ÷ completed requests is
  exact; req/s under ptrace is printed and is not a rate), lobo then
  nginx, `worker_processes N` both, and prints the union of syscalls
  per request side by side with the difference — lobo's extras on
  top. `ci.yml` grows `syscalls` (both shapes at N=nproc) and
  `profile_shape` (the profile leg can drive `ab -k` now;
  `tools/lobo-profile` takes the shape as its fourth argument). On
  macOS the tool skips by name (dtruss needs SIP down). PREDICTED per
  request at N=4 c=32 keepalive on the runner, from the source
  (`serve.lu`'s router and `serve_file`, `main.lu`'s pass, wolf_rt's
  `net.rs`/`fs.rs` at v0.2.9, nginx's `ngx_http_static_module` with
  `sendfile off` and `open_file_cache off`, its defaults):

  | syscall | lobo | nginx | what it is |
  |---|---|---|---|
  | `recvfrom` | 1 | 1 | the request; one read answers the whole head on both |
  | `statx` / `newfstatat` | **2** | **1** | lobo: the router's `fs_is_file` PATH stat (the fifo guard) + `fs_fstat` on the handle; nginx: `fstat` on the fd it opened |
  | `openat` | 1 | 1 | the file, both |
  | `read` / `pread64` | 1 | 1 | lobo `read` (the size the fstat named), nginx `pread64` |
  | `writev` | 1 | 1 | the response, one gather each |
  | `close` | 1 | 1 | the file, both (the socket lives on) |
  | `poll` / `epoll_wait` | ~0.5 [0.25, 1.0] | ~0.5 [0.25, 1.0] | one wait per PASS; eight connections per hand under `ab -k`, several ready per pass on both |
  | per connection, amortized | ~0 | ~0 | lobo: `accept4` + `ioctl(FIONBIO)` + `setsockopt(TCP_NODELAY)`; nginx: `accept4(SOCK_NONBLOCK)` + `epoll_ctl` + `setsockopt(TCP_NODELAY)` on the first keepalive response — thousands of requests per connection at `-t 8` |
  | **calls per request** | **~7.5** | **~6.5** | **lobo − nginx ≈ +1.0: the router's path stat** |

  On the close shape, the same plus the accept: lobo `accept4` 1,
  `ioctl` 1, `setsockopt` 1, `close` 2, `poll` ~1.5 (the pass's wait
  plus the zero-budget probe before every accept after the first in a
  burst, read as 1.06 at N=1 before) ≈ **12.2** (the earlier number); nginx
  `accept4` 1, `epoll_ctl` 1, `close` 2, `epoll_wait` ~1, and no
  `setsockopt` (nginx sets `TCP_NODELAY` only when a connection goes
  keepalive) ≈ **10**; lobo − nginx ≈ +2: the path stat, and the
  `ioctl` + `setsockopt` + the probe `poll` against nginx's one
  `epoll_ctl`. The prediction the whole item rests on, stated so it
  can be wrong: **the keepalive gap is NOT in the count** — one
  syscall of ~7.5 at ~3.5% per syscall (earlier: three fewer read as
  +10.5%) is ~3–4% of a 1.65x gap, and the rest is the cost per call
  (`poll` over eleven fds against `epoll_wait`; `writev` and `close`
  are the kernel's and nginx pays them too) and lobo's user space
  (the runtime's string materialization, `94af3b4`'s ~5 of 63 µs). The
  profile leg on the keepalive shape (`profile_shape=keepalive`,
  dispatched in the same job) is what says which. MEASURED (run
  34504504973, the same VM as the pin's set, both shapes at N=4
  c=32; the first cut of the tool printed a doubled total by counting
  strace's own `total` row as a syscall — fixed, the per-syscall rows
  were right): keepalive **lobo 7.41, nginx 6.14, +1.27** — `statx`
  2.00 vs `fstat` 1.00 (the router's path stat is the +1.00, exactly
  the prediction), `read` 1.02 vs `pread64` 1.00, `recvfrom`/`openat`/
  `writev`/`close` 1.00 each on both, `poll` 0.15 vs `epoll_wait` 0.13
  (the pass's wait serves ~7 requests on both — the loop shape is
  nginx's), and the small change nginx has none of: the signal
  self-raise probe (`kill` + `getpid` + `rt_sigreturn` + `write`, 0.03
  each, 0.12 together — `sig_poll_ms` fires every ~33 requests at this
  rate), `futex` 0.06 and `brk` 0.04 (the runtime's), the accept side
  0.03. Close: **lobo 13.36, nginx 10.13, +3.22** — on top of the path
  stat, `ioctl(FIONBIO)` 1.01 and `setsockopt(TCP_NODELAY)` 1.01 per
  connection (the runtime's accept posture: std's `accept4` carries
  only `SOCK_CLOEXEC`, then a separate non-blocking ioctl, then Nagle
  off on every stream; nginx's `accept4(SOCK_NONBLOCK)` is one call
  and it sets `TCP_NODELAY` only on a connection that goes keepalive,
  so on this shape never), `poll` 1.28 (the pass's wait plus the
  zero-budget probe before every accept after a burst's first, 0.28)
  against nginx's `epoll_wait` 1.00 + `epoll_ctl` 1.13, and the herd's
  residue at four hands — `accept4` 1.08 (0.08 lost races answering
  EAGAIN), whose parks show as the reactor thread's `futex` 0.27,
  `epoll_ctl` 0.14, `epoll_wait` 0.13 and the eventfd `write`/`read`
  0.11 each: ~0.1 parks per connection, ~0.9 syscalls (wolf-lang#267,
  lobo#5: the count at N=4 on linux). The prediction held: the
  keepalive gap is NOT in the count — 7.41 against 6.14 is 1.21x in
  calls where the cell reads 1.72x in req/s — and the profile leg
  says where it is: one hand under `ab -k`, `perf` on the same VM,
  **kernel 64.2%, lobo-release 22.0%, libc 13.5%** (the close shape at
  earlier read 76/14.5/9), `writev`'s transmit path 31% inclusive, and
  the leaves under lobo's own dso are the runtime's string work —
  `malloc`/`cfree`/`realloc`/`finish_grow` ~4.5%, `ambient_alloc`
  1.8%, `__wolf_rt_strbuf_str` 1.4%, `StrSearcher`/`TwoWaySearcher`
  1.7% (`str.find`), `to_lowercase` 0.5%, and lobo's frames
  (`serve_request` 0.9%, `serve_main` 0.9%, `parse_request` 0.5%,
  `conn_step`, `serve_file`, `http_date`, `hline`, `split_lines_strict`
  ~0.4% each). A third of a keepalive request on linux is user space,
  and most of that is the runtime materializing strings (wolf-lang#191's
  seam) — the number the next lane on this cell starts from.

- **The herd (item 3): nothing to build.** wolf-lang#267 gained no
  surface this wave — a lost race on a shared listener still parks
  through the reactor, and `net_deadline(fd, 0)` still clears the
  budget — so it is said and stopped at, as the contract wrote. What
  this sprint added to it is the linux count at four hands (above:
  0.08 lost races per close-shape connection, ~0.9 syscalls of parks),
  posted on #267 and lobo#5 beside the eighteen-hand macOS number.

- **The one that needs no new wolf surface, built: the warm kind
  table.** Of the calls lobo makes that nginx does not, each is named
  with what removes it: the router's path `statx` (+1.00 per request
  on both shapes) goes with an `fs_open` that opens `O_NONBLOCK` (the
  way nginx opens, so a fifo answers instead of parking the hand and
  the classification moves to the `fstat` the handle already pays) —
  a wolf surface, FILED; `ioctl(FIONBIO)` (+1.01 per connection) goes
  with `accept4(SOCK_NONBLOCK)` in the runtime — no lobo surface, a
  wolf_rt change, FILED; `setsockopt(TCP_NODELAY)` on every accept
  (+1.01 per close-shape connection) goes with setting it lazily, the
  way nginx does — a runtime posture (#254's default), FILED with the
  count; the signal self-raise probe (+0.12) goes with a signal poll
  that does not park — a wolf surface, FILED; the probe `poll` and the
  herd's parks (+0.28, +0.9 per close connection) are wolf-lang#267's
  and stop there. The path stat is the only one lobo can remove
  alone, and it removes it by REMEMBERING: `serve.FileKinds`, a
  256-slot direct-mapped table (a byte-fold hash, one compare, never
  a scan) of the paths the router classified as regular files and
  when, threaded beside the resolver through `conn_step` → `step_serve`
  → `serve_request` → `handle_request` (one table per hand; one per
  connection on the standalone `serve_conn` path), answering
  `is_file_warm` from memory for ONE SECOND after a stat said yes and
  from `fs_is_file` otherwise. Only the KIND is remembered — size and
  mtime stay on `serve_file`'s `fs_fstat` on the handle it opens, so
  Content-Length, Last-Modified and the ETag are never a second old;
  negatives are never remembered (a file that appears is seen at once);
  a collision is a miss and a miss is the stat the router always paid.
  The exposure, named: a path swapped for a fifo with no writer inside
  the second parks the hand on the open (the guard's whole reason;
  nginx has none of it because of `O_NONBLOCK`, which is why the
  surface is filed); a path swapped for a directory inside the second
  is 404 from the handle's kind (the swap-under-us arm) instead of the
  301 the router answers once the window expires; a deleted file is
  404 from the open either way. Tests: `tests/serve/file_kinds.lu`
  (the table's contract, both lanes: cold stat, warm after a delete,
  expired after 1.1 s, a directory and a missing path answer no and
  are not remembered, a file that appears is seen) and
  `tests/serve/file_kinds_e2e.lu` (the real server: 200, the swap to
  a directory inside the window is 404, a deletion is 404, past the
  window the directory is 301). PREDICTED before the two-tree dispatch
  (this tree ÷ the pin tree `9a24fde`, one VM, the same toolchain):
  `statx` 2.00 → 1.00 per request on both shapes, every other count
  unchanged; N=4 keepalive **+3.5%** [+1.5, +5.5] (one call of 7.41,
  at the earlier ~3.5% per call on this host), N=4 close **+1.5%** [0,
  +3] (one of 13.36, and the close shape is accept- and
  teardown-bound), N=1 keepalive +3% [+1, +5], N=1 close +1.5% [0,
  +3]; the ratio 1.718x → ~1.66x on the pin set's VM class, NOT MET
  on both shapes still. MEASURED, macOS first (indicative — load 6.18
  at the start, refused on load; `LOBO_REF` the pin tree built with
  the same staged pair, 17:09Z): warm ÷ pin N=18 close **0.993x**
  [0.977, 0.998], N=18 keepalive **1.035x** [0.965, 1.306], N=1 close
  0.997x, N=1 keepalive 1.025x — the predicted sign on both keepalive
  cells (+3.5%, +2.5%) and noise on close, with nginx's own N=18
  keepalive numbers swinging 1.4x between pairs on this box, so it is
  a shape and not a number. MEASURED, linux (the result): run 34506393898
  (`parity=true ref_tree=9a24fde`, plus the count leg), a VALID set,
  load 1.95, on the runner's FASTEST class (nginx close 77.2k — the earlier
  75.4k class; the pin's own set that morning sat on the 25k class,
  so the two are read by ratio only): warm ÷ pin **N=4 close 1.021x**
  [1.011, 1.049] (56,369 vs 55,357), **N=4 keepalive 1.027x** [0.993,
  1.049] (129,474 vs 125,874), N=1 close 1.003x [0.983, 1.027], N=1
  keepalive 1.006x [0.979, 1.109]; the count leg in the same job:
  `statx` **2.00 → 1.00** per request on both shapes and every other
  row unchanged — keepalive **6.31** against nginx's 6.13 (+0.18: the
  probe, `futex`, `brk`), close **12.41** against 10.13 (+2.28: the
  accept posture and the herd). The two gating deltas landed inside
  their bands (+2.7% against +3.5% [1.5, 5.5]; +2.1% against +1.5%
  [0, 3]), the N=1 keepalive cell under its band (+0.6% against +3%
  [1, 5]) — one path stat is ~2–3% of a keepalive request on this
  host, a little under the earlier ~3.5% per call (that arithmetic was
  three calls on a slower class). The bar on this class: nginx ÷ warm
  close **1.365x** [1.346, 1.409], keepalive **1.822x** [1.744, 1.834]
  — NOT MET on both shapes, and the count now says why with nothing
  left in it: lobo is 6.31 calls to nginx's 6.13 on the keepalive
  shape and 1.82x slower, so the linux keepalive cell is the string
  runtime's third of the request (the profile above) and the kernel's
  per-call cost, not the number of calls. W8's linux standing after
  NOT MET, close 1.255x–1.365x and keepalive 1.718x–1.822x by
  VM class; macOS: lobo#7's MET, indicative at this pin.

## 2026-09-09 — the quiet set (W8 MET on macOS; the load was the whole story)

The bar is `docs/PARITY.md` (`94af3b4`, unchanged; its refusal scope
applies). No code moved this sprint. The box went quiet at 20:20Z for
the first time in three waves and the one deliverable was to spend
that window on the macOS set this ledger has owed since `94af3b4` —
refused on load at every attempt since — and to state W8's
macOS standing from VALID rows only, beside the linux rows.

- **Four sets at trunk `d0a1e67`, three VALID, one refused.** lobo
  0.1.0+dev at wolf 0.2.8 (pin 5c729e8), nginx 1.30.4, 5 pairs ×
  `ab -t 5`, c=32 over 4 generators, load(1m) read and recorded
  before each set and the box let back under 3.0 between them
  (1.83, 2.71, 2.65, 2.81). Sets 1–3 **VALID**; set 4 **REFUSED** by
  the tool, exit 3, on the gating cell's oracle spread (nginx's own
  five N=18 close numbers spread 1.168 against the 1.15 rule) — it
  is named in `docs/PARITY.md` and averaged into nothing. A refused
  set was not re-rolled: running until one comes back valid is the
  bias the ledger's own rules exist to refuse.

- **W8 is MET on macOS arm64, on both shapes.** From the three valid
  sets only, median of the set medians: N=18 close **1.033x**
  (across-set [1.032, 1.056], per-pair [1.010, 1.077]) and N=18
  keepalive **1.072x** (across-set [1.071, 1.084], per-pair [1.052,
  1.093]), against a bar of 1.10 — **6.1% and 2.5% inside it**. The
  three sets agree to ±1.2% and ±0.6%, tighter than the margin on the
  keepalive cell, so the verdict does not rest on one set landing
  well. Generators 0.26–0.38 cores against the 0.90 ceiling, nothing
  failed on any run of any set.

- **The load was the whole story on this host.** lobo answers 113k
  keepalive req/s at N=18 here against ~85k in the two earlier
  indicative sets, while nginx's own number moved only 115k → 122k;
  the macOS keepalive gap that read 2.76x, 1.62x (the
  baseline) and 1.36–1.39x (the pin and gather rows) is **1.07x**
  on a box nobody else is using. Nothing in lobo changed between
  the earlier macOS sets and these — trunk `d0a1e67` is a docs
  commit. Every prior macOS number was a measurement of the other
  lanes, and the quiet-rig rule refused them for exactly that.

- **Two cells that are new, and are not the bar's business.** On the
  keepalive gating cell lobo reaches 1.07x while burning **fewer**
  cores than nginx (10.2 against 12.5) — the first cell in the ledger
  where it is nearer on both axes at once. At N=1 on the close shape
  lobo is **faster** than nginx (0.985x, 34.4k against 34.0k), the
  first sub-1.0 cell the informative row has held. The N=1 keepalive
  cell is still 1.47x adrift and is the per-request read/serve cost
  with no distribution in the way — the number a profile leg takes
  next.

- **W8 overall is NOT met, because W8 is both hosts.** macOS is met;
  linux is not (close 1.258x, keepalive 1.652x on the CI
  runner's VM class), and the keepalive cell there is the larger half
  of the remaining gap. "Met on macOS" is a sentence about macOS,
  which is what `docs/PARITY.md` says it is.

- **The oracle had to be rebuilt before a set could be taken.** The
  pinned nginx binary was absent from this box —
  `tests/differential/bin/` is gitignored, the machine's copy was
  gone (the main checkout's path was a self-referential symlink), and
  the cached source tree under the shared scratchpad had been emptied
  by a disk reclaim. `tools/lobo-parity` refused by name (`REFUSED —
  pinned nginx missing`, exit 1) until it was restored. Rebuilt by
  `docs/DIFFERENTIAL.md`'s documented one-time recipe at the pinned
  version, tarball SHA-256 verified against
  `tests/differential/NGINX-PIN` (exact match) and `bin/nginx -v`
  reading `nginx/1.30.4`; `make -j6`, under a minute, load 2.3. This
  is a deviation from the sprint's "no build before the sets" rule,
  taken because without the oracle there is no set at all and the
  rule was protecting a window that could not otherwise be used; it
  is recorded here rather than left silent. The differential's oracle
  is restored for every lane that follows.

## 2026-09-09 — the profile leg (the leak gate, the gather read on one VM, the fstat)

The bar is `docs/PARITY.md` (`94af3b4`, unchanged; its refusal scope
applies). Every number below was PREDICTED in this entry before it
was measured. The macOS box was never quiet this sprint (load 5–11,
the other lanes' gauntlets and the user's own daemons; no window was
announced because the orchestrator said the floor had not moved), so
every macOS set is INDICATIVE and named so; the linux numbers are
read on ONE runner VM by the instrument this sprint built.

- **lobo#1 closed: a test that leaves a process is red, by name.**
  `04e0840`'s reaper matched argv[0] absolute under this root, and the
  corpus TESTS never met it: they spawn `target/lobo-debug` relative
  (no root in the command line), and `os_kill` is SIGKILL, so a test
  that trapped an assertion, or died at the runner's ceiling, left a
  master the reaper could not see and hands the master RESPAWNED as
  the reaper killed them — three lanes killed such masters by hand
  last wave, and one was alive at this sprint's open (5 h 30 m old,
  `target/lobo-debug serve -p . -c ws16_e2e/lobo.conf`, cwd
  a temporary worktree already deleted — two loopback
  listeners held). Four changes, one gate: (1) `tools/lib-rigproc.sh`
  gains the second arm of the marker — a RELATIVE argv[0] with a
  slash whose working directory is under this root (`/proc` on
  linux, one `lsof` on macOS, for those candidates only; a bare name
  and the pinned toolchain are never candidates) — reaps MASTERS
  FIRST and waits for them (a hand killed under a live master is
  replaced), then TERM, then KILL, then scans once more; and gains
  `rig_census` (name what is left, fail, kill nothing) and a
  process-group registry the exit trap takes down whole. (2)
  `tools/lobo-corpus` runs every lane under `timeout -k 5
  $LOBO_LANE_CEILING` (60 s) in the process group `timeout` leads,
  registered for the life of the run — the ceiling kills the group
  (TERM, KILL after 5 s), a signal to the runner returns from `wait`
  at once and its trap kills the same group — and after EVERY test
  file takes the census with three seconds of grace: a test that
  returned and left a process is red by name and reaped. It also
  keeps a lane's stderr and prints its tail on a red (an `assert`
  names itself there, and the runner used to throw it away). (3) The
  thirteen spawning tests spawn `{os_cwd()}/target/lobo-debug`, so a
  master they leave carries the root in argv[0]; `proxy_e2e` and
  `budget_cap_e2e` stop their master through its desk and WAIT
  instead of SIGKILLing it (the kill stays for a desk that does not
  answer). (4) The gauntlet's last step is the census: a step that
  leaked is RED there, by name, before the exit trap reaps. Proved
  by killing `prefork_e2e` mid-run four ways, the census empty after
  each: TERM to the runner (its trap killed the group), the ceiling
  at `LOBO_LANE_CEILING=4` (exit 124, group killed), `kill -9` on
  the runner then the next tool's `rig_reap_stale` (collected at
  once — the master is absolute now), and `kill -9` on the runner
  with nothing else run (the group died at the ceiling + grace).
  And proved by the gate itself: G1 of this sprint went red at
  corpus on `prefork_e2e [checked]` — a `trap(assert)` under load
  8 — and the per-file census named the master and two hands the
  trap had left, and reaped them; that is the red the issue asked
  for. Then the flake itself, chased for two hours because the gate
  kept catching it: `prefork_e2e` went red INSIDE the corpus runner
  5 times in 14 invocations (G1, G3, a sanity run, two runner loops;
  `trap(assert)` on either lane, or the native lane at the ceiling)
  and 1 time in 57 outside it (`conform-run` foreground and
  background, `wolf run`, with and without a re-stage, at loads 4–21).
  What the chase established, each with its instrument: (a)
  `conform-run --native` SWALLOWS the child's stderr (0 server lines
  on every native run, 45 on every checked one), so a ceiling kill
  on the native lane leaves no account; (b) neither rung surfaces an
  `assert`'s MESSAGE — `wolf run` prints the location only, the
  record carries the kind (and the checked machine a byte span),
  filed as a comment on wolf-lang#150 — so the test now prints a
  `step N` marker before each step (the record keeps stdout) and the
  runner maps a checked-lane `x-trap-span` to a line; (c) the two
  reds that carried server events trapped at two different steps
  (once with the hands just up, once right after step 4's `stop`),
  which is load meeting one-shot asserts and 6–10 s bounds, not one
  mechanism: the step-2 GET is a poll now and every bound in the
  file is ~2.5x wider (ceilings for a hung server, on a box at load
  5–20). Then G5 named it: with the markers and the span-to-line in
  place, the red said `step 3: distribution` and `prefork_e2e.lu:300`
  — the assertion that sixty connection-per-request GETs reach BOTH
  hands. This host distributes nothing over the shared listener
  (wolf-lang#240: the hands race, and a hand the scheduler has parked loses
  every race while it is parked), so on a loaded box all sixty went
  to one hand and the 2 s status poll that followed sent no more.
  The check keeps sending while it polls now, up to ~600 more; the
  assertion is unchanged. The runner-only concentration is recorded, not explained;
  what IS explained is the native lane's ceiling — the runner remakes
  the stage every run, so the native lane's compile is cold and
  inside its ceiling, and under this box's load the compile-plus-run
  passed 60 s five times (G3, G4, and three loop runs; the census
  found nothing behind any of them and the next lane ran at once),
  so the native lane's ceiling is 3x and a lane past 20 s prints
  its wall beside its verdict. And one more thing the short-ceiling
  proofs found: `timeout -k` TERMs the group and returns the moment
  its own child dies, so its KILL never reaches the REST of the
  group, and a master that took the TERM mid-`quit` absorbed it
  (master and two hands alive after a 3 s ceiling, caught by the
  census); the runner now TERMs and KILLs the group itself after a
  ceiling — at `LOBO_LANE_CEILING=2` both lanes die and the census is
  empty.
  Beside all that, `os_kill` being SIGKILL-only and no process-group
  surface existing in the language is the reason the whole gate had
  to live in sh: commented on wolf-lang#141 with the shape a test
  needs (`os_kill_with(h, meaning)` and a group to name).

- **lobo#6: the gather, read on ONE VM.** `tools/lobo-parity` takes
  `LOBO_REF=<binary>`: every pair then runs THREE fresh servers —
  this tree, the reference, nginx — the two lobos alternating their
  order pair by pair, and the table carries nginx ÷ each and the
  DELTA this ÷ ref with its min and max. `ci.yml` grows `ref_tree`
  (a second ref built beside the checkout with the SAME staged
  toolchain, in a worktree) and `profile` (the profile leg).
  The reference is a THROWAWAY branch (`965ddda`):
  trunk `7c99905` with the earlier copy back on the plaintext small arm
  — the body pushed byte by byte behind the head, one
  `net_write_bytes` — and nothing else, at the v0.2.8 pin. PREDICTED
  before the dispatch: gather ÷ copy on one 4-vcpu runner VM —
  N=1 keepalive **1.15x** [1.08, 1.25], N=1 close **1.08x** [1.03,
  1.15], N=4 keepalive **1.10x** [1.04, 1.18], N=4 close **1.04x**
  [0.98, 1.10]; the per-pair spread of the delta inside one VM under
  ±3%, so the delta is READABLE from the parity leg and lobo#6's
  "worse on linux" was the VM lottery (a correction made at the time). The
  reasoning: on macOS at N=1 the copy cost 13–16% of a 21–32 µs
  request — ~4 µs in situ, twice the 1.8 ns/byte microbench, the
  buffer's doubling reallocations and the cache being the rest — and
  the runner's core is ~2x slower per byte on a request ~2x longer,
  so the share is the same order; at N=4 the close cell is
  accept-bound and dilutes it, keepalive does not. The profile leg
  (`tools/lobo-profile`: `perf record` on the one serving process
  under the close shape, `perf report` by symbol and by dso, then
  `strace -c` on a separate drive) is dispatched in the same job so
  the SHARES sit beside the ratio: predicted, `writev` at the same
  count `sendto` had, the byte loop's self time present in the copy
  tree's profile and absent from the gather's, syscall shares
  otherwise identical. MEASURED, linux x86-64, run 34355608599, a
  VALID set (load 1.81, nginx close 28,337 — the pin run's class of
  VM): gather ÷ copy N=4 close **1.005x** [1.003, 1.017] (21,924 vs
  21,696; nginx ÷ gather 1.301x, ÷ copy 1.310x), N=4 keepalive
  **1.020x** [1.001, 1.034] (53,509 vs 52,708; 1.820x / 1.857x), N=1
  close 0.998x [0.977, 1.031], N=1 keepalive 1.014x [0.971, 1.058].
  The delta's own spread inside one VM is ±1.5% on the gating cells:
  the instrument reads to ~2%, the ~10% lobo#6 was filed on would
  have been plain, and it is not there — the gather is +0.5% / +2%,
  the two-and-two reading was two VM classes. **The prediction was
  wrong** (1.10–1.15x), and wrong for a reason worth writing down:
  it was made from macOS N=1 cells that the tool had REFUSED (the
  single-process P/E-core swing is 30%+ there), and this sprint's
  own indicative macOS set reads gather ÷ copy 0.989x [0.976, 1.036]
  / 0.999x [0.986, 1.095] at N=18 and 1.126x [0.618, 1.176] on the
  refused N=1 keepalive cell — a refused cell is not a number in
  either direction. **The number came from the parity leg.** The
  profile leg's `strace -c` (same run, `docs/PROFILE.md`) confirms
  the shape without a rate: 10,972 `writev` where the copy has
  11,065 `sendto`, every other count per request identical — and
  counts FOUR `statx` per file request, the fourth the runtime's own
  inside `fs_read_bytes`, which `94af3b4` could not see and item 3
  removes. Its `perf report` tables were empty by a tool bug (the
  data file chowned away from the user that reads it), fixed the
  same day and re-run with the fstat pair. lobo#6 closed with the
  table.

- **`fs_fstat` consumed (wolf-lang#261, item 3).** `serve_file`
  opens FIRST and asks the handle — kind, size, mtime in one
  `fs_fstat` — where the earlier code left `fs_size` and `fs_modified_ms` as
  two path stats ahead of a `fs_read_bytes` that opened the file
  again (and, inside the runtime's `fs::read`, fstat'd it once more
  for its buffer). Every arm reads through that handle (`read_exact`,
  the size the fstat named) and closes it on its own way out; the
  budgeted arms close it and hand the PATH to their proc as before;
  the streamed arm no longer opens a second time after the head. The
  router's `fs_is_file` stays (the guard against a blocking open on
  a fifo, which no stat after the open can be). `dryrun`'s probe
  takes the same shape. Per file request: three path stats → one,
  plus one fstat (nginx: one open, one fstat). PREDICTED: on the
  runner VM, fstat ÷ ref at N=1 keepalive **1.03x** [1.00, 1.06]
  (two `newfstatat` at ~1 µs each of a ~30 µs request), N=1 close
  1.02x [0.99, 1.05], both N=4 cells inside the pair spread — the earlier
  "within noise" still holds on the gating cells with the
  syscall-first runtime; `strace -c` shows `newfstatat` per request
  3 → 1. macOS indicative: N=1 keepalive +2–5%. MEASURED, linux
  x86-64, run 34362397588, a VALID set on the same VM class as the
  lobo#6 read (load 1.95, nginx close 28,860), fstat ÷ gather: N=4
  close **1.038x** [1.036, 1.041] (22,956 vs 22,094), N=4 keepalive
  **1.105x** [1.094, 1.111] (59,626 vs 53,985), N=1 close 1.090x
  [1.023, 1.100], N=1 keepalive 1.129x [1.127, 1.171] — every spread
  under ±2%, and ABOVE the prediction: three syscalls fewer per
  request (`strace -c`, same run: `statx` 4 → 2 — the fourth was the
  runtime's own inside `fs_read_bytes` — and `read` 2 → 1, ~15.3 →
  ~12.2 calls per request) is a tenth of a keepalive request on this
  host once the reactor trips are gone. The earlier "within noise" does
  not hold with the syscall-first runtime on linux. W8's linux cells
  read **close 1.258x** [1.240, 1.277] and **keepalive 1.652x**
  [1.638, 1.671] on this VM class (1.301x / 1.820x before it), NOT
  MET on both. The profile leg's `perf` tables came through this
  time (`docs/PROFILE.md`): the process is 76% kernel, `writev`'s
  transmit path a quarter and `close(2)` a sixth of it,
  `link_path_walk` halved, lobo's own frames under 1%. macOS
  (REFUSED on load 9.77, indicative): fstat ÷ gather N=18 close
  1.016x [0.998, 1.026], N=18 keepalive 1.102x [0.628, 1.544]
  (unreadable), N=1 close 0.980x, N=1 keepalive 1.082x [1.002,
  1.104] — the same sign, not a number.

- **The herd (item 4): nothing to build.** wolf-lang#267 has no
  surface this wave; the earlier number stands (64% of a hand at N=18,
  the losers' park is the reactor round-trip). Not re-probed.

- Gates, exit-code checked, none piped: G1 RED (exit 1 — the leak
  gate proving itself on `prefork_e2e`'s trapped checked lane; the
  census named and reaped its master and two hands), G2 **GREEN**
  (exit 0, 255/255, nothing left behind) → the lobo#1 and instrument
  commits; G3 RED, G4 RED, G5 RED (exit 1 each — `prefork_e2e` at
  the native ceiling, at the native ceiling, and the checked trap
  that G5's instrumentation finally named: step 3, line 300), G6
  **GREEN** (exit 0, 255/255, differentials 3/3, 8/8, 9/9, nothing
  left behind) → the fstat and hardening commits. CI: 34355608599
  (lobo#6's read, VALID) and 34362397588 (the fstat pair, VALID),
  both success, watched once each at `--interval 120`.

## 2026-09-09 — the quiet box (refused at the bound), the syscall-first pin, one gathered write

The bar is `docs/PARITY.md` (`94af3b4`, unchanged; its refusal scope
applies). Every change below was predicted in this entry BEFORE it
was measured, then measured by `tools/lobo-parity` on both hosts,
the load quoted beside the number. The linux series is six VALID sets on
the CI runner (one per step, a control at the pin, one at the
v0.2.8 tag), against a baseline taken at trunk
`1318cfe` in this session (run 34307802770, load 1.97): close
**1.981x** [1.962, 2.028] (14,380 vs 28,783 req/s), keepalive
**3.178x** [2.954, 3.496] (30,361 vs 97,902), N=1 close 2.917x, N=1
keepalive 4.475x. The macOS series is INDICATIVE, every set refused
on load, for the reason the first item states.

- The quiet macOS baseline, owed since `94af3b4`, is REFUSED at the
  bound. The sprint's first deliverable was a set at `1318cfe`
  under the quiet-rig rule before any code moved: the window was
  announced to the orchestrator at 03:38Z with its bound (fifty
  minutes of waiting, then a refusal), the sibling lanes held their
  gauntlets, and a waiter polled `uptime` for load(1m) < 3.0. It
  never saw it — 4.98, 11.37, 8.48, 7.07, 5.41, 4.09, 6.14, 5.06,
  7.74, 8.00, 7.08 … 4.81 at 04:28Z — and the residents were the
  user's own `mediaanalysisd` (15–123% cpu the whole window) and
  `XprotectService` (~50%), plus one sibling's `cargo xtask ci`. So
  the set was refused by name, W8 stays UNMEASURED on macOS, and
  the orchestrator's call at the bound was no further window that
  night. One INDICATIVE set was taken at the bound (04:29Z, load
  3.92 at the start, 20 during it as the other lanes resumed; the
  tool refused it on load and on nginx's N=18 keepalive spread
  1.278): close 1.096x [0.937, 1.183] (19,093 vs 20,919), keepalive
  1.623x [1.508, 1.971] (60,950 vs 113,353), N=1 close 2.271x, N=1
  keepalive 3.180x (cells refused on their own spread). Beside
  the four earlier refused sets (1.067x / 1.637x) it is the same shape.
  The ledger carries the load beside every row. A quiet macOS set
  is still the first thing the next lane on this box owes; this
  sprint's macOS rows are indicative by the same rule and are never
  averaged in.

- The pin moves to the syscall-first runtime: wolf 398e5f5 (v0.2.6)
  → **bd7caff** (trunk, `0.2.7+dev.bd7caff`, dev-stamped the way
  `04e0840` pinned 32f66bf), because r11 had not tagged v0.2.8 when this
  sprint reached its pin step (`git tag` tops out at v0.2.7, six
  commits behind, carrying neither #257 nor #254); the re-pin to the
  tag rides r11's landing. Forty-five commits over three trains,
  classed in `wolf-toolchain.toml`: **#257 closes** (`[os.net.io]`,
  every parking net call tries the syscall first and parks on
  WouldBlock only — BEHAVIORAL-COST-ONLY, the rows unchanged);
  **#254 closes** (`net_writev`, `net_nodelay`, and **TCP_NODELAY on
  by default** on every stream — two new builtins and one behavioral
  default); the new `--help` and the E0301 std-root note
  (DIAGNOSTIC-ONLY); wolf-lang#248's sched admission (spec/xtask); r10's
  v0.2.7 and the docs passes (MECHANICAL: the `.wolfi` toolchain
  stamp). Predicted source motion for the pin's own sake: ZERO;
  measured: zero — the re-record moves every `.wolfi` header's stamp
  (0.2.6 → 0.2.7+dev.bd7caff), the export/pkg hashes and the six
  std dep-hashes (re-derived under the new driver, the `04e0840` shape),
  and NOT ONE item line in fourteen modules. lupin stays 0.1.27
  (the pairing gap is ZERO again — wolf@bd7caff declares 0.1.27; the
  LANE gap is named: `net_writev`/`net_nodelay` are not on the lupin
  lane until wolf-interp#67, and lupin resolves a builtin at the
  call, probed, so the lupin-lane tests that stage `serve` keep
  their lanes). wolf-lang#146 re-probed at this pin (the FOURTEENTH
  measurement): still the `sc_muladd` dominance ICE, `WOLF_MIDEND=0`
  stays. Predicted, from `94af3b4`'s arithmetic (three reactor trips per
  request ~30 of 63 µs; the one-write change took one; wolf-lang#262 measured
  53.3 → 21.2 µs at N=1 on this box under load with the two-write
  lobo): linux N=4 keepalive 3.178x → ~2.0x [1.8, 2.3] (lobo's hands
  are not idle — 3.16 cores — so the two trips' share of a request's
  cpu, ~35–40%, comes back as throughput), N=4 close 1.981x → ~1.7x
  [1.5, 1.9] (the accept keeps its park; the read/write trips go);
  macOS N=18 keepalive ~1.62x → ~1.25x [1.15, 1.4] (wolf-lang#262's 2.45x →
  1.60x and the one-write change's 2.55x → 1.64x remove overlapping trips, so the
  sum is less than the product), N=18 close ~1.10x → ~1.03x [0.98,
  1.08] (herd-bound; the losers still park), N=1 keepalive ~3.2x →
  ~1.6x [1.4, 1.9], N=1 close ~2.3x → ~1.15x [1.0, 1.3]. The
  TCP_NODELAY default gets no number of its own: lobo already wrote
  once on the measured path, so there is no second segment
  for Nagle to hold; on linux it retires the CLASS of stall.
  Measured, linux x86-64 (run 34311866103, load 1.99, a VALID set, against the session's baseline run 34307802770): keepalive **3.178x → 1.862x** [1.852, 1.870], lobo 30,361 → 52,818 req/s at 2.97 cores (nginx 98,529); close **1.981x → 1.300x** [1.290, 1.310], 14,380 → 21,879 at 2.01 cores (was 2.39; nginx 28,454 at 1.58); N=1 close 2.917x → 1.464x (6,545 → 13,150); N=1 keepalive 4.475x → 1.821x (9,558 → 23,748). Keepalive landed inside its prediction; close landed BELOW it (1.30x against ~1.7x [1.5, 1.9]): the winner of the accept race no longer parks either, and at four hands the winner's path is more of the cell than the losers' parks — the prediction charged the whole accept path to the herd. Measured, macOS arm64
  (REFUSED on load 7.53 — 14.7 during — and on nginx's N=18 keepalive
  spread 1.317; indicative, against the session's own refused
  baseline): keepalive 1.623x → **1.355x** [1.322, 1.385], lobo
  60,950 → 85,375 req/s at 10.23 cores (nginx 117,096 at 11.12);
  close 1.096x → **1.010x** [0.998, 1.043], 19,093 → 19,829 at 5.35
  cores (was 6.24; nginx 20,210 at 3.40); N=1 close 2.271x → 1.039x
  (12,083 → 27,807); N=1 keepalive 3.180x → 1.775x (21,513 →
  43,968). Every cell inside its prediction; the N=1 keepalive cell
  is the profile's own number — 21.5k → 44.0k is 46 → 23 µs, the
  ~20 µs two reactor trips were priced at.

- One gathered write, no copy (wolf-lang#254 consumed). The earlier
  `serve.one_write` copied the body behind the head's bytes at
  ~1.8 ns per byte (2 µs on the 1 KiB parity body) on keepalive up
  to 64 KiB and on close up to 4 KiB, and wrote twice above that,
  because the copy was priced against the stall and the second
  reactor trip. `net_writev` costs neither: the plaintext small-file
  arm now materializes the head's bytes in the response region
  (F-0072), MOVES the body behind them into a two-part gather (a
  push moves the list header, not its bytes — checked against the
  runtime: `__wolf_rt_net_writev` reads the part headers through the
  outer list, nothing is copied), and hands both to the kernel as
  one `writev(2)`. `one_write` and its size rules are RETIRED: every
  small plaintext response, either shape, any size to 64 KiB, is one
  syscall. Two arms keep their shape, each with its reason in the
  source: the TLS arm keeps the copy (the record layer seals a
  contiguous plaintext; the gather cannot reach a sealed socket, and
  the copy is ~1.8 ns/byte beside the seal's own per-byte work), and
  the budgeted arm (`budget.body_small`) keeps its two writes,
  because the gather's two-part list must live in the capped region
  beside the body (E1010 forbids storing it outside) and the cap
  envelope leaves that region exactly sixteen ledger units at a
  power-of-two body — `charge(N) = 16 × pow2ceil(N) − 16` under a
  cap of `16 × pow2ceil(budget)` — which is less than one list
  header; with TCP_NODELAY the runtime's default and a write into
  an empty buffer parking nowhere, its second write is one syscall
  on the budgeted path only, and re-deriving the cap envelope with a constant for
  the gather is named residue. `tcp_nodelay` moves from
  `planned` — twenty-two waves — to **implemented**, with the
  delta named in the table: nginx's default is `on` and applies to
  keepalive connections only; lobo's `on` is the runtime's posture on
  every accepted stream, and `off` puts Nagle back (`net_nodelay`
  on accept, both listeners), resolved first-server-else-http like
  the rest of the limits family, the -t half refusing a bad flag in
  the oracle's own words, a location-level row parsing and not
  applying (the L009 posture). Witnesses:
  `tests/serve/writev_sizes.lu` (four files at the retired bounds'
  edges — 4095, 4097, 65536, 65537 — served on both shapes and
  compared byte for byte; `tcp_nodelay` resolved through
  `serve.resolve_limits`), `tests/config/limits_directives.lu`
  (the flag's resolution and its -t diagnostic), and
  `tests/serve/keepalive_one_write.lu` kept as the clock. Predicted:
  the copy is ~2 µs of a ~21 µs post-pin request at N=1, so linux
  N=4 keepalive ~2.0x → ~1.85x and N=1 keepalive lobo +5–10%; close
  cells within noise (2 µs against an accept-bound request); macOS
  N=18 keepalive ~1.25x → ~1.15x [1.05, 1.25]. Measured, linux
  x86-64 (run 34316912557, load 1.91, a VALID set — on a runner VM
  2.3–2.6x faster than the pin's, nginx's own close 28.5k → 75.4k
  req/s): keepalive 1.862x → **1.929x** [1.892, 1.943], lobo 52,818
  → 118,854 (nginx 229,209); close 1.300x → **1.413x** [1.396,
  1.421], 21,879 → 53,768 (nginx 75,387); N=1 close 1.464x →
  1.510x; N=1 keepalive 1.821x → 2.081x. NOT the predicted ~1.85x:
  every ratio reads a few percent higher, and the VM change is the
  larger effect by an order of magnitude (the gather replaces a
  2 µs byte loop with one list and one syscall, and moved the
  macOS N=1 cells +13–16%), so the linux delta for this change is
  not readable off these two runs and this entry does not claim
  one; the same-box ratio is the statistic, and the runner is not
  the same box run to run. A second dispatch (run 34317432651, load 1.79, VALID on the gating
  cells, a third VM: nginx close 56.5k) read close **1.439x** [1.436,
  1.450] (39,205 vs 56,515) and keepalive **2.086x** [2.056, 2.117]
  (85,193 vs 178,211). A CONTROL at the pin commit, dispatched after both
  (run 34318089358, load 1.92, VALID, the slowest VM of the series:
  nginx close 25.6k), read close **1.296x** [1.283, 1.313] and
  keepalive 1.928x [1.860, 1.991] — two pin runs agreeing to 0.3%,
  two gather runs ~10% above them, and this entry filed that as a
  regression (lobo#6). Then the re-pin at the v0.2.8 tag (the next
  item: the same lobo source) read close **1.273x** on a sixth VM,
  the best close ratio of the whole series, with the gather in
  place. CORRECTED, in this entry rather than by rewriting it: six
  VALID sets on six VMs (nginx's own close 25.6k–75.4k req/s) spread
  1.27x–1.44x on close and 1.78x–2.09x on keepalive with no change
  to lobo, which is wider than any delta a 2 µs byte loop against
  one list and one syscall could carry. The prediction (~1.85x,
  close within noise) is neither confirmed nor refuted on linux —
  the runner cannot see a change of this size in either direction —
  and it is confirmed on macOS at N=1 (+13–16%, indicative). lobo#6
  stays open, downgraded from a regression to the instrument nobody
  has run (a linux profile leg: `strace -c` / `perf stat`, `writev`
  vs `sendto`, `drain_vectored` vs the byte loop); the change stands
  as measured. Measured, macOS arm64 (REFUSED on
  load 7.43 — 16.0 during — indicative, against the session's pin
  set): N=18 keepalive 1.355x → **1.369x** [1.352, 1.404], lobo
  85,375 → 84,154 req/s at 10.67 cores (nginx 115,005 at 11.18) —
  NOT the predicted ~1.15x, within the pair spread of no change;
  N=18 close 1.010x → 1.014x [0.982, 1.025] (19,829 → 20,100), as
  predicted within noise; N=1 keepalive 1.775x → **1.627x** (43,968
  → 50,842, +16%) and N=1 close 1.039x → **0.987x** (27,807 →
  31,321, +13%) — the copy's share of a single hand's request,
  larger than the ~10% predicted. The two cells disagree for a
  reason worth stating: at eighteen hands on this box lobo answers
  ~85k keepalive req/s at ~10.5 cores against nginx's ~115k at ~11.2
  with or without the copy, so the gap there is not per-request
  user-space cost at all — it is what a hand does between
  requests (the `poll` over a shared set, the parks), which the N=1
  cell never pays.

- The re-pin, at the tag. r11 tagged **v0.2.8** (`5c729e8`, trunk
  HEAD: wolf-lang#262 and wolf-lang#269) while this sprint was measuring, and the pin
  moved to it the same day as its own commit, the release stamp
  granted at the tag (`wolf 0.2.8 (wolfgang, pin 5c729e8)`; lobo's
  `-v` says `built with wolf 0.2.8`; the channel stays `+dev`).
  bd7caff → 5c729e8 is nine commits: wolf-lang#269's `str.to_int` (#263) and
  `fs_fstat(fd)` (#261 — lobo's own filing, answered: kind,
  size and mtime from one metadata read on an open handle; the two
  path stats `serve_file` still pays are now foldable, and that is
  the next lane's line, not this pin's), the version sites, the
  CHANGELOG and the interface-pretty snapshot. Predicted source
  motion for the re-pin's own sake: zero; measured: zero (the
  `.wolfi` stamp 0.2.7+dev.bd7caff → 0.2.8 in fourteen headers,
  not one item line). Predicted numbers: none move — nothing on
  lobo's request path is in the nine commits. Measured, linux
  x86-64 (run 34321060660, load 1.88, VALID, a sixth VM — nginx
  close 45.3k): close **1.273x** [1.245, 1.303] (35,472 vs 45,342),
  keepalive **1.784x** [1.754, 1.860] (90,675 vs 163,157), N=1
  close 1.485x, N=1 keepalive 1.870x — nothing moved that the
  runner's own VM spread does not cover, and the close cell read
  the best ratio of the series with the gather in place (see the
  previous item's correction). Measured, macOS arm64 (REFUSED on load 5.26 —
  14.3 during — indicative): N=18 close 1.016x [0.804, 1.035]
  (20,781 vs 20,496), keepalive 1.387x [1.363, 1.458] (85,373 vs
  118,260), N=1 close 1.044x (31,469 vs 32,394), N=1 keepalive
  1.664x (52,104 vs 82,012) — against the dev-sha pin's 1.014x /
  1.369x / 0.987x / 1.627x, nothing moved, as predicted. wolf-lang#146 re-probed at the tag (the
  FIFTEENTH measurement): still open, `WOLF_MIDEND=0` stays. The
  pairing gap is zero (wolf@v0.2.8 declares lupin 0.1.27).

- The herd, re-probed only as far as the park cost moved — and it
  did not. `94af3b4`'s probe shape on the pin tree (`8859ac9`, lobo's
  source untouched): eighteen hands, the close shape under four `ab
  -t 20 -c 8` generators (20,546 req/s summed; `94af3b4` saw 19,300),
  `sample(1)` ten seconds at 1 ms on one hand's main thread, 7,931
  samples, load 7.7 (a one-thread profile's proportions survive a
  loaded box — `94af3b4` measured that twice). Predicted: cvwait falls
  but stays the largest leaf, ~45–55% of the hand. Measured:
  `net_accept` **69.4%** inclusive (`94af3b4`: 58.5%), of which
  `__psynch_cvwait` under `reactor::submit → wait_on` is **64.0%**
  (`94af3b4`: 63.6%), `accept(2)` itself 2.6%, the caller's `kevent`
  2.5%, `net_wait` 18.3%, serving ~5%. **The herd is still 64% of a
  hand, to the tenth of a point** — above the prediction, because
  #257 removed the park a call made BEFORE its syscall, and a losing
  hand never had a use for that one: its `accept(2)` answers EAGAIN
  and it parks AFTER, against the 5 ms budget, and that park is the
  same reactor round-trip it always was. The `wolf-reactor` thread
  the N=1 keepalive shape no longer starts is running in every hand
  of a herd; what #257 bought the close cell is the WINNER's path
  (linux 1.981x → 1.300x, the cores 6.24 → 5.35 here), not the
  seventeen parks per connection. The earlier probe shape (watch the
  listener every 2nd/4th pass, a 1 ms budget) was not re-run: it
  priced knobs against a park cost that has not changed. What would
  move it, named and FILED, not built: a lost race that answers
  without parking — and `net_deadline(fd, 0)` CLEARS a budget
  (net.rs, `ms <= 0`), so nothing in the language asks for "try
  once, `timeout` on EAGAIN", the shape a level-triggered `net_wait`
  loop wants; that is wolf-lang#267, with lobo#5 holding lobo's
  side (the posture, the table, and the other lever: a wake the
  kernel distributes — `EPOLLEXCLUSIVE`, or `reuse_port` where it
  distributes, which is linux and not here). `docs/PROFILE.md`
  carries the table.

- Not done, by name: the linux profile leg lobo#6 asks for (the
  runner's VM spread is wider than the gather's delta, and only a
  profile on that host reads under it); consuming `fs_fstat` (the
  two path stats, wolf-lang#261 answered at the tag); the streamed arm's head still leaves
  before its first chunk (one more syscall per streamed response,
  no stall now that Nagle is off — a gather of head + first chunk
  is a dozen lines for the next lane that measures a large-file
  shape); the cap envelope's re-derivation; no `open_file_cache`; no stat cache;
  no quiet macOS set (the box, not the lane).

## 2026-09-09 — the gap closes (`94af3b4`'s list, in its order, a number beside each)

The bar is `docs/PARITY.md` (`94af3b4`, unchanged); every change below
was predicted in this entry BEFORE it was measured, then measured
by `tools/lobo-parity` on both hosts, the load quoted beside the
number. The definition question `94af3b4` left open is settled first,
in `docs/PARITY.md` under *Refusal scope*: the validity rules are
read per cell, a refused N=1 cell marks its own rows and leaves the
gating verdict standing, and the tool implements it.

The baseline this entry measures against (trunk `023ec64`, taken
in this session): see the ledger rows dated 2026-09-09. The linux
series is four VALID sets. The macOS series is four sets the tool
REFUSED on the quiet-rig rule, every one: the box carried other
lanes' work for the whole sprint (a fuzzer at four cores, a VM, a
`rustc`, wolf-lang#262's own lobo bench, `mediaanalysisd`), the quiet-box
waiter never saw load(1m) under 2.8 in two hours, and the sets
were taken at loads 7.24 / 4.19 / 9.84 / 8.25 so the sprint would
have the shape of the number rather than nothing. They are
indicative, named as refused, and not in the ledger as results; a
quiet-box re-measure is the first thing the next lane on this box
owes. Read with that caveat, they move the same way linux did.

- One buffer, one write (lobo#3). A small static response's head
  and body left as two `net_write`s; on linux the second, small
  segment waited behind Nagle for a delayed ACK, 40 ms per keepalive
  request. Now the head's bytes are materialized in the response
  region and the body pushed behind them (~1.8 ns per byte: 2 µs
  for a 1 KiB body, measured at 300k iterations), one
  `net_write_bytes`, one reactor round-trip fewer. The rule
  (`serve.one_write`): every keepalive response up to the 64 KiB
  small-file bound takes the copy (40 ms against at most ~120 µs);
  a `Connection: close` response, which never stalls, takes it up to
  4 KiB where the copy costs about what the second round-trip did.
  The TLS arm writes one record the same way. The budgeted arm keeps
  its two writes: its region cap is exactly the ledger's charge for
  one body copy at a power-of-two budget (the cap envelope), and a second copy
  would breach a cap the meter had admitted. Named delta until
  wolf-lang#254's `writev`: a keepalive response between 4 and
  64 KiB pays the copy on every host, including the two that never
  stalled.
  `tests/serve/keepalive_one_write.lu` is the witness: eight
  keepalive requests inside 100 ms (stalled, they take 320+).
  Predicted, linux N=4: keepalive 110.9x → 3–4x (the stall is
  the whole number; lobo's keepalive lands at 2–2.5x its own close
  rate, 22–28k req/s against nginx's 86k), close 2.27x → ~2.1x (one
  reactor trip fewer of three). Predicted, macOS N=18: keepalive
  2.76x → 2.3x [2.1, 2.5] (one of three reactor round-trips per
  request gone, and at eighteen hands the round-trips are most of
  the 285 µs of cpu a request burns), close 1.15x → ~1.10x (a
  herd-bound cell; little of it is the write); N=1 keepalive 3.99x →
  ~3.5x, N=1 close 2.42x → ~2.2x. Measured, linux x86-64 (the
  runner, load 1.90, a VALID set, run 34296065145 against the
  session's baseline run 34294755111 at load 1.91): keepalive
  **110.7x → 3.315x** [3.215, 3.503], lobo 781 → 26,189 req/s;
  close **2.267x → 1.971x** [1.941, 1.985], 11,127 → 12,891; N=1
  close 3.410x → 2.695x; N=1 keepalive 44.1x → 4.525x (781 →
  7,667). The stall is gone; what is left on linux is the reactor
  round-trip (wolf-lang#257) and the accept path. Measured, macOS
  arm64 (REFUSED on load, indicative; load 4.19, the oracle stable
  on both gating cells, against the session's own refused baseline
  at load 7.24 and `94af3b4`'s quiet set): keepalive 2.550x → **1.990x**
  [1.986, 2.044], lobo 44,864 → 61,082 req/s against nginx's
  121,715 (`94af3b4`'s quiet 2.761x); close 1.105x → **1.085x** [1.029,
  1.097] (`94af3b4`'s quiet 1.151x); N=1 close 2.875x → 2.018x, N=1
  keepalive 3.083x → 3.240x (the N=1 cell refused on its own
  spread in both sets). Predicted 2.3x and ~1.10x on the gating
  cells; the write was worth more than one round-trip in three.

- The stats. `94af3b4` counted three per file request; there were four:
  `fs_is_dir` and `fs_is_file` in the router, `fs_size` and
  `fs_modified_ms` in `serve_file`, each a `stat(2)` of the path,
  against nginx's one `fstat` on the fd it opened. The router now
  asks `fs_is_file` first (what nearly every request names), so a
  file request pays three; a directory request pays the two it did
  (the index candidate is tried before the directory is stat'ed,
  nginx's own order), and what any request observes is unchanged: a
  fifo, device or socket under the root still never reaches an
  `open` that could block. The other two cannot go without a
  runtime call that answers kind, size and mtime at once, or an
  fstat on the open fd; filed as wolf-lang#261 with the number. Measured on
  this box at 100k iterations: two path stats cost 1.05 ms per
  100k, ~0.5 µs each, and a read-first shape (`fs_open` +
  `fs_read_chunk` + a confirming read + `fs_close`, the size taken
  from the read) costs the same as `fs_read_bytes` within noise,
  which is why the folding stops here. Predicted: within the bar's
  noise on every cell (one stat of ~0.5 µs in a 63 µs request; the
  method sees nothing under ten percent). Measured, linux x86-64
  (run 34296624364, load 1.85, VALID, against the one-write run):
  close 1.971x → 1.952x [1.925, 1.983], keepalive 3.315x → 3.297x
  [3.066, 3.522], N=1 close 2.695x → 2.684x, N=1 keepalive 4.525x →
  4.519x: within noise, as predicted (lobo's req/s rose 2–3% on
  every cell and nginx's rose with it). Measured, macOS arm64
  (REFUSED on load 9.84, indicative): close 1.085x → 1.079x [1.057,
  1.113], keepalive 1.990x → 2.007x [1.917, 2.053], N=1 close 2.018x
  → 1.890x, N=1 keepalive 3.240x → 3.369x: within noise, as
  predicted.

- The signal poll, on a budget. Every pass of a serving hand raised
  the probe meaning to itself and waited once on the runtime's
  queue, a real signal plus a cross-thread handoff, and a loaded
  hand's pass is one request long: at eighteen hands on the
  keepalive shape that was ~10% of a hand's time (`os_signal_wait`
  7.2% + `signal::raise` 3.0%, docs/PROFILE.md). The poll now runs
  when 25 ms have passed since the last one, the wait budget's own
  signal floor, so an idle hand polls exactly as often as before, a
  loaded one polls once per budget instead of once per request, and
  an operator's `kill -HUP` is seen within one budget plus one pass
  either way. Predicted, macOS N=18: keepalive 2.3x (after the one
  write) → ~2.1x and about one core fewer burned; close: the poll
  ran once per herd wake, so the cores column falls and the ratio
  moves little (the cell is accept-bound); N=1: within noise (one
  poll amortized over the many connections a saturated hand serves
  per pass). Predicted, linux N=4: keepalive a few percent, close
  within noise. Measured, linux x86-64 (run 34297057715, load 1.71,
  VALID, against the stats run): keepalive 3.297x → 3.258x [3.183,
  3.525], close 1.952x → 2.038x [1.939, 2.156], N=1 close 2.684x →
  2.968x, N=1 keepalive 4.519x → 4.419x — within the spreads on the
  gating cells, as predicted; this run landed on a faster runner VM
  (nginx's own close went 25.9k → 36.9k req/s, lobo's 13.3k →
  18.2k), which is why the statistic is a same-box ratio. Measured,
  macOS arm64 (REFUSED on load 8.25, indicative, the N=1 cell valid
  on its own rules for the first time today): keepalive 2.007x →
  **1.637x** [1.602, 1.695], lobo 60,996 → 75,482 req/s against
  nginx's 123,477, at 11.66 cores to nginx's 11.53; close 1.079x →
  **1.067x** [1.064, 1.076] at 6.78 cores (was 7.13); N=1 close
  1.890x → 1.934x, N=1 keepalive 3.369x → 3.259x. Predicted ~2.1x
  and "the cores fall, the ratio moves little": the keepalive cell
  moved 18%, twice the prediction, because at eighteen hands a
  pass IS a request and the poll was a full cross-thread handoff
  on every one of them.
- The accept herd, measured and not changed. `94af3b4`'s profile put a
  hand at eighteen hands on the close shape 64% parked in
  `net_accept`: every hand wakes on the level-triggered listener,
  one wins, the rest park in the reactor against the 5 ms accept
  budget. Two knobs were probed on a throwaway branch
  (run 34297109312, linux N=4, 3 pairs each, the
  same runner VM; the second, third and fifth sets carry the
  previous set's load, 3.07–3.38, and are refused by the rule, but
  the direction is not in doubt): a hand joining the listener to
  its wait set every second pass took close from 1.954x to 2.225x
  and keepalive from 3.17x to 3.44x; every fourth pass took close
  to 19.2x (1,474 req/s) and N=1 close to 33.7x, because a hand
  that is not watching the listener leaves connections queued while
  the watchers serve; and the accept budget at 1 ms instead of 5
  changed nothing (1.955x / 3.19x against 1.954x / 3.17x), because a
  parked loser is woken by the next connection, not by its
  deadline. So wake-fewer costs and the budget is inert, on the
  host with four hands; the eighteen-hand cell is macOS's and is in
  the ledger when the box is quiet. The win the profile priced needs
  the runtime not to park a loser at all (wolf-lang#257, the
  optimistic accept; numbers posted there) or a wake the kernel
  distributes (`EPOLLEXCLUSIVE`, or `reuse_port` where it
  distributes), and lobo's free-for-all posture stands.
- Not done, by name: `TCP_NODELAY` and `writev` (wolf-lang#254,
  wolf-lang#262's); no `open_file_cache`; no stat cache (nginx's default has
  none, and a cached mtime is a different thing to serve); the
  budgeted arm's two writes (the cap envelope would need re-deriving
  first); no pin bump: no v0.2.7 was tagged during the sprint, and
  the one being cut carries neither wolf-lang#257 nor #254 (wolf-lang#262's
  PR #262, the syscall first and `net_writev` + `TCP_NODELAY` by
  default, landed after its release commit, unmeasured, and is
  0.2.8's), so the two-numbers-per-row re-measure rides that tag.

## 2026-09-08 — the gap measured (the bar first, then the profile; nothing optimized)

W8 is nginx parity. This sprint wrote the bar down first
(`docs/PARITY.md`, committed before the tool existed), built the tool
that measures it as written (`tools/lobo-parity`; a `parity`
workflow_dispatch input runs it on the CI runner), and only then asked
where the time goes (`docs/PROFILE.md`, `sample(1)`, six profiles).

- The bar: both shapes (close, keepalive) gate; N = cpus at
  c = 32; five interleaved pairs of `ab -t 5`; the median per-pair
  ratio nginx ÷ lobo ≤ 1.10; on linux x86-64 AND macOS arm64; a set
  refused with its reason on load, generator ceiling, oracle spread or
  any failure. The first set on each host was refused: one `ab` is the
  ceiling on keepalive (0.93–1.04 cores), so the load is split across
  four generators now.
- linux x86-64, a valid set (the runner, 4 cpus): close 2.27x,
  keepalive 110.9x, NOT MET. lobo's keepalive on linux is
  781 req/s: one request per 41 ms per connection, the 40 ms
  delayed ACK meeting Nagle on lobo's two-write response. Nobody had
  taken lobo's req/s on linux before; macOS hides it (lobo#3).
- macOS arm64, the quiet box (load 2.55, after the last sibling lane
  left): close 1.15x [1.13, 1.19], keepalive 2.76x [2.65,
  2.77] at N = 18, NOT MET on both; 0.1.0's 1.50x/2.15x were one
  20k-request run and an `ab`-bound nginx. Two earlier macOS sets,
  taken under sibling-lane load, are in the ledger as REFUSED with
  their loads.
- Where the time goes, one process, keepalive, 63 µs/request:
  ~30 µs is the runtime's reactor round-trip (the serving thread
  parked in `__psynch_cvwait` 38% of the time, waiting for
  `wolf-reactor` to confirm a readiness `net_wait` had already
  reported, three times per request; the syscalls are 12%); ~16 µs
  file syscalls (one `open`, THREE `stat`); ~8 µs two `sendto`; ~7 µs
  user space of which lobo's own code is ~1.5. At eighteen hands on
  the close shape a hand is 64% parked in the accept herd. nginx's
  whole request on the same box is 19 µs. Profiled twice, loaded and
  quiet, and every proportion held within two points.
- wolf's vs lobo's: ~35 µs the language's, ~12 lobo's, ~16 the
  kernel's that nginx pays too. Filed: wolf-lang#257 (optimistic I/O
  in the runtime), wolf-lang#254 (no `TCP_NODELAY`, no `writev`),
  lobo#3 (the linux stall; one write per response is the first
  change).
- The mid-end (`WOLF_MIDEND=0`, #146, re-probed: the thirteenth
  measurement, same ICE) is worth nothing measurable on lobo's
  parse + response-head path: 534/527/534 ms vs 546/542/536 ms per
  300k iterations, and 563/555/558 vs 570/571/555 on the quiet box.
  The compiler is not where the gap is.
- Trunk was RED at the stamp step before this sprint: `be46c61`
  landed past the `v0.1.0` tag without flipping the channel to
  `+dev`. Flipped here, as `lobo-stamp` prescribes.
- `tcp_nodelay` has been `planned` in the directive table for
  twenty waves because the language cannot set it; the linux number
  is what that costs.

## 2026-09-07 — the artifact (lobo gets a version, and an archive a stranger could run)

The second sprint toward W7, and the one W7 is actually about: *someone
other than us can run it*. What this sprint owed was a version, a
release workflow that builds from the pin, an archive that carries
what a first-time user needs, and a job that installs the PUBLISHED
archive on a clean machine and proves it serves. All four landed.

THE PIN, first, because the archive is reproduced from it. `04e0840`
pinned wolf at a DEV-STAMPED trunk sha (`0.2.5+dev.32f66bf`) because
r09 had not tagged v0.2.6 yet. It has now, so this sprint takes the
v0.2.6 RELEASE TAG (`398e5f5`): a released tag is what a stranger
can reproduce and a dev stamp is not. The contract asked for the delta
to be measured rather than assumed, and it was: `32f66bf → 398e5f5` is
five commits (`a369b22` spec, `6919280` ledger, `b2880a4`
CHANGELOG, `e257914` release sites, `398e5f5` merge), ten files,
+325/−89, and under `crates/` exactly one, the interface-pretty
test snapshot re-recording its own toolchain stamp 0.2.5 → 0.2.6. Zero
compiler source, zero runtime source. So the tag cost this sprint no
source motion at all: what moved in lobo is the `.wolfi` toolchain
stamp (0.2.6, fourteen modules, ZERO item motion) and the pin
file's `version_line` losing its `+dev`. lupin went v0.1.26 → v0.1.27
alongside; the lupin lane gap narrows and this sprint does
not spend it. `net_wait`, `net_listen_with` and `os_cpus` now exist
on the reference machine, so tests that declared `lanes: native` for
those calls alone could widen, but widening a lane is a measurement
per test, routed as residue to the next maintenance sprint. Deltas
classed: ZERO behavioral, ZERO diagnostic, one mechanical.

THE VERSION, and the hole underneath it. lobo is 0.1.0 and
`-v` prints

```
lobo version: lobo/0.1.0 (built with wolf 0.2.6, pin 398e5f5)
```

That is nginx's prefix, wolf's parenthetical, and W7's acceptance
criterion met literally. `-V` adds the std tree, the tier posture and
the module set. The hole: a wolf program cannot ask what compiled it.
`wolf --version` gets its own stamp from a compile-time env its driver
reads; a wolf PROGRAM has no such input: `wolf build` takes no
define, the language has no compile-time environment read, and the package rules
forbids the build script that would write one. So lobo's provenance is
SOURCE: five constants at the top of `shell.lu`
(`release_version`, `release_channel`, `toolchain_version`,
`toolchain_pin`, `std_rev`). `tools/lobo-stamp` (a gauntlet step) is
what keeps that stamp
true: it holds every version site equal (`wolf.pkg`, the wire token in
`serve.default_opts`, the five constants, `wolf-toolchain.toml`'s
`[wolf] version_line` and `[std] rev`), and it holds the channel
against git's own tags. `""` claims to BE `v<version>` and is admitted
only when no such tag exists yet or it points at HEAD; `"+dev"` is the
answer everywhere else, and the gate is RED between the tag and
the commit that flips the channel, which is the design. Filed
upstream as wolf-lang#247: a builtin naming the compiling
toolchain, the release stamp for programs. The day it lands, two of the five
constants become that call and this tool stops holding them.

THE ARCHIVE. `tools/lobo-dist` builds with the toolchain
`wolf-toolchain.toml` names: `lib-toolchain.sh` refuses identity
drift before a line compiles, which is what "reproducible from the pin
file" *means*, and the failure the target exists to prevent is
building with whatever wolf a runner has. The build is the gauntlet's
release tier flag for flag (`WOLF_MIDEND=0` while wolf-lang#146
stands, TWELFTH measurement, still open). The archive is flat: the
binary, `conf/lobo.conf` (an nginx.conf serving `html/` on loopback
8080), `html/index.html`, an empty `logs/`, `GETTING-STARTED.md`,
README, CHANGELOG, `docs/`, LICENSE, and BUILD, the provenance
record the smoke reads back against the binary. The pack is the
reproducible-builds recipe (`--sort=name`, one `SOURCE_DATE_EPOCH`,
`--numeric-owner`, `gzip -n`) and the tool proves the pack half by
packing twice and comparing digests. GNU tar
is required for the pack, and its absence is a named refusal (macOS
ships bsdtar); UNPACKING needs nothing special, because a learner has
nothing special.

Measured on the M5 Pro laptop (aarch64-apple-darwin): just under 3 MB,
packed twice identical, and the whole build-pack-unpack-smoke cycle
runs in 7 seconds, cheap enough that it is a gauntlet step, so
the archive a stranger would download is proven on every commit rather
than at the tag. (No digest is quoted here on purpose: this file is
*inside* the archive, so an entry naming the archive's own sha256
would be a fixed point that does not exist. The `.sha256` beside each
asset on the release page is the one that means anything.)

THE SMOKE, twice. `tools/lobo-dist` ends by unpacking its own
archive somewhere else with the HOST's tar and running it as a learner
would: `-v` compared against the archive's own BUILD line, `-t -c
conf/lobo.conf`, serve, `GET /`, the body byte-compared to
`html/index.html`, the `Server:` header, then `-s stop` and a
liveness check that it actually went down. First run: `200`, 934
bytes, byte-identical, `Server: lobo/0.1.0`, `stop: shutting down
(generation 1)`. `.github/workflows/release.yml` then does it a second
time on a runner with no checkout at all (no lobo source, no
wolf, nothing but the published archive, curl and tar) after
verifying the `.sha256`.

THE WORKFLOW. A dist matrix over the two hosts wolf's RELEASE tier
serves (linux x86-64, macOS aarch64); windows x86-64 and linux
aarch64 are named refusals until the compiler targets them, in the release notes and
in `lobo-dist`, which refuses to produce an archive for a host whose
binary would not run. Every leg clones the pinned siblings and builds
the pinned wolf as `ci.yml` does, and if `WOLF_CI_TOKEN` is
absent this job FAILS. ci.yml may loud-skip because local
runs remain its gate; a release job that publishes nothing while
reporting green would report a release that does not exist. The release is
a DRAFT until a `publish` job counts the assets and refuses at fewer
than two archives and two digests (#226's shape, twice-proven
upstream). Notes are cut from this file by `tools/lobo-release-notes`
(#214's mechanism: wolf's own v0.2.1 and v0.2.2 shipped empty bodies
for want of it), and `workflow_dispatch` runs the same dist and smoke
jobs from any ref, so the workflow is exercised before a tag, which
is not a lane's to press.

A BUG THE SMOKE FOUND, of a shape this repo has seen before.
`lobo-dist`'s smoke `cd`s into the unpacked archive, and
`lib-toolchain.sh` resolves the toolchain as `.wolf-bin/wolf`,
RELATIVE. From inside the archive that is a bare `No such file or
directory`. It is lobo#1's shape (a tool that names its
binary relatively cannot be used from anywhere else), and it was
caught by RUNNING the smoke rather than reasoning about it. Fixed:
`lobo-dist` absolutizes `$WOLF` and `$LUPIN` before it goes anywhere.

AND A SECOND ONE, which only the other kernel could find. The
smoke asserted the `Server:` header with `grep -qi "^Server:
lobo/$version\r*$"`. In a POSIX basic regex `\r` is a literal
`r`, so under GNU grep that pattern reads *zero or more
`r`* and never matches a real CRLF header: macOS was green, linux
was red, and the archive built and served correctly on both. The
assertion now strips the CR instead of trying to match it. Two bugs
this sprint, both in the CHECKING code rather than the server, and
both found by running the thing on a machine that was not the one it
was written on.

WHAT W7 STILL WAITS ON. lobo is the only PRIVATE
repo in the org. The learner smoke is a clean-MACHINE test today (it
downloads with the workflow token) but not yet a clean-STRANGER
test, because an unauthenticated download of a private repo's release
404s. Making lobo public is the human's decision and no lane's to
take. Nothing in the workflow changes when it flips; the smoke simply
stops needing a token.

Also: lobo carries a LICENSE at last (GPL-3.0, byte-identical
to every sibling repo in the org; it was the only one without),
`docs/GETTING-STARTED.md` is the learner path the release's own CI
executes, and CLAUDE.md's host-tool list gains GNU tar and curl.

## 2026-09-06 — the turn deletes itself (and it was worth more than the accept path)

The first sprint toward W7, and a maintenance one by contract: the
W7 charter (*someone other than us can run it*) is settled but does
not gate this work; `45820b7` and the next sprint take it. What this sprint owed was
a pin bump, a deletion, a rig-hygiene fix, and the headline table
re-run with the workaround gone. The table came back bigger than the
fix was predicted to be worth.

THE MEASUREMENT, first. `c893226` shipped an accept turn (nginx's
`accept_mutex` without a mutex) because `net_accept` parked a losing
hand in a blocking `accept(2)` after its readiness wait
(wolf-lang#242, filed by `c893226` with the number the fix was worth:
11,622 req/s with the turn against 17,347 free-for-all, a predicted
1.49x). wolf-lang#244 closed #242. `04e0840` deleted the turn and measured the
same shape on the same box in one session: the same source built
twice, once at the commit before the deletion and once after (three
hands, `ab -n 6000 -c 32`, a connection per request, three runs each):

| build | runs | median |
|---|---|---|
| with the accept turn | 13,417 · 12,866 · 12,863 | **12,866 req/s** |
| free-for-all | 25,470 · 23,663 · 21,443 | **23,663 req/s** |

1.84x. And the full table, both binaries, N=18, `ab -n 20000 -c
32`, a 1 KiB file, the pinned nginx/1.30.4 as the control:

| server | shape | with the turn | **free-for-all** | cores (turn → free) |
|---|---|---|---|---|
| lobo, 1 process | close | 13,203.76 | **13,508.27** | 0.65 → 0.69 |
| lobo, 1 process | keepalive | 10,264.27 | **9,501.84** | 0.58 → 0.58 |
| lobo, 18 hands | close | 13,557.26 | **16,120.62** | 0.84 → **3.08** |
| lobo, 18 hands | keepalive | 9,554.14 | **38,960.68** | 0.65 → **4.54** |
| nginx, 1 worker | close | 27,656.32 | 27,731.17 | 0.48 → 0.45 |
| nginx, 18 workers | keepalive | 72,960.48 | 86,432.66 | 1.95 → 2.04 |

Four readings. (1) The deletion is worth more than the accept
path. Eighteen hands on a KEEPALIVE load, which contains almost no
accepting at all, go from 9,554 to 38,961 req/s, 4.1x. The cause is
`shell.accept_wait_ms`, the turn's other half, not the thundering
herd; it capped the hand's WHOLE `net_wait` budget at the
turn boundary, so a hand serving thirty-two established connections
woke on the ROUND instead of on its own sockets. The workaround was
throttling the serving path to keep the accept path correct, and
nothing in `c893226` could see it, because with the turn there was no other
posture to compare against. (2) `worker_processes N` is N-ish at
last: cores-used 0.84 → 3.08 on close and 0.65 → 4.54 on
keepalive. (3) One process did not move: 13,204 → 13,508 close,
inside the noise, which is the control: `accept_turn` short-circuited
at `hands <= 1`, so a single-process lobo never paid for the turn.
(4) On this shape lobo now passes this box's nginx at the same
count: three hands free-for-all serve 23,663 against nginx's 19,553
at eighteen workers. The keepalive gap (38,961 against 86,433) is
real, and it is W8's.

THE DELETION, inventoried. `shell.accept_turn`,
`shell.accept_wait_ms` and `shell.accept_slice_ms` are gone: 84
lines of pure surface (three functions and their clauses) and, with
the plumbing, `src/shell/shell.lu` net −106, three items out of
`shell.wolfi`
(77 → 74; the item key sets diffed BOTH ways, exactly three removed
and three signatures re-recorded, nothing else moved), the `--hands N`
flag off the hand's argv (14 elements → 12) and out of `Cli`, the
`hands` parameter out of `serve_main` and `spawn_worker`, four guard
sites out of the serving loop, and 57 lines of turn assertions out of
`tests/shell/worker_surface.lu`. What is left in `main.lu` is one
sentence: every hand keeps both listeners in its wait set on every
pass. What replaced the tests is the DELETION asserted (an argv
carrying `--hands` takes the ordinary unknown-option road; `--inherit`,
the one internal flag that outlived it, still refuses by name when
it rides alone) plus a new gauntlet check.

THE CHECK THAT REPLACED THE TURN is `tools/lobo-prefork`'s quiet
server, and it is the one #242 would fail: three hands free-for-all,
one GET, then two seconds of SILENCE, then every hand must still
answer its OWN control endpoint and the master must still read three
serving hands with no replacement. That is how #242 was found
(two hands, one GET, one hand never spoke again) and it is asserted at
the level lobo cares about. prefork
35/35 → 38/38, and it is a gauntlet step, so linux CI runs it too.
The distribution was re-checked and SURVIVES the deletion: 90
connections over three hands, 36/29/26 on macOS and 26/34/31
on the linux runner, free-for-all, against `c893226`'s 28/32/31 through the
turn; the turn assigned slices by ordinal and the kernel does not, so
this had to be measured rather than assumed. Linux CI (9m45s) is
GREEN at the `04e0840` head: corpus 253/253, prefork 38/38 including the
quiet server (3/3 hands answering after the silence), the failover gap
1 ms.

Pins. wolf → trunk `32f66bf` dev-stamped (`0.2.5+dev.32f66bf`;
r09 had not tagged v0.2.6 at the pin step, checked: `git tag` tops
out at v0.2.5, seventeen commits behind this rev, so the either/or
takes the sha), lupin → v0.1.26 (the byte has a domain), std
→ trunk `bd12ef5` (`std.net.listen_with`/`adopt_listener`/
`wait` and `std.os.cpus`). Twenty-one commits over two trains.
Deltas classed: ONE BEHAVIORAL (#242, and lobo consumes it as a
deletion), two DIAGNOSTIC-ONLY (#243, #238; lobo's sources draw
neither), one MECHANICAL (the `.wolfi` toolchain stamp 0.2.4 → 0.2.5,
fourteen snapshots re-recorded with ZERO item motion), and zero source
motion predicted and ZERO MEASURED, the first pin bump in this
repo's history that moves no source for the pin's own sake. The
PAIRING GAP is zero for the second time (wolf@32f66bf declares lupin
0.1.26); the LANE GAP is not: lupin 0.1.26 still conforms to
`982f857` (v0.2.4), so none of wolf-lang#240's builtins exist on the reference
lane and every test that names one still declares `lanes: native` (or
native+checked). wolf-lang#146 re-probed at this pin, the ELEVENTH
measurement: still open (the `sc_muladd` dominance ICE, reproduced
here), `WOLF_MIDEND=0` stays.

wolf-std#6, answered and DECLINED. wolf-std wrapped the
acquisition half (`std.net.listen_with`, `adopt_listener`, `wait`,
and a new `std.os.cpus`) and asked whether lobo would move. It does
not, and the reason is the loop's own shape rather than inertia: the
serving loop is raw-fd end to end (one `net_wait` over a `List[int]`
holding the control listener, both http listeners and every open
connection, with the connection table as parallel lists indexed by
position), so a `Listener` would be built and immediately unwrapped
through `.fd` to enter the same set; the inherit PAIR would split
across tiers, because `os_spawn_with` is not wrapped
(std.process's `Command` question is open) and a master would spawn
through the builtin while its hand adopted through std; and every one
of the four is a pure delegate, so the move buys a spelling. The
posture is uniform and written into `wolf-toolchain.toml` where the
next lane will read it. lobo's preference on the `os_spawn_with`
shape, which wolf-std asked for, is posted on the issue.

lobo#1, the rig reaps itself. `tools/lib-rigproc.sh` is new: a
reap at START of anything a previous run left behind and a reap at
EXIT of the run's own, armed by `rig_arm` in all eighteen tools that
start a process, on `EXIT`/`INT`/`TERM` so a red step, a Ctrl-C and
the 600 s tool ceiling are all covered, the idempotency rule
applied to processes. The leak was not where you would guess:
`wolf run tests/rig/dnssrv/dnssrv.lu &` makes `$!` the DRIVER and the
listener its child, so the tools' `kill "$dnspid"` reaped wrappers and
orphaned helpers. MEASURED before the fix: three orphaned `dnssrv`
processes on this box, one 45 hours old and one from each of the
two gauntlet runs this sprint opened with: exactly one leaked per
run. After it: `rigproc: own, at exit — reaping 1 process(es)` and a
clean census; a planted orphan is met with `rigproc:
stale from an earlier run — reaping 1 process(es)` on the next tool's
first line. The marker is argv[0], never the rest of the command
line, and this repo paid for that distinction in the same hour: a
first cut matched the whole cmdline and killed the shell that had
merely TYPED `target/lobo-release` in a command. Every rig launch site
now passes an ABSOLUTE program path so the marker names THIS checkout
and can never reach another tree.

Suites. corpus 253/253 lane-runs (unchanged; the deletion
removes assertions from an existing file rather than a file), prefork
35/35 → 38/38, differential 3/3, proxy-differential 8/8,
control-differential 9/9, signal 20/20, membudget 17/17, resolver 9/9,
shell 15 probes (14 parity, 1 named delta, 0 red), and
metrics/logdiff/dryrun/confcheck/tls-interop/tls-renewal/acme green.
Gauntlet GREEN before every commit; GitHub CI (linux) read on every
push, with a live watch. The gauntlet's own last line is now
`rigproc: own, at exit — reaping 1 process(es)`, which is lobo#1's
measurement stated as a running total: one leak per run, and none
after.

One finding recorded as a negative. A single-process witness for
#242 was written, measured, and thrown away. It asserted that a take
against an emptied queue returns inside the listener's budget rather
than parking, which is true; it is also true at the OLD pin, because
one process cannot make the kernel say READY and then empty the queue
behind its own back. The park needs a real sibling. Proven by running
the candidate witness under a wolf built at `d6aeaca`: green there
too. The witness that survives is the quiet server above, which needs
three real hands and gets them.

## 2026-09-04 — many hands, FOR REAL (the cores, and the order desk on a socket)

The many-hands closing sprint, and the one where its goal (*lobo uses
all the cores, and a running lobo takes orders on every host*) stops
being a plan. `3a9462d` built the many-hands machinery and MEASURED that
the cores stayed idle, filing four issues that named why. All four
landed upstream in one wave (wolf-lang#240 for #127/#233/#234/#235, wolf-lang#236 for
#227), and this sprint is lobo consuming them, plus the mechanical
tail the pin could not be separated from, plus one new upstream
finding the shape immediately produced.

THE HEADLINE, first, because it is the charter's evidence
(docs/WORKERS.md, `tools/lobo-prefork-bench`, this box: macOS 15
arm64, 18 cpus, N=18, `ab -n 20000 -c 32`, a 1 KiB file, the pinned
nginx/1.30.4 beside it, `3a9462d`'s column last):

| server | shape | req/s | cores | `3a9462d` req/s |
|---|---|---|---|---|
| lobo, 1 process | close | **11,277.81** | 0.69 | 37.37 |
| lobo, 1 process | keepalive | **10,324.18** | 0.67 | 576.21 |
| lobo, 18 hands | close | **12,329.98** | 0.84 | 69.60 |
| lobo, 18 hands | keepalive | **9,934.98** | 0.68 | 1,117.68 |
| nginx, 1 worker | close | 23,488.10 | 0.47 | 38,123.20 |
| nginx, 18 workers | keepalive | 83,831.08 | 2.18 | 111,383.38 |

Three readings. (1) The reactor gate is gone and it was the whole
story: one lobo process went 37 → 11,278 req/s on the
connection-per-request shape, about 300x, from `net_wait` alone.
`3a9462d`'s loop blocked 25 ms in the control accept, 25 in the listener's
and 12 per open connection every pass, so it got roughly one accept
per 62 ms. lobo at one process is now within 2x of nginx at one
worker on that shape, a sentence this repo has never written.
(2) The kernel distributes: 90 connections over three hands as
28/32/31, every hand `serving` on ONE socket, `accepted=` on every
status row. (3) And N is still not N×, 12,330 against 11,278,
because of the accept turn below, whose cost was measured directly
(11,622 with the turn against 17,347 free-for-all, three hands).

Pins. wolf → trunk `d6aeaca` dev-stamped (`0.2.4+dev.d6aeaca`;
r08 had not tagged v0.2.5 at the pin step, checked: `git tag` tops
out at v0.2.4, so the either/or takes the sha), lupin → v0.1.25
(the byte arrives), std → trunk `c0f75e8` (with
`std.net.unix`). Sixty-three commits across three trains. Deltas
classed: one MECHANICAL-WITH-SOURCE-MOTION, one mechanical-only, five
ADDITIVE surfaces consumed on purpose, zero refused-by-name. The
source motion is wolf-lang#236's #231, where the eight byte producers answer
`List[byte]` now, and `3a9462d`'s prediction that lobo would stay on
`List[int]` expires with it: 306 E0401s at the first build over 21
files, closed over 51 `.lu` files (381 `List[int]` declarations become
`List[byte]`, 201 reads widen with `b as int`, 221 writes narrow with
`x as byte`; `byte as char` is E0805 and bridges through `int`), and
47 `.wolfi` signatures re-record with ZERO item motion in any of the
fourteen. The int lists that are NOT bytes stayed int, one by one: OID
arcs, PEM block lengths, the resolver's expiry and fd tables,
sslcert's `der_at`/`der_n`/`leaf_n`, acmeca's index tables. The
mechanical-only delta is the toolchain stamp, 0.2.3 → 0.2.4. The pin
and the tail are ONE commit because neither compiles without the
other, and the `.wolfi` re-record rides the next one alone (the
repo's interface law forbids mixing); the gauntlet is green across the
pair. #146 re-probed a TENTH time: still the sc_muladd dominance ICE,
`WOLF_MIDEND=0` stays. A LANE GAP is named in the pin file: lupin
0.1.25 predates wolf-lang#240, so none of the five new builtins exist there and
every test that names one declares `lanes: native checked`.

Distribution: two shapes, both measured, one shipped.
`net_listen_with(addr, reuse_port, backlog)` (#234) is refused,
and the witness says why rather than the page: `tests/serve/
reuse_port_posture.lu` builds a live three-member group, dials it
thirty times and prints which member the kernel woke, `0/0/30`, every
SYN to the newest bound socket on macOS, so a prefork built that way
is `3a9462d`'s posture with a different cause (on linux it would work, and
a server that picks its architecture per host is a server with two
architectures). What ships is inheritance (#235): the master binds
the http and TLS listeners and never accepts on them, `os_spawn_with`
hands them to every child as descriptors 3 and 4 in the config's own
order, and a hand adopts by POSITION; the numbering is the contract,
so the argv carries a count (`--inherit K`) and never a descriptor.
Replacements inherit the same socket, which is why the master holds it
for life, and why a `kill -9` no longer needs `3a9462d`'s 78 ms failover:
the survivors are already accepting.

THE NEW FINDING, and it is the front gate now: wolf-lang#242.
`net_accept` awaits readiness with the socket's deadline and then runs
a blocking `accept(2)`. With N hands on one listener a single
connection wakes all N; one wins and the losers park in the syscall
until the next connection arrives, a hand alive at 0.0% CPU
answering no control verb and running no timer, which its master then
reaps and replaces. Found with two hands and ONE GET, isolated three
ways (the non-blocking ask does not park, the blocking one does, and
removing the connection handles from the wait set does not help).
Invisible under load, fatal on a quiet server. lobo's answer is
nginx's `accept_mutex` without a mutex: hands take 10 ms turns off
the wall clock, so exactly one hand has the listener in its wait set
at any instant and there is no race to lose. Two halves make it a
mechanism: the wait is CAPPED at the turn
boundary (without it a hand blocks 25 ms through its own 10 ms slice:
2,725 → 11,622 req/s when that landed) and a turn DRAINS up to 64
accepts, each after the first guarded by a zero-deadline `net_wait`.
It retires the day #242 lands: one pure function, its twin, and the
`--hands` flag come out.

Readiness (#127), and a correction to its number. One
`net_wait` over the control listener, both http listeners and every
open connection replaces the deadline `3a9462d` armed on each; a connection
is STEPPED only when the wait names it. The floor is the SIGNAL
poll's: signals have no readiness handle, so
while reception is armed the wait cannot outlast a `kill -HUP`'s
latency, 25 ms, which is BETTER than `3a9462d`, where one pass was three
stacked accepts. Idle cost was measured, the same binary built twice
with only the wait swapped, 120 s idle holding one keepalive
connection: 0.32 s of cpu the `3a9462d` way against 0.26 s, about 19%
and not upstream's 37x. lobo's idle loop was never busy; it was asleep
in a timer. What the deadline cost was WAKE LATENCY, and that is the
whole of the 300x. Quoting someone else's 37x here would have been
quoting someone else's workload.

Cores (#233). `worker_processes auto` reads `os_cpus()`, and the
number is SCHEDULABLE cores, quota- and affinity-aware, so a two-cpu
quota on a sixty-four-core host answers 2 where `3a9462d`'s `/proc/cpuinfo`
row count answered 64 and started sixty-two hands that would never get
a core. The `io` row is not swallowed into a default. `shell.cpu_count`
and its pure twin RETIRE (they could not live there: shell is on the
lupin lane and lupin predates wolf-lang#240), and `3a9462d`'s macOS notice with
them.

The order desk on a socket (#227), `e1c9d31`'s filing and `3a9462d`'s
deferral. `control unix:<path>` (nginx's spelling) is now the
RECOMMENDED form, because file permissions are the boundary a loopback
port cannot be: every local user on a host can dial 127.0.0.1, which
is why `e1c9d31` grew the token arm. Under `worker_processes
N` each hand gets the sibling `<path>.wN`, so a HAND's order desk is
a uid boundary too, closing `3a9462d`'s residue. Every row is named
rather than swallowed: `unsupported` refuses at startup under that
name (the
distinction #227 was filed to get), `exists` refuses without
clobbering a path lobo did not bind, and a path too long for
`sun_path` says so with the ~100-byte limit spelled out, measured
with a 126-byte scratch path, which is what a real prefix looks like.
`net_close` unlinks; a hand's socket is the MASTER's to remove before
a replacement, because the process that BOUND a path owns it. lobo
calls the builtins directly and says so: std wraps neither
`listen_with` nor `adopt_listener` (wolf-std#6 stands).

Also. The master probes each hand at most every 200 ms; its probe
is a fresh connection every time, and at 25 ms that is ephemeral-port
pressure the master makes for itself; three transient failures reaped
a HEALTHY hand in an e2e run before the interval existed. `accepted=`
joins a hand's stanza head and the master's row (appended, nothing
renamed) because with one shared socket the only way to SEE
distribution is to ask each hand what it took. `/metrics` now lands on
a random hand, and the aggregation decision `3a9462d` routed is re-routed
with the numbers that decide it: a `worker` label would multiply a
61-series exposition by N (1,098 series for one server on this box)
against the cardinality fence, while the master already folds two
facts on the control path and could fold the rest.

Witnesses. corpus 249 → 253 lane-runs
(`reuse_port_posture.lu` and `control_unix_e2e.lu` are new, native +
checked); `tools/lobo-prefork` 35/35 with the distribution counts
printed; every other suite count identical (differential 3/3, proxy
8/8, control 9/9, logdiff 4/4, signal 20/20, membudget 17/17,
resolver 9/9).

## 2026-09-03 — many hands (prefork workers, D7 kept)

The many-hands work's second sprint, the first half of its goal: *lobo uses
all the cores*. It ships the MACHINERY of nginx's `worker_processes`
(a master, N hands through `os.process`, supervision, fan-out, a
row per hand, a field per line) and it ships the MEASUREMENT that
says the cores are not used yet, with the two upstream filings that
name why.

Pins advance first, gauntlet green at the trio before a line changed
(suite counts IDENTICAL: corpus 238/238, differential 3/3, proxy 8/8,
control 9/9, logdiff 4/4, signal 20/20, membudget 17/17, resolver
9/9): wolf → trunk `31170d1` dev-stamped (`0.2.3+dev.31170d1`;
r07 had not tagged v0.2.4 at the pin step, so the either/or takes the
sha), lupin → v0.1.24 (the byte in the mirror, one release
ahead of wolf's declared 0.1.23 pairing, forward-only), std →
trunk `f016303` (the byte tier is bytes, refused with
numbers; upstream's binary pin == data pin == 31170d1, so the
compiler pins agree exactly for the first time). Deltas classed:
one BEHAVIORAL, zero mechanical, zero refused-by-name. The
behavioral one is #224's: the checked machine now arms a deadline on
a reset socket, so the rig residue deferred since `c2b9655`
(`region_measured.lu`'s swallow, `budget_cap.lu`'s drive order)
comes out. Retiring the swallow went red 1 in ~17 native runs and
taught the lesson: the rig closed the accepted socket over UNREAD
request bytes (an RST close), and the client's read raced the
reset; it now drains the request first (a FIN close on every host)
and reads its reply through `?` on both lanes. [type.byte] is zero
motion, measured (lobo's byte paths stay `List[int]` until std lands
the producers, wolf-lang#231's numbers); no `.wolfi` moved for the
bump (the stamp reads the version, 0.2.3, not the dev suffix); the
`checked-refuses:` rows are UNTOUCHED (they name C1, not #224).
#146 re-probed a NINTH time: still the sc_muladd dominance ICE,
`WOLF_MIDEND=0` stays.

The measurement first, because it is the charter's evidence
(docs/WORKERS.md, `tools/lobo-prefork-bench`, this box: macOS 15
arm64, 18 cpus, N = 18, `ab -n 4000 -c 32`, a 1 KiB file, the pinned
nginx/1.30.4 beside lobo).

| server | shape | req/s | cpu s | wall s | cores used |
|---|---|---|---|---|---|
| lobo worker_processes 1 | close | 37.37 | 1.11 | 107.38 | 0.01 |
| lobo worker_processes 1 | keepalive | 576.21 | 0.35 | 7.18 | 0.05 |
| lobo worker_processes 18 | close | 69.60 | 11.90 | 57.77 | 0.21 |
| lobo worker_processes 18 | keepalive | 1117.68 | 1.06 | 3.82 | 0.28 |
| nginx worker_processes 1 | close | 38123.20 | 0.07 | 0.36 | 0.19 |
| nginx worker_processes 1 | keepalive | 73607.89 | 0.05 | 0.31 | 0.16 |
| nginx worker_processes 18 | close | 24158.09 | 0.80 | 0.47 | 1.70 |
| nginx worker_processes 18 | keepalive | 111383.38 | 0.28 | 0.34 | 0.82 |

Read the lobo rows twice. Cores used: 0.01 at one hand, 0.21 at
eighteen, so lobo is not CPU-bound at all. The serving loop is
DEADLINE-bound: each idle pass blocks 25 ms in the control
listener's accept and 12 ms per open connection's read step (the
`327130e` shape every hand inherits), so a connection-per-request load
gets about one accept per pass. And the 1.9x from 1 to 18 hands is
NOT a second core: exactly one hand holds the listener at N=18
(`lsof` shows one LISTEN socket; one row says `serving`), because the
master's per-pass CONNECT probe lands on the serving hand's control
listener and wakes its accept, removing the 25 ms idle stall, which
doubles that one hand's pass rate. The other 0.20 cores are seventeen
standbys retrying a bind and answering probes. nginx at 1 worker
does 1000x the close-shape rate on 0.19 cores; at 18 it spends 1.70
cores because the kernel spreads the accepts.

lobo at 18 hands serves what lobo at 1 hand serves, on one core,
because the kernel is distributing nothing: the runtime binds
`std::net::TcpListener` with `SO_REUSEADDR` only (a second process's
bind of the same port is `io`, measured with a self-spawned child),
every runtime socket is CLOEXEC and `os_spawn` passes only stdio (a
spawned child's descriptor table holds ZERO TCP sockets, measured
with `lsof`), and `std.net.Listener` is a table index with nothing to
adopt. Filed wolf-lang#234 (SO_REUSEPORT / a listener option),
wolf-lang#235 (descriptor inheritance and adoption, the pair
`upgrade` needs too) and wolf-std#6 (the std half). nginx at the
same N scales because its workers share the inherited socket. The
number the bench ALSO produced, and routes: lobo is not CPU-bound,
0.01 of a core at one hand, because a spawn-free loop with no
readiness surface time-slices with deadlines (25 ms in the control
accept, 12 ms per connection step, every idle pass), so the
connection-per-request rate sits near one accept per pass; the 1.9x
at 18 hands is that stall removed by the master's own probe waking
the serving hand's accept, not a second core. wolf-lang#127 (the
reactor) gets the table as its customer report; the stall itself is
a maintenance row in the closeout, not `3a9462d`'s.

The machinery, shipped. `worker_processes N | auto` carries with
nginx's grammar and nginx's `-t` diagnostic (probed); `auto` reads
`/proc/cpuinfo` on linux and is 1 with a notice on macOS (no cpu
query; wolf-lang#233); `0` serves as 1, a named delta. With
N >= 2 the process that ran `lobo serve` is a MASTER: it owns the
pid file and the config's `control` endpoint, binds no http listener,
starts N hands (`os_exe()` + `os_spawn`: this executable, `serve`,
the same prefix and config, `--worker i --worker-control <ep>`; no
secret crosses the argv, and a hand reads the `token <file>` itself), and
supervises them over their endpoints with a CONNECT probe (never a
round trip: `os_wait` blocks and there is no `try_wait`, so a hand's
socket is the liveness surface; a busy hand still answers from its
backlog). Three silent passes after a 3 s grace is gone: `os_kill`,
`os_wait`, `worker-exited worker=N reason=… code=…`, a fresh hand in
the slot, `worker-started … restarts=R`. Accept distribution at
this pin is the shape the measurement forces: every hand
RETRIES its bind each pass; the first to win serves, the others
stand by and take the listener the moment its holder dies.
`tools/lobo-prefork` kills the serving hand with a real `kill -9`
and measures the window: 78 ms (minus the clock driver's own 223
ms; a `wolf run` compiles per call, and the first reading of 718 ms
was the driver's, not the server's). The day #234 lands every hand's
bind succeeds and the same loop distributes accepts, no lobo change.

The verbs fan out (docs/CONTROL.md): `reload` is parsed by the
master first (D2 holds: a rejected config reaches no hand) and rolled
through the hands one at a time, each swapping and DRAINING in place,
the `cbf52e7` drain per process, watchable on that hand's own stanza;
`quit`/`stop`/`reopen` fan out; replies keep `e1c9d31`'s prefixes and gain
`workers=K/N`. Rolling PROCESS replacement is a named delta: lobo
cannot hand a socket to a new process (#235), so a spawn-new-retire-
old reload would refuse connections in the gap, and row 2 of the
control differential (zero refusals) is a row lobo keeps. The hands
are long-lived. A SIGKILLed master orphans its hands (no channel, a
named delta; `kill -TERM` is the orderly path, TERMINATE is `stop`
and `stop` fans out first).

A row per hand (docs/DRAIN.md, docs/WORKERS.md): `lobo status`
answers the master's head (`live-region-bytes` SUMMED over the
hands), `workers: N`, and `worker i: serving|standby|unreachable
control=… generation=… live=… events=… live-region-bytes=…
budget-503s=… restarts=…` folded from each hand's own stanza (a hand
prints `worker: N` / `listening: true|false` under its head); JSON
schema 1 stays, additive (`workers_configured`, an empty
`generations`, a `workers` array). The meter and the cap are per
hand (docs/BUDGET.md): the witness refuses a 24 KiB file under
`memory_budget 4k` on the serving hand, whose row reads
`budget-503s=1` beside siblings at 0. `/metrics` is one hand's
numbers and says which (`lobo_worker_id`, a new gauge; the
aggregation question is routed to the pin that carries #234).

A field per line (docs/LOGGING.md, docs/REPLAY.md): a hand ends
every line it emits in ` worker=N`, after `seq` on a vocabulary
event and at the end of a prose notice, appended, nothing renamed
(the `e1c9d31` line is a PREFIX of the `3a9462d` line, asserted); the master's
lines and a single-process lobo's carry none, byte for byte. Two
events join the frozen vocabulary (`worker-started`,
`worker-exited`; nine → eleven). REPLAY.md's multi-process
boundary: `seq` is per PROCESS, so a merged log is N+1 total orders
separable by the stamp and orderable across each other only by the
wall clock; the completeness anchor is per stream (a hand's row
carries ITS `events`); the fan-out's order is reconstructible from
the master's stream alone.

The either/or on #227: the ELSE arm. wolf-lang#236 had not merged at Act-2
start (01:12 EDT: the issue OPEN, the worktree at 31170d1 with three
uncommitted corpus edits, no PR). Named-gate deferred to `c893226`, with
what lands then written down (the `unix:` address form, the token
arm demoted to windows, the hands' endpoints as unix sockets under
the prefix).

Windows: claimed, not measured; there is no lane. `os_spawn` runs there
and the runtime's sockets are non-inheritable there too, so the
posture would be the standby posture; stated as such in
docs/WORKERS.md.

Findings filed. wolf-lang#233 (no cpu-count query, so
`worker_processes auto` cannot ask the host), wolf-lang#234 (no
SO_REUSEPORT and no listener option, so N processes cannot accept on
one port), wolf-lang#235 (a spawned child inherits no listening
socket and std.net adopts no descriptor; the shared-listener shape
and `upgrade` both need the pair), wolf-std#6 (`listen_with` /
`adopt_listener` at the std tier). #146 probed a ninth time.

Corpus 238 → 249 lane-runs (`worker_processes.lu` ×3,
`worker_surface.lu` ×3, `prefork_e2e.lu` ×2, `nowms.lu` ×3); a new
gauntlet step, `tools/lobo-prefork` (32/32); `tools/lobo-prefork-
bench` (not gated; the table above); metrics registry +1 series
(`lobo_worker_id`). Branch `3a9462d`, unmerged.

## 2026-09-02 — the server takes orders (and pays four small debts)

The "many hands" work opens (its goal: *lobo uses all the cores, and a
running lobo takes orders on every host*). This sprint is the second
half of that sentence.

Pins advance first, gauntlet green at the trio before a line changed
(suite counts IDENTICAL: corpus 233/233, differential 3/3, proxy 8/8,
signal 15/15, membudget 15/15, shell 13, confcheck 8): wolf → the
v0.2.3 TAG (`3befc3e`), and with it the bare stamp at last,
`wolf 0.2.3 (wolfgang, pin 3befc3e)`, built at the tag with
`WOLF_COMMIT=3befc3e WOLF_RELEASE=v0.2.3` so the release rule
grants it. lupin holds at v0.1.23 and std at trunk 35f69ef,
which closes the pairing gap to zero for the first time in this
repo's history: wolf@3befc3e declares lupin 0.1.23 as its pairing and
that is exactly the release staged beside it. v0.2.2..v0.2.3 is six
commits and `c2b9655` already pinned five of them, so the delta lobo takes
is r06's release train only: #212 (dist writes one archive per
target), #214 (release notes cut from the CHANGELOG), #215 (nine
literal productions, anchors held 411), #225 (filed upstream), none
of which lobo's sources reach. Deltas classed: zero behavioral, one
mechanical, zero refused-by-name. The mechanical one is the
release commit's own: every `.wolfi` header embeds the toolchain
version by design, so all fourteen snapshots re-record `toolchain
0.2.2` → `0.2.3` and their export/pkg hashes and std dep-hashes
re-derive under the new driver, with zero item motion (verified:
not one `[n]` line moved in the diff). #146 re-probed an EIGHTH
time, still open, `WOLF_MIDEND=0` stays.

The control endpoint takes orders. `327130e` built a loopback reload
pipe and left a question; the many-hands work asks it properly. The `control`
directive now names an endpoint a running lobo answers the whole verb
set on (`reload`, `quit`, `stop`, `reopen`, `status`, `upgrade`,
`ping`) and `lobo control <verb>` is its CLI door, so `lobo -s` can
keep nginx's four words (the parity `tools/lobo-shell`
probes against the oracle). A rejected reload, an unknown verb, an
`unauthorized` answer and `upgrade`'s named refusal are all exit 1,
so `lobo -s reload && deploy` cannot run on a reload that did not
happen, a gap the new differential found and closed.

`upgrade` exists before it works: it is the ONE verb
the endpoint reaches that no signal does. On unix UPGRADE's bit is
lobo's own poll probe (an outside `SIGUSR2` is indistinguishable from
it, the `cd8f865` residue); on windows `RELOAD`/`UPGRADE` have no analog
at all. Dispatching it so it can say "when it lands it lands HERE" is
what makes the endpoint the place the binary swap will go.

The listener, per host: loopback TCP everywhere, measured rather than
assumed. wolf has no unix-domain socket at the v0.2.3 pin. Every
spelling answers a bare `io` (`/tmp/x.sock`, `unix:/tmp/x.sock`,
`unix:///tmp/x.sock`) while `127.0.0.1:0` binds; the runtime's
`net.rs` is `TcpListener`/`TcpStream` and `spec/11-os.md` has no
clause. Filed as wolf-lang#227. That is why lobo cannot have the
filesystem-permissioned socket haproxy, systemd and nginx-plus use,
and why the second auth arm exists at all: loopback is not a uid
boundary.

Auth: loopback always, an optional shared secret beside it.
`control <addr> token <file>` arms a secret; the wire line becomes
`<secret> <verb>` and anything else is answered `unauthorized`,
dispatches nothing and changes nothing (the e2e witness proves the
generation did not move). Three decisions, each named rather than
implied: lobo reads the token file and never writes one, because std
has no file-permission surface at this pin (wolf-std#5), so a token
lobo generated would land at the umask's mode and could be
world-readable; a config naming a token file lobo cannot
read refuses at startup, because an endpoint whose auth silently
does nothing is the failure mode that matters; and `ping` is
exempt, because it is the liveness probe `-s` and the stale-pid
check use, and gating it would let a rotated token make a live master
look dead and have the next start replace a running server's pid file.

A verb and a signal are one code path, asserted as a diff. Both
triggers reach one dispatch and one emission site, so `f283537`'s
vocabulary gains no event and no new key: `signal-received` grows a
trailing `source` (`signal`|`control`), appended, nothing renamed,
every earlier prefix pin still matching. `tools/lobo-signal` now
reloads one server twice, once by verb and once by `kill -HUP`,
extracts both five-line event blocks, normalizes the generation
numbers, seq stamps, content hash and age, and requires exactly one
differing line; then it normalizes `source` too and requires the
blocks to be byte-identical. 15/15 → 20/20. The verbs with no
signal twin emit nothing, which is what keeps `sig`'s value set
frozen at `reload|terminate|quit`.

The nginx differential grows an operation half
(`tools/lobo-control-differential`, a gauntlet step; 9/9). Four rows
CARRY: config re-read, listener survival (20 connects each after the
reload, zero refusals), an already-open connection never served the
NEW config, and a bad config refused with the old one still serving
AND a non-zero exit on both. Four deltas are NAMED and measured
rather than hidden: D1 transport (`kill(pid, SIGHUP)` with the
kernel authorizing vs a loopback endpoint with a token), D2 who
parses (nginx's CLIENT parses and exits 1 before the master ever
hears; lobo's MASTER parses and answers the verdict plus the
generation that kept serving), D3 narration (0 drain events in
nginx's error log against 6 in lobo's), and D4 idle keepalive at
reload (nginx's old worker closes them once it finishes shutting
down; lobo's draining generation holds them until they close or
`worker_shutdown_timeout` bites, so lobo is the more forgiving and an
nginx-written client keeps working while a lobo-written one may not
survive nginx). docs/CONTROL.md is the page.

`c2b9655`'s windows sentence flips to a measured rule on every host.
`lobo -s reload` against a config with no `control` directive now
refuses, naming the directive: "a running lobo is reached ONLY over
its control endpoint at this pin (there is no arbitrary-pid signal
send — wolf-lang#126)", instead of dialling the http port. The second
half of the windows promise is therefore true everywhere, for the same
reason, and it is probed on linux and macOS. What stays CLAIMED is
the windows half itself (the console-handler mapping); lobo's CI is
still linux and a windows lane is still an open decision.

The cap envelope resolved: the envelope follows the growth law. `c2b9655` measured
`charge(N) = 16 × pow2ceil(N) − 16` and found a BAND in which the
runtime refused a body the meter had ADMITTED: 33,000 bytes under
`memory_budget 40k` charged 1,048,560 against a flat-16× cap of
655,360 and died at the join. That made the cap a SECOND METER with
arithmetic no config states. The envelope is now `16 × pow2ceil(
memory_budget)`, which makes it a backstop: for any body the
meter admits, `N ≤ budget` so `pow2ceil(N) ≤ pow2ceil(budget)` and
the charge is strictly under the cap; the stream path's one 64 KiB
chunk (1,048,560) sits under it because admitting a streamed body
needs `budget ≥ 65,536` and therefore a cap ≥ 2,097,152.
`tests/serve/budget_cap.lu` ASSERTS that over every budget from 1
byte past the stream threshold, and `tools/lobo-membudget` MEASURES
the closure: the same file, the same config, 200 in full at
`mem-rt-hw=1048560` under a cap of 1,048,576, a sixteen-unit margin,
with no `site=region` event anywhere in the run, while a
50,000-byte file beside it is still refused by the meter at
`site=file`. 15/15 → 17/17. The operator rule collapses to one
sentence ("set `memory_budget` to the bytes you are willing to
admit"); `c2b9655`'s power-of-two footnote is retired. The `site=region`
mapping keeps its witness where a config can no longer reach it:
the join, driven directly.

The other two debts. wolf-lang#224 (the checked machine
killing a connected peer's handle after lobo's serve sequence): wolf-lang#229
had NOT merged at either gauntlet (the branch exists locally with
one commit, on `[type.byte]` spec work, and the issue is open) so
the either/or's ELSE arm was taken: nothing adopted, the
`checked-refuses:` rows left standing, noted here and in the
closeout. wolf-std#4 (a resolver surface in std.net): open, std
has not landed one, the ask stands unchanged.

Findings filed this sprint. wolf-lang#227 (no unix-domain socket
surface; every unix spelling answers a bare `io`) and wolf-std#5 (no
file-permission surface, so a program cannot create a secret that is
not world-readable). Both shaped the design rather than being worked
around, and both are named in docs/CONTROL.md where the design
touches them.

The linux CI earned its keep. The first push of the differential
was green on macOS and RED on the linux runner: the keepalive probe
read `pre=` empty on the lobo side only. The cause is lobo's own
write shape: it writes the head and the body with separate calls, so
Linux delivered them in two segments and one `net_read` yielded
headers with no body, while macOS coalesced them and hid it. The rig
driver now reads until the body carries a newline (bounded), and an
empty `pre` is reported as a HARNESS fault rather than a server
mismatch, so the next occurrence names itself.

Corpus 233 → 238 lane-runs (`control_verbs.lu` on three lanes,
`reloadhold.lu` on two); the gauntlet gains one step.

## 2026-09-02 — the cap lands (and the signal arrives)

The budget is structural on BOTH halves: the meter admits, the
runtime's own region cap enforces, and the day the two disagree is
measured.

Pins advance first, gauntlet green at the trio before a line changed
(suite counts IDENTICAL: corpus 228/228, differential 3/3, proxy
8/8, signal 15/15, membudget 5/5, resolver 9/9): wolf → trunk
5f99b9f (the wolf-lang#221 merge; r06 had not tagged v0.2.3 at the pin
step, so the dev stamp `0.2.2+dev.5f99b9f`, built with
`WOLF_COMMIT=5f99b9f`, no release stamp; ci.yml's tag probe finds
none and stays `+dev`), lupin → v0.1.23, wolf-std →
trunk 35f69ef (std's own machine pin is the same 0.1.23,
the first bump at which the two repos' interpreter pins agree).
Deltas classed: the interface snapshots did not move at all (zero
re-record, the cap branch's own `interface(...)` commit rides the
merge); #146 re-probed a SEVENTH time, the same `sc_muladd`
dominance ICE, `WOLF_MIDEND=0` stays; membudget's "round B
retained" 11,072 KB (macOS) vs 12,444 KB (linux CI) is host, not
pin, both under the #191 named gate. One rig delta at the bump,
classed host-not-pin and fixed in the witness: macOS's page
compressor (holding ~40 GB on the rig that day) shrank the server's
RSS between two `ps(1)` samples so round A read 6,976 / 7,792 KB
against a 10.6 MB steady reading (2 of 9 quiet runs; 0 of 15 at the
previous pin) and the differential blamed round B. A tripped
differential is now re-driven once, both pairs printed, and only a
second trip is red (a leak trips every drive; a compressed sample
does not).

The cap lands. wolf-lang#219 closed at wolf-lang#221: the LLVM emitter
takes a mangled symbol's address across partitions, so the proc
`src/budget` spawns from a non-entry module links under
`WOLF_MIDEND=0 --release`, the shape the release tier refused
earlier. The cap branch is merged at the new pin, no
conflicts, the interface snapshots already true. Per lane, stated
(docs/BUDGET.md's table): native runs it (`budget_cap.lu`'s
four relations, `budget_cap_e2e.lu`'s real server, `cap_shape.lu`);
release runs it, and the gauntlet's tiers step links
`@budget.run_small.task0.entry` while every release-binary witness
runs that binary; checked (`wolf conform-run --checked`, the
UB machine) refuses by name, `unsupported` at `mem` with
`x-unsupported-construct: "structured concurrency in checked
execution (C1 deferred)"`, and `tools/lobo-corpus` gains a
`//! checked-refuses: <construct>` directive that ASSERTS that
record as a lane-run (a refusal by the wrong name, a run, or a
crash is red; declaring both `checked` and `checked-refuses` is a
header error), never a blanket skip; every witness whose refusal
fires before the proc keeps its checked lane, and the one budgeted
200 that lived in `budget_refusals.lu` moved to `budget_cap.lu`;
lupin runs the shape (`cap_shape.lu`) and cannot run the serve
suite (no fs, the suite's posture since `874a1f6`).

The breach, end to end through a real socket. The earlier sprint could only
drive the join directly, on a theorem that the cap cannot fire on a
meter-admitted request ("the small path charges ≈ 8N + 352", one
measurement, extrapolated). The end-to-end witness this sprint was
asked for falsified it: the ledger's growth law is `charge(N) =
16 × pow2ceil(N) − 16` (1,024 → 16,368; 1,025 → 32,752; 4,097 →
131,056; 40,000 → 1,048,560, because the buffer doubles and the
ledger keeps every abandoned buffer), so #203's 16× holds exactly AT
a power of two and reaches 32× just past one, and a budgeted small
body is refused by the runtime whenever
`memory_budget < pow2ceil(body)` though the meter admitted it.
`tools/lobo-membudget` now runs a
second server under `memory_budget 40k` on the release binary:
rounds A'/B' RE-BASELINED through the capped proc (A' 10,800 KB, B'
11,696 KB, difference 896 KB, 29 KB/req, the same two gates as
A/B, which read 448 KB and 27 KB/req uncapped in the same run), then
a 33,000-byte
file → `503 Service Temporarily Unavailable`, `Connection: close`,
the event `budget-exceeded gen=1 site=region budget=40960
would=40961 cap=655360`, the 32,768-byte file beside it (a power of
two) 200 in full through the proc, fifty keepalive requests after
the breach (the proc died, the server lived), `budget-503s=1` and
`mem-rt-hw=524272` in `lobo status`. 15/15. The band is written into
BUDGET.md with the operator rule (round the budget up to the power
of two above the largest small file, or 64k+; the stream path is
outside the band by construction), the directive table, and ledger
row for the cap envelope: it is LEFT at #203's 16× rather than
widened to the growth law, because `16 × pow2ceil(budget)`
makes the region site unreachable from any config again; what the
cap is FOR is the campaign closeout's decision, and every refusal in
the band is named meanwhile. BUDGET.md's "which half is
structural" flips to both; the `206f5ab` deferral row (the cap
half) closes dated, so does the #219 row.

The signal arrives (windows). wolf-lang#218 landed `[os.signal.platform]`'s
windows row in the pin: CTRL_C/CTRL_CLOSE → terminate, CTRL_BREAK →
quit, RELOAD/UPGRADE with no windows analog. lobo's promise is one
sentence in docs/DRAIN.md: on windows, `lobo -s reload` reaches a
running lobo over its `control` endpoint or not at all: there is
no signal that reloads it, and a config without a `control`
directive cannot be reloaded without a restart; `upgrade` (unclaimed
everywhere at this pin) will be a control-channel verb and the only
trigger for it there. The seam falls out small: `-s` always sent
over the channel (no getpid surface, the `cd8f865` residue), so nothing
in the dispatch moves; the startup notice now names the MEANINGS
and both platform maps in one line (the listen SUCCEEDS on windows,
so its answer cannot tell the operator what will arrive, and the
language has no platform query). Measured vs claimed, stated:
lobo's CI is linux-only, the windows-native tier refuses `--release`
by name, so every windows statement is CLAIMED from the
clause and wolf-lang's windows floor, and the control-channel path
is measured on linux+macOS only.

Findings filed. wolf-lang#224: on the checked lane (the UB
machine) a client socket's handle dies when the peer it dialled is
closed after lobo's serve sequence ran on that peer (`net_deadline`
→ `io`; native and lupin keep it; present at v0.2.2 too);
`region_measured.lu` had been swallowing exactly this since `e6c3920`,
`budget_cap.lu` orders its drives so the named refusal is reached
first and says why (the deferred rig residue).

Corpus 228 → 233 lane-runs (`budget_cap.lu` and `budget_cap_e2e.lu`
join (three lane-runs plus `budget_cap.lu`'s `checked-refuses`
assertion) and `cap_shape.lu` gains its own); membudget 5 → 15
checks.

## 2026-09-02 — the name resolves in time

The finally-list's last STRONG item ships: `proxy_pass http://name`
resolves without stalling the loop, and the pin names a release.

Pins advance first, gauntlet green at the trio before a line changed
(suite counts IDENTICAL: corpus 213/213, differential 3/3, proxy
8/8, membudget 5/5): wolf → the v0.2.2 TAG (8cda3aa), the bare
stamp at last, because wolf-lang#204's cap and the contained-fault rule merged BEFORE the
tag this time; lupin → v0.1.22 (the contained trap is
`fault(alloc-contract)` at the join; the two tags name each other),
wolf-std held at a62a5d4 (its trunk had not moved). #146 re-probed a
SIXTH time at the tag: the same ICE at the same site, `WOLF_MIDEND=0`
stays. The interface re-record moves every header with zero item
motion. GitHub CI's first real run on this branch refused the tag
pin as identity drift (`+dev.8cda3aa` vs the bare `0.2.2` the pin
names). The workflow now grants xtask's own `WOLF_RELEASE` stamp
when the pinned rev is a tag, and the branch is green on GitHub.

Async upstream DNS. report 11 §2 item 9, the one STRONG item
the previous campaign left unshipped, measured first: with a loopback resolver
holding its answer 800 ms, a static request on a SECOND connection
waited 805 ms behind a proxied request's name, because the dial
resolved the name synchronously on the one poll loop's thread, with
no deadline. There was no blocking call to wrap: std.net says in its
own header that `dns`/`resolve` is not a function it has, and the
runtime's `net_connect` hands a name to getaddrinfo (its
`connect_timeout` resolves first and reaches no lane). Both FILED
(wolf-std#4, wolf-lang#217), neither absorbed: lobo now
carries a DNS-over-TCP stub client (`resolver`, a leaf module: the
wire half pure over `List[int]`, the TTL cache with nginx's `valid=`
override and round-robin, a pending-query table the loop TICKS under
a 1 ms deadline like any other socket) and a PARK: serve asks which
name a request needs before it reads a byte past the head, the loop
skips that connection until the query settles, then steps it from
the top with the cache warm. After: static-ms=1, proxied 836,
cached 0 with exactly one query recorded (`tools/lobo-resolver`, a
gauntlet step; `tests/rig/dnssrv` is the resolver, in wolf). nginx's
`resolver … valid=` and `resolver_timeout` carry as directives, `-t`
answers nginx's own `invalid parameter` wording, the two parameters
lobo cannot honour refuse by name (`ipv4=off`, `status_zone=`);
LOBO-L012 names a hostname with no resolver in effect (the stall),
LOBO-L013 names the delta in lobo's favour: nginx resolves a static
`proxy_pass` name once at load and ignores `resolver` for it (trac
#1064); lobo re-resolves under the TTL. Every other delta (TCP-only,
A-only, first address, failures held 1 s, a 0-TTL held 1 s) is a
row in docs/RESOLVER.md's table; both proxy-differential confs carry
the directive so the oracle and lobo prove they parse the same line
(8/8). Two vocabulary events appended (`upstream-resolved`,
`upstream-resolve-failed`, seq-stamped), one metric family
(`lobo_upstream_resolutions_total{result}`, 22 families), the
`$upstream_addr` log variable names the resolved address.

The cap adoption, built, witnessed, and gated by codegen. wolf-lang#204's
`region r(cap: n)` and the proc-boundary fault are in the pin, and
this sprint consumed them: a budgeted request's regioned body work runs
inside a `spawn proc` under `cap: 16 × memory_budget` (the #203
ledger envelope, and the directive documents the arithmetic), and
the join maps the reason to 200 / close / 503 `site=region` /
500; `e6c3920`'s measured `region_bytes` comes back out of the proc
through a loopback self-pipe, because a proc's `normal(value)` is
unreadable at the join and a channel cannot be a proc argument on
wolfc. Green on the native tier, and the RELEASE tier refuses to
emit it: any proc spawned from a non-entry module lands its entry
shim outside its object (`func.addr of @budget.run_small.task0.entry
outside this object's subset`, #136's shape for a PROC), a 30-line
reproducer filed as wolf-lang#219 with a second finding
(`conform-run --checked` answers `unsupported@mem` with an empty
diagnostic for every proc spawn, wolf-lang's own conformance files
included, while `run --checked` runs them). A proc the release tier
cannot emit is not a proc lobo can ship, so the adoption lives whole
on a branch of its own (the flip is a merge the day #219 closes),
and trunk carries `tests/serve/cap_shape.lu` (the program a
budgeted request runs, in one module, on native and lupin) plus
BUDGET.md's theorem that at this pin the cap cannot fire on any
request the meter admits (the head site's charge puts every cap
above every ledger reading lobo's shapes produce), which is the
property the contract asked for stated as an inequality. The
membudget suite holds its marks unchanged (the trunk
binary has no proc in it).

#197's Tier-2 shapes, stated. Four, re-read against wolf-lang#204 and
posted upstream: a capture is written on the JOIN side (a killed
proc runs no writer); the reason class is a stable key (a closed
set); the record boundary is the proc argument record (the runtime copies
it at spawn: record at the proc boundary, replay the proc); and
what a proc can say back bounds what a capture can carry (a token
made inside a proc cannot leave it). docs/REPLAY.md has the text.

Corpus 213 → 228 (+13 resolver lane-runs, +2 cap shape). A new campaign opens
with this sprint.

## 2026-09-01 — the numbers speak

lobo stops guessing at its own memory and starts reporting it, and
the counters an operator pages on land in core with no recompile and
no module.

Pins advance first, gauntlet green at the trio before a line changed
(suite counts IDENTICAL to the old pin, deltas classed): wolf
e6cf24e (trunk, dev-stamped `0.2.1+dev.e6cf24e`, because the
number this sprint came for landed in wolf-lang#202 AFTER the v0.2.1 tag),
lupin v0.1.20 (`f3dc03a`'s named fallback retires; lobo, wolf-std and
the driver's own pairing line name the same interpreter for the first
time) and wolf-std a62a5d4 for the resolver. #146 re-probed at the new
pin, FIFTH measurement, ICE unchanged, `WOLF_MIDEND=0` stays; #192's
misleading W1001 is GONE (r04 fixed it). The interface re-record moves
every header and export-hash with ZERO item motion in eleven modules.

The measured half. `region_bytes(r)` / `live_region_bytes()`
([mem.region.account.1/.2]) reach lobo: `serve` reads the ledger
inside the per-response and per-chunk regions the `206f5ab` audit put
there, and the entry high-waters it per generation BESIDE `206f5ab`'s
metered figure: two numbers answering two questions, published
together and never subtracted from each other (`mem-rt-hw` and
`live-region-bytes:` in status text, `mem_rt_high_water` and
`live_region_bytes` in the JSON; additive, schema stays 1). `206f5ab` could
only argue the streaming path was O(1) in file size from RSS noise;
the runtime now states it as an EQUALITY: 128 KiB and 256 KiB stream
to the same high water, pinned in `tests/serve/region_measured.lu`.
The same measurement found what BUDGET.md now teaches: a 64 KiB chunk
charges its region 1,048,560 bytes, 16× the payload, 8× because a
byte buffer is a `List[int]` and 2× because the ledger is cumulative
by contract. Not a lobo bug, not absorbed: wolf-lang#203 filed
with the numbers, and #187 commented because the gap bears on the cap
half's units. The cap arm itself: wolf-lang#204 had not merged at Act-2 start,
so the contract's named-gate defer was taken: the meter ships
query-only, and #187 owns the adoption.

`/metrics`, in core. A new `metrics` module holds ONE registry
(name, type, label shape and help for every family) and `sample`
asserts the labels it was handed are exactly the ones declared, so a
per-URI or per-client series is not discouraged or linted but
UNWRITEABLE. `tools/lobo-metrics` (a gauntlet step) measures the
consequence on a live server: four more distinct URIs add exactly zero
series. Twenty-one families cover every landed sibling: connections,
requests by status class, a fixed 5ms..10s duration histogram, the
proxy leg, TLS handshake failures by reason, generation info as the
Prometheus info-metric idiom, `f283537`'s dropped lines, `783dda7`'s event
count, and `206f5ab`+`e6c3920`'s two memory high waters. The counters live as
plain ints in the poll loop's own frame, which is the MEASURED
hot-path answer for a spawn-free server: one mutator needs neither
shards nor atomics, an increment is one checked add, and the module
header names the day that stops being true. The endpoint is two
phase (`serve` recognises the path, `main` renders it) because
rendering per pass would leak megabytes an hour into #191's root arena
to answer a scrape a minute. `/status.json` serves `cbf52e7`'s object on
the same listener, proving its design-once note. The scrape is an
ORDINARY request: it counts itself one behind, it logs, and under a
tiny `memory_budget` it 503s (site `admin`, the fifth), which is
correct, and a rig case. `metrics on|off` is lobo-native, `-t`
validated in nginx's own flag wording, and linted twice: L010 for the
one-way door, L011 when the endpoint sits on a routable listen,
because at v0 the bind address IS the access posture, and the docs say
so in four lines. `docs/metrics.md` is generated from the registry
(`tools/lobo-metricsdoc`, a gauntlet step), so a Grafana panel and a
live scrape cannot disagree; the exposition is checked clause by
clause against the vendored Prometheus text format spec.

The row gets a name. wolf-std#3's `named`/`row_name` are adopted
at both TLS-client error sites: forty arms re-listing a twenty-one-row
vocabulary lobo does not own become two `named(...) else |Row(name)|`
handlers plus a per-site hint table keyed by the row's stable NAME.
Messages byte-identical, `timeout` still 504 (the live
`https_gateway` case runs that arm), and a future std row now reads as
a bare name instead of breaking the build.

Corpus 203 → 213. The campaign closes here, declaring W5.

## 2026-09-01 — replay the race

A scheduling bug becomes an artifact. The rig gains the seeded
half of lupin's determinism surface (pin HELD at 0.1.19; v0.1.20
is match-arms, no explore change, probed day one): the corpus
runner takes `//! explore: N` (the file's whole schedule space,
every gauntlet run, green only on agreement WITH a closed frontier;
an open one is red, tense discipline) and `LOBO_SEED` (every
lupin-lane run under a bug report's seed, failures printing the
replay command). The witness pair keeps the `cbf52e7` drain-finish
hazard alive as a specimen: `drain_finish_race.lu` decides
retirement by racing the timeout message against the closes in one
select, FIFO-clean (a laptop never sees it), with 3 distinct outcomes
across 16 schedules under explore, while `drain_finish_fixed.lu`
is the real loop's shape (retirement is a STATE check) and closes a
24-schedule frontier on one outcome, held by `explore: 64` forever.
`tools/lobo-replay` (a gauntlet step) walks the whole story every
run: the finding, the `.loborace` artifact (schema 1: seed +
decision stream + pinned bytes + lupin identity), three
byte-identical replays FROM the artifact (2× seed, 1× stream), the
fix's closed frontier. On the server side lobo is
spawn-free, so it never prints a seed. Instead every vocabulary
event now carries `seq=` (stamped at the emission seam; builders
and prefix pins untouched) and status carries `events:` (additive,
schema stays 1), making an attached log an ordered, GAP-VISIBLE
event stream with a completeness anchor. docs/REPLAY.md states the
boundary (values, real time, the membrane; no production
flight recorder, Tier 2 deferred with the asks filed). Corpus 200 → 203
(the specimen pair's lupin lanes plus the fixed twin's explore run).

## 2026-08-31 — the doors open inward

Lobo consumes its own library's TLS client. Pins advance to wolf
b80d239 (dev-stamped; no v0.2.1 tag existed at acquisition), the
lupin v0.1.19 tag, and wolf-std 26f0588 (the bump that carries
`std.x.tls.client`) with the full gauntlet green at the trio
before a line changed (corpus 195/195; #146 re-probed byte-identical,
the midend stays off). Then the last two named refusals in the config
surface retire: `proxy_pass https://` (the deferred upstream leg) dials
through the std client, with trust anchors via `proxy_ssl_trusted_
certificate` (REQUIRED: lobo has no unverified mode, nginx's
verify-off default is a named delta), SNI always, chain+hostname+
CertificateVerify before a request byte leaves, TLS failures mapped
to 502 (504 for a mid-handshake deadline) with the row named in the
error log; and the differential grows an https case where nginx and
lobo both proxy a VERIFIED fixture-cert upstream, client legs
byte-equal (8/8). https `cert_ca` (deferred until now) follows: the ACME client
dials an https directory verified against `cert_ca_root`, the
harness CA serves its whole RFC 8555 directory through lobo's own
TLS server half behind the conn seam (`--tls`), and cold issuance +
renewal run over TLS end to end. The loopback law is UNCHANGED and
forever: only the https *transport* gate retired; a non-loopback CA
is still a named -t refusal. Measured: the std client's
handshake costs ~3.6s on this rig (native tier, WOLF_MIDEND=0,
#146's residue), stated where it moves deadlines, asserted nowhere
tighter. Corpus 195 → 200.

## 2026-08-31 — the budget is real

Per-vhost memory budgets, enforced: `memory_budget <size>;` refuses a
request that would blow its budget with a 503-with-a-name (nginx's
answer is the OOM killer), deterministically per exceed-site
(head/body/body-chunked/file, fence-first at every site), observable
as the `budget-exceeded` error event and the status stanza's per-gen
`mem-hw`/`budget-503s` aggregates. The perimeter fence lands
nginx-named: `client_max_body_size` and `large_client_header_buffers`
implemented with the oracle's own invalid-value spellings. The
structure audit found lobo held ZERO region
blocks (every allocation process-lifetime): response bodies now die
in per-response regions (~290 → ~25 KB/request, the
`lobo-membudget` gauntlet witness pins bodies-O(1) differentially),
and the str half plus the region query/cap are filed as the sprint's
three upstream asks (wolf-lang#187/#191/#192; #187 owns the gated
region-cap half). docs/BUDGET.md is the model. Corpus 184 → 195.

## 2026-08-30 — logs that parse

`log_format`, `access_log` and `error_log` carry: the escape rules
probed byte-for-byte against the oracle, and the access-log
differential (identical directives, identical adversarial requests on
both servers) reads 4/4 identical modulo timestamps. `format=json` is
the typed door: RFC 8259-validated lines, numbers as numbers, the
`cbf52e7` drain vocabulary decoded. Sinks are bounded and drop-and-report
in the spawn-free loop; logrotate's reopen cycle works end to end. Three
new lints (L005 inert level, L006 native doors, L007 what a text
format loses). Corpus 166 → 184.

## 2026-08-30 — certificates without the dance

Built-in ACME: RFC 8555 HTTP-01 end to end, hot-swap issuance with no
reload, a renewal daemon, and `lobo cert status`. The certbot dance
still works: the coexistence test serves a certbot block live beside
a `cert auto` block. The fixture CA is a pebble-class RFC 8555 server
written in wolf, verifying account JWS on every POST with real
dial-backs; it caught two client bugs a vendored oracle would have
accepted. Deltas recorded: Ed25519 not ES256 (the frozen jose seam),
loopback-plain `cert_ca` only until a std TLS client exists (deferred),
key files at umask not 0600 (deferred). Corpus 158 → 166.

## 2026-08-29 — the name lands

Lobo: the code stops spelling wws over 86 files, in the
binary's own voice (banner, diagnostics, `Server: lobo/0.1.0`,
LOBO-L lint codes), with zero seam motion. Pins advance to wolf
addcd7f + the lupin 0.1.16 tag, and the first macOS three-lane
gauntlet runs 158/158, with two
rig-side deltas fixed on the way (the TLS oracle refuses LibreSSL by
name; the signal gate widens so a real SIGHUP drives the drain
off-linux). wolf-lang#146 re-probed unhealed; the midend stays off.

## 2026-08-27 — the pin pays back

Pins to wolf 53f6191 + lupin at its matching pin, zero source breakage. TLS session
keys now come from `os_random`, the OS CSPRNG, which traps instead of
degrading (#143 retires), with the interim HKDF derivation
deleted and an entropy probe at TLS bind. The three W0305 sentinel
dodges revert to the natural arm re-raise (the #44 fix). The
midend flip-back was attempted and refused: a #142-class survivor
found, filed as wolf-lang#146, `WOLF_MIDEND=0` stays.

## 2026-08-27 — the dry-run that means something

`-t --request` predicts the routing decision with a why-it-lost
trace: the real matcher grows a trace parameter (never a second
implementation), effective directives filter to the winning chain
with `-T` provenance, TLS and stat notes are opt-in, and unknowable
headers say UNRESOLVED instead of guessing. Cross-checked
against the live server: the predicted static path's bytes are the
live body, and the backend records the predicted proxy
target. Text stanzas or schema-1 JSON.

## 2026-08-27 — TLS integrates

`listen … ssl` serves HTTPS over wolf's own TLS 1.3 stack (the
wolf-std handshake, record layer and certificate rungs), OpenSSL
interop 8/8, SNI selection, and the certbot renewal-reload cycle
carries.

## 2026-08-27 — the pin catches up

Pins to wolf 64a38f3 + lupin b682bcf: a real SIGHUP drives the drain
(the signal surface landed upstream), and binary files serve over
byte paths.

## 2026-08-27 — the drain you can watch

Reload's connection draining becomes observable: per-generation live
counters on the status surface, the drain witnessed in tests, and the
serve loop reshaped into the multiplexer poll loop the later sprints
build on.

## 2026-08-27 — the shell

CLI and exit-code parity with nginx (`-t`, `-T`, `-s`, the signal
set), and control-channel reload with connection draining. The
serving campaign closes.

## 2026-08-27 — it proxies

Upstream pools, `proxy_pass`, hop-by-hop header discipline; the
two-sided differential runs 7/7 byte-equal to nginx.

## 2026-08-26 — it serves

HTTP/1.1 static serving over an RFC 9112 MUST-checklist parser, the
historical-CVE corpus v0 held to refuse-or-trap-clean, byte-equal to
nginx on the differential. W1 declared.

## 2026-08-26 — the config carries

The nginx config surface: 76 oracle probes, 87 directive table rows,
three lints firing at load, and `-T` that knows which file set every
directive. The scaffolding campaign closes.

## 2026-08-26 — the repo and the harness

Pins (wolf 87405ac / lupin e2dbd40, the `.wolf-bin` ritual), the
loopback HTTP rig written in wolf, the pinned-nginx differential with
its first byte-equal case, the gauntlet, and CI against the pins,
committed ahead of any remote.

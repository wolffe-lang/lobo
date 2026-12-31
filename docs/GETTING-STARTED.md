# Getting started

You have a `lobo-<version>-<host>` directory, unpacked from a release
archive. This page is the whole learner path: the same commands the
release's own CI runs against the same archive on a clean machine
before the release is published (`.github/workflows/release.yml`,
the learner smoke). If a line here does not do what it says, file it
as a bug in the release.

## What is in the box

```
lobo                  the server, one static binary (nothing to install)
conf/lobo.conf        the stock config: serves html/ on 127.0.0.1:8080
html/index.html       the page it serves
logs/                 where the pid file, the control socket and the logs go
BUILD                 provenance: what -v prints, the toolchain pins, the host,
                      the source commit, the timestamp every file carries
GETTING-STARTED.md    this page
README.md             what lobo is for
CHANGELOG.md          every release, newest first
docs/                 the contracts: directives.md, CONTROL.md, DRAIN.md,
                      DRYRUN.md, LOGGING.md, WORKERS.md, BUDGET.md, …
LICENSE               GPL-3.0
```

## The first five minutes

Run everything from the archive directory: the config's paths are
relative to it (`-p .` is the default prefix, as nginx's is).

```sh
./lobo -v
```

prints the version and the toolchain it was built with. The `pin` is
the wolf compiler's commit, and `BUILD` beside the binary records the
same line:

```
lobo version: lobo/0.1.10 (built with wolf 0.2.49, pin 3ef6edd)
```

`./lobo -V` adds the standard-library pin, the tier and the module
set, one fact per line, nginx's shape. A build that is not a release
says so: `lobo/0.1.10+dev`.

```sh
./lobo -t -c conf/lobo.conf
```

tests the config. nginx's `-t` checks syntax; lobo's also resolves
every `root`, `listen` and `include`, and can dry-run a request
against the routing (`-t --request 'GET http://localhost/'`;
docs/DRYRUN.md). Then:

```sh
./lobo -c conf/lobo.conf serve
```

serves in the foreground. In another shell:

```sh
curl -i http://127.0.0.1:8080/
```

answers `200`, `Server: lobo/0.1.10`, and the bytes of
`html/index.html`. Edit `conf/lobo.conf` (it is written like an `nginx.conf`; lobo carries out
only part of nginx's settings, see "Bringing an nginx configuration"
below), then:

```sh
./lobo -s reload -c conf/lobo.conf     # loads the new config; connections drain, none drop
./lobo status -c conf/lobo.conf        # the generations, the drain, the workers
./lobo -s stop -c conf/lobo.conf       # stops it
```

`-s` talks to the running server over the control endpoint the config
names (`control unix:logs/control.sock;`, a socket in a directory you
own, so file permissions are the boundary; docs/CONTROL.md), and the
server answers: a reload that did not load says so and exits 1. The
pid file holds the server's pid, as nginx's does, so `kill -HUP
"$(cat logs/lobo.pid)"` works too, and with no `control` line in the
config `-s` sends that signal itself (`status` needs the endpoint).

## Reaching the network

The stock config binds loopback on purpose. To serve a network,
change `listen 127.0.0.1:8080;` to `listen 80;` (every interface, as
nginx does), point `root` somewhere real, and run `-t` again. TLS is
`ssl_certificate`/`ssl_certificate_key` as in nginx, or
`cert auto` for built-in ACME (docs/directives.md, `cert`). Certificates that certbot writes load where they are; the
`return 301` that certbot adds for the redirect to https does not, see the
next section.

## Bringing an nginx configuration

Test it first: `./lobo -t -c your.conf`. lobo carries out only part of
nginx's settings, and it answers in one of two ways.

**It refuses to start**, and `-t` names the setting, the file and the
line, when a setting decides what a client may get and lobo does not
carry it out. Serving on without it would show what it hides. Do not only
delete the line: what it protected is then served.

| the setting | what you can do |
|---|---|
| `return 403;`, `return 404;`, `deny` | keep such files outside `root`; lobo has no rule that hides a file inside it |
| `return 301 https://...;` | lobo sends no redirect; let another server answer on port 80, or do not listen there |
| `location ~ ...`, `location ~* ...` | write a plain path, `location /api/ { ... }`, or an exact one, `location = /x { ... }` |
| `fastcgi_pass`, `uwsgi_pass` | lobo runs no PHP and speaks HTTP only; put the application's own HTTP server behind `proxy_pass`, and keep scripts outside `root` |
| a `location` inside a `location` | write both beside each other in the `server` block, each with its own `root`, `alias` or `proxy_pass` |
| `try_files` | `try_files $uri $uri/ =404;` is what lobo does and is taken; no other form is |
| `if`, `rewrite` | there is no replacement; keep nginx for that site |

**It starts and warns**, once for each setting, when the setting changes
only how something is sent: `keepalive_timeout`, `gzip`, `expires` and
others marked `planned` in docs/directives.md. Read those lines too.
`add_header` is among them: if your site relies on a header such as
`Strict-Transport-Security`, lobo does not send it.

## Which hosts

The release archives are wolf's release tier: `x86_64-unknown-linux-gnu`
and `aarch64-apple-darwin`. **Windows x86-64 and linux aarch64 have no
archive**: wolf's LLVM release tier does not serve them yet,
and lobo refuses to build one because the binary would not
run. The gap closes when the tier does.

## Building from source

`wolf-toolchain.toml` at the repository root pins the wolf, lupin and
wolf-std the release was built with, and gives the build command for
each. `tools/lobo-dist` rebuilds this archive from those pins and
refuses any other toolchain; `tools/lobo-gauntlet` is the gate every
commit passes. A binary built any other way is a different binary,
and `-v` can only name the toolchain the pin file names
(wolf-lang#247).

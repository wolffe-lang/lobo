#!/usr/bin/env python3
"""Match the pinned nginx on reuse, response headers and request boundaries.

All requests are ordinary HTTP requests to small, loopback-only fixtures. This
probe runs separately from the one-request differential. Before implementation,
the advertised-header control is predicted to print exactly:
    FAIL keepalive-advertised-header expected=timeout=7 observed=<absent>
The source of that prediction is lobo's planned (inert) keepalive_timeout row;
its 75-second default already permits reusing the connection.
"""

import argparse
import contextlib
import io
import json
import os
from pathlib import Path
import signal
import socket
import subprocess
import time


HOST = "127.0.0.1"
BODY = b"one\n"
NEW = b"new\n"
WAIT = 3.0


def require(condition, message):
    if not condition:
        raise ValueError(message)


def request(path="/one.html", version="1.1", connection=None, method="GET"):
    lines = [f"{method} {path} HTTP/{version}", f"Host: {HOST}"]
    if connection is not None:
        lines.append(f"Connection: {connection}")
    if method == "PUT":
        lines.append("Content-Length: 0")
    return ("\r\n".join(lines) + "\r\n\r\n").encode("ascii")


def read_reply(stream):
    status = stream.readline(4097)
    if not status:
        return None
    require(status.startswith((b"HTTP/1.0 ", b"HTTP/1.1 ")) and status.endswith(b"\r\n"),
            f"invalid response line {status!r}")
    code = int(status.split(b" ", 2)[1])
    headers = {}
    for _ in range(64):
        line = stream.readline(4097)
        if line == b"\r\n":
            break
        require(line.endswith(b"\r\n"), "unterminated response header")
        name, value = line[:-2].split(b":", 1)
        headers.setdefault(name.lower(), []).append(value.strip())
    else:
        raise ValueError("too many response headers")
    require(b"transfer-encoding" not in headers, "expected fixed-length fixture response")
    length = headers.get(b"content-length", [])
    require(len(length) == 1, "missing or duplicate Content-Length")
    count = int(length[0])
    require(0 <= count <= 16384, "fixture response exceeds its body bound")
    data = stream.read(count)
    require(len(data) == count, "truncated response body")
    selected = []
    for name in (b"connection", b"keep-alive"):
        values = headers.get(name, [])
        require(len(values) <= 1, f"duplicate {name!r}")
        selected.append(values[0].decode("ascii").lower() if values else "<absent>")
    return code, selected[0], selected[1], data


def response(stream, code=200, body=BODY):
    reply = read_reply(stream)
    require(reply is not None, "unexpected EOF")
    require(reply[0] == code, f"expected status {code}, got {reply[0]}")
    if body is not None:
        require(reply[3] == body, f"wrong response body: {reply[3]!r}")
    return reply


def status_line(reply):
    return reply[:3]


def terminal(sock, stream, within=0.4):
    sock.settimeout(within)
    try:
        byte = stream.read(1)
    except TimeoutError:
        return "open"
    except ConnectionResetError:
        return "reset"
    return "eof" if not byte else "extra-response"


def free_port():
    with socket.socket() as tcp:
        tcp.bind((HOST, 0))
        return tcp.getsockname()[1]


class Server:
    def __init__(self, binary, name, directory, http, site, location):
        self.binary = binary
        self.name = name
        self.directory = directory
        self.http = http
        self.site = site
        self.location = location
        self.config = directory / "test.conf"
        self.control = directory / "control.sock"
        self.port = free_port()
        (directory / "logs").mkdir(parents=True)
        for root, body in (("old", BODY), ("new", NEW)):
            dest = directory / root
            dest.mkdir(parents=True)
            (dest / "one.html").write_bytes(body)
            (dest / "two.html").write_bytes(b"two\n")
            (dest / "three.html").write_bytes(b"three\n")

    def write_config(self, root):
        if self.name == "nginx":
            master = "daemon off;\nerror_log stderr;\nevents {}\n"
        else:
            master = f"control unix:{self.control};\n"
        new_config = self.config.with_suffix(".new")
        new_config.write_text(
            f"{master}worker_processes 1;\npid {self.directory}/server.pid;\n"
            "http {\n    access_log off;\n    types { text/html html; }\n"
            f"    {self.http}\n    server {{\n"
            f"        listen {HOST}:{self.port};\n        root {self.directory / root};\n"
            f"        {self.site}\n        location /two.html {{ {self.location} }}\n"
            "    }\n}\n", encoding="ascii")
        new_config.replace(self.config)

    @contextlib.contextmanager
    def connection(self):
        with socket.create_connection((HOST, self.port), timeout=WAIT) as sock:
            with sock.makefile("rb") as stream:
                yield sock, stream

    def wait_ready(self, body):
        deadline = time.monotonic() + 8
        while time.monotonic() < deadline:
            require(self.proc.poll() is None, f"{self.name} exited ({self.proc.returncode})")
            try:
                with self.connection() as (sock, stream):
                    sock.sendall(request(connection="close"))
                    reply = read_reply(stream)
                    if reply is not None and reply[0] == 200 and reply[3] == body:
                        return
            except (ConnectionError, TimeoutError):
                pass
            time.sleep(0.025)
        raise ValueError(f"did not see the {body!r} generation")

    @contextlib.contextmanager
    def run(self):
        self.write_config("old")
        if self.name == "nginx":
            argv = [self.binary, "-p", f"{self.directory}/", "-c", self.config]
        else:
            argv = [self.binary, "-c", self.config, "serve"]
        with (self.directory / "server.log").open("wb") as log:
            self.proc = subprocess.Popen(argv, cwd=self.directory, stdout=log, stderr=log)
            try:
                self.wait_ready(BODY)
                yield self
            finally:
                if self.proc.poll() is None:
                    self.proc.terminate()
                try:
                    self.proc.wait(timeout=6)
                except subprocess.TimeoutExpired:
                    self.proc.kill()
                    self.proc.wait(timeout=3)
                    raise ValueError("server did not stop on TERM")

    def reload(self):
        self.write_config("new")
        if self.name == "nginx":
            self.proc.send_signal(signal.SIGHUP)
        else:
            with (self.directory / "reload.log").open("wb") as log:
                subprocess.run([self.binary, "-c", self.config, "-s", "reload"],
                               cwd=self.directory, stdout=log, stderr=log,
                               check=True, timeout=WAIT)
        self.wait_ready(NEW)


def single_round(srv):
    with srv.connection() as (sock, stream):
        sock.sendall(request())
        return response(stream)[2]


def disabled(srv):
    with srv.connection() as (sock, stream):
        sock.sendall(request())
        return status_line(response(stream)), terminal(sock, stream)


def sequential(srv, version="1.1", connection=None):
    with srv.connection() as (sock, stream):
        sock.sendall(request(version=version, connection=connection))
        first = response(stream)
        if first[1] == "close":
            return status_line(first), terminal(sock, stream)
        sock.sendall(request(version=version, connection="close"))
        second = response(stream)
        return status_line(first), status_line(second), terminal(sock, stream)


def idle(srv):
    with srv.connection() as (sock, stream):
        sock.sendall(request())
        header = status_line(response(stream))
        start = time.monotonic()
        how = terminal(sock, stream, WAIT)
        elapsed = time.monotonic() - start
        print(f"OBSERVE {srv.name} idle-seconds={elapsed:.3f}", flush=True)
        return header, how, 0.55 <= elapsed <= WAIT if how == "eof" else False


def pipeline(srv):
    with srv.connection() as (sock, stream):
        sock.sendall(request() + request("/two.html") + request("/three.html", connection="close"))
        first = status_line(response(stream))
        second = status_line(response(stream, body=b"two\n"))
        if second[1] == "close":
            return first, second, terminal(sock, stream, WAIT)
        third = status_line(response(stream, body=b"three\n"))
        return first, second, third, terminal(sock, stream)


def error_pipeline(srv, path, method, status):
    with srv.connection() as (sock, stream):
        sock.sendall(request(path, method=method) + request(connection="close"))
        first = status_line(response(stream, status, None))
        if first[1] == "close":
            return first, terminal(sock, stream, WAIT)
        return first, status_line(response(stream)), terminal(sock, stream)


def reload_keepalive(srv):
    with srv.connection() as (sock, stream):
        sock.sendall(request())
        before = response(stream)
        require(before[1] == "keep-alive", "reload connection was not persistent")
        srv.reload()
        try:
            sock.sendall(request(connection="close"))
            after = read_reply(stream)
        except (BrokenPipeError, ConnectionResetError):
            after = None
        if after is None:
            return "old-eof"
        require(after[0] == 200 and after[3] == BODY, "old connection did not use old root")
        require(terminal(sock, stream) == "eof", "old generation did not honor explicit close")
        return "old-root"


KEEP = (200, "keep-alive", "<absent>")
CLOSE = (200, "close", "<absent>")
ROWS = (
    ("keepalive-advertised-header", "keepalive_timeout 75s 7s;", "", "", single_round, "timeout=7"),
    ("keepalive-no-advertisement", "keepalive_timeout 75s 0;", "", "", single_round, "<absent>"),
    ("keepalive-disabled", "", "keepalive_timeout 0;", "", disabled, (CLOSE, "eof")),
    ("keepalive-idle-eof", "keepalive_timeout 1s;", "", "", idle, (KEEP, "eof", True)),
    ("keepalive-http11", "", "", "", sequential, (KEEP, CLOSE, "eof")),
    ("keepalive-http10-close", "", "", "", lambda s: sequential(s, "1.0"), (CLOSE, "eof")),
    ("keepalive-http10-opt-in", "", "", "", lambda s: sequential(s, "1.0", "keep-alive"),
     (KEEP, CLOSE, "eof")),
    ("keepalive-pipeline-order", "", "", "", pipeline, (KEEP, KEEP, CLOSE, "eof")),
    ("keepalive-server-cap", "keepalive_requests 5;", "keepalive_requests 2;", "", pipeline,
     (KEEP, CLOSE, "eof")),
    ("keepalive-location-cap", "keepalive_requests 5;", "", "keepalive_requests 2;", pipeline,
     (KEEP, CLOSE, "eof")),
    ("keepalive-404-pipeline", "", "", "", lambda s: error_pipeline(s, "/missing", "GET", 404),
     ((404, "keep-alive", "<absent>"), CLOSE, "eof")),
    ("keepalive-405-pipeline", "", "", "", lambda s: error_pipeline(s, "/one.html", "PUT", 405),
     ((405, "keep-alive", "<absent>"), CLOSE, "eof")),
    # Existing named reload delta: advancing the config is mandatory; serving a
    # newly routed response on an old connection is never allowed.
    ("keepalive-reload-frozen-root", "", "", "", reload_keepalive, None),
)


def shown(value):
    return value if isinstance(value, str) else json.dumps(value, separators=(",", ":"))


def verdict_line(row, expected, observation):
    return f"FAIL {row} expected={shown(expected)} observed={shown(observation)}"


def self_test():
    payload = (b"HTTP/1.1 200 OK\r\nConnection: Keep-Alive\r\nKeep-Alive: timeout=7\r\n"
               b"Content-Length: 4\r\n\r\none\n"
               b"HTTP/1.1 404 Not Found\r\nConnection: close\r\nContent-Length: 0\r\n\r\n")
    f = io.BytesIO(payload)
    require(read_reply(f) == (200, "keep-alive", "timeout=7", BODY), "first framed reply")
    require(read_reply(f) == (404, "close", "<absent>", b""), "second framed reply")
    require(read_reply(f) is None, "end of stream")
    truncated = payload[:payload.index(BODY) + len(BODY) - 1]
    duplicate = payload.replace(b"Content-Length: 4", b"Content-Length: 5\r\nContent-Length: 5")
    for broken in (truncated, duplicate):
        try:
            read_reply(io.BytesIO(broken))
        except ValueError:
            pass
        else:
            raise ValueError("framing self-test accepted a damaged reply")
    require(verdict_line("keepalive-advertised-header", "timeout=7", "<absent>") ==
            "FAIL keepalive-advertised-header expected=timeout=7 observed=<absent>", "plant line")
    require(len({row[0] for row in ROWS}) == len(ROWS), "duplicate row name")
    print("PASS keepalive-wire-self-test", flush=True)


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--self-test", action="store_true")
    cli.add_argument("--nginx", type=Path)
    cli.add_argument("--lobo", type=Path)
    cli.add_argument("--scratch", type=Path)
    args = cli.parse_args()
    if args.self_test:
        self_test()
        return 0
    if not all((args.nginx, args.lobo, args.scratch)):
        cli.error("--nginx, --lobo and --scratch are required")
    require(os.geteuid() != 0, "run wire rows unprivileged")
    red = False
    unverified = False
    for row, http, site, location, probe, predicted in ROWS:
        results = []
        for name, binary in (("nginx", args.nginx), ("lobo", args.lobo)):
            directory = args.scratch.resolve() / row / name
            try:
                with Server(binary.resolve(), name, directory, http, site, location).run() as srv:
                    value = probe(srv)
                print(f"OBSERVE {row} server={name} value={shown(value)}", flush=True)
                results.append(value)
            except (ValueError, OSError, subprocess.SubprocessError) as exc:
                print(f"UNVERIFIED {row} server={name} reason={exc}", flush=True)
                unverified = True
        if len(results) != 2:
            continue
        oracle, observed = results
        if predicted is None:
            if oracle not in ("old-eof", "old-root") or observed not in ("old-eof", "old-root"):
                unverified = True
            else:
                print(f"PASS {row} contract=frozen-root-or-close", flush=True)
        elif oracle != predicted:
            print(f"UNVERIFIED {row} predicted-nginx={shown(predicted)} actual-nginx={shown(oracle)}", flush=True)
            unverified = True
        elif observed != oracle:
            print(verdict_line(row, oracle, observed), flush=True)
            red = True
        else:
            print(f"PASS {row}", flush=True)
    return 3 if unverified else 1 if red else 0


if __name__ == "__main__":
    raise SystemExit(main())

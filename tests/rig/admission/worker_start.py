"""Exercise prefork control with an explicit, bounded worker-start barrier."""
import argparse
import os
from pathlib import Path
import re
import select
import signal
import socket
import subprocess
import time


def command(endpoint, verb):
    with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as client:
        client.settimeout(1.0)
        client.connect(str(endpoint))
        client.sendall((verb + "\n").encode())
        with client.makefile("rb") as reader:
            return reader.readline(4096).decode().strip()


def wait_for(check, name):
    end = time.monotonic() + 4
    while time.monotonic() < end:
        try:
            if check():
                return
        except OSError:
            pass
        time.sleep(0.02)
    raise AssertionError(f"setup: {name} did not become ready")


def owned_worker(gate, worker, master_pid):
    text = (gate / f"worker-{worker}").read_text().strip()
    if not text:
        return None
    pid = int(text)
    fd = os.pidfd_open(pid)
    try:
        with Path(f"/proc/{pid}/status").open() as status:
            owned = any(line.split() == ["PPid:", str(master_pid)] for line in status)
        if owned:
            return fd
    except OSError:
        os.close(fd)
        raise
    os.close(fd)
    return None


def exercise(binary, fixture, gate, held):
    gate.mkdir(mode=0o700)
    master = gate / "ctl"
    worker1 = gate / "ctl.w1"
    worker2 = gate / "ctl.w2"
    release = gate / "release"
    if not held:
        release.touch()
    config = gate / "lobo.conf"
    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))
        port = listener.getsockname()[1]
    user = "user root;\n" if os.geteuid() == 0 else ""
    config.write_text(
        f"{user}worker_processes 2;\npid {gate}/pid;\ncontrol unix:{master};\n"
        "events { worker_connections 16; }\n"
        f"http {{ server {{ listen 127.0.0.1:{port}; root {gate}; }} }}\n"
    )
    env = dict(os.environ, LD_PRELOAD=str(fixture), LOBO_TEST_START_GATE=str(gate))
    logfile = gate / "lobo.log"
    with logfile.open("wb") as log:
        process = subprocess.Popen(
            [binary, "serve", "-p", str(gate), "-c", str(config)],
            env=env, stdout=log, stderr=log,
        )
    worker_fds = []
    try:
        for worker in (1, 2):
            wait_for(lambda: (gate / f"worker-{worker}").stat().st_size, f"worker {worker} at startup barrier")
            fd = owned_worker(gate, worker, process.pid)
            assert fd is not None, f"setup: worker {worker} is not a child of the test server"
            worker_fds.append(fd)
        wait_for(lambda: command(master, "ping") == "pong", "master")
        wait_for(lambda: command(worker2, "ping") == "pong", "worker 2")
        if held:
            assert not worker1.exists(), "setup: worker 1 bound control before release"
        else:
            wait_for(lambda: command(worker1, "ping") == "pong", "worker 1")
        acknowledged = 1 if held else 2
        for verb in ("reload", "reopen", "quit"):
            reply = command(master, verb)
            assert f"workers={acknowledged}/2" in reply, f"{verb}: unexpected acknowledgement: {reply!r}"
        assert not held or not worker1.exists(), "setup: worker 1 escaped the startup barrier"
        release.touch()
        try:
            code = process.wait(timeout=5)
        except subprocess.TimeoutExpired:
            return "master did not exit within 5 s after worker startup"
        if code != 0:
            return f"master exited {code}"
        if set(select.select(worker_fds, [], [], 0)[0]) != set(worker_fds):
            return "a worker survived the master's exit"
        data = logfile.read_text(errors="replace")
        for worker in (1, 2):
            events = re.findall(
                rf"(?:signal-received sig=\S+ verb=(reload|quit) source=control seq=\d+|"
                rf"(reopening log files)) worker={worker}$",
                data, re.MULTILINE,
            )
            observed = [verb or "reopen" for verb, _ in events]
            if observed != ["reload", "reopen", "quit"]:
                return f"worker {worker} received {observed!r}"
        return None
    finally:
        release.touch()
        if process.poll() is None:
            try:
                command(master, "stop")
                process.wait(timeout=4)
            except (OSError, subprocess.TimeoutExpired):
                process.kill()
                process.wait(timeout=3)
        # pidfds are tied to the two children that wrote the fixture's markers.
        for fd in worker_fds:
            try:
                signal.pidfd_send_signal(fd, signal.SIGKILL)
            except ProcessLookupError:
                pass
            finally:
                os.close(fd)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("binary", type=Path)
    parser.add_argument("fixture", type=Path)
    parser.add_argument("directory", type=Path)
    args = parser.parse_args()
    red = 0
    for row, held in (("ready-verbs", False), ("startup-verbs", True)):
        try:
            failure = exercise(args.binary.resolve(), args.fixture.resolve(), args.directory.resolve() / row, held)
        except (AssertionError, OSError) as error:
            failure = str(error)
        if failure is None:
            print(f"PASS worker-start {row}", flush=True)
        else:
            print(f"FAIL worker-start {row}: {failure}", flush=True)
            red += 1
    return min(red, 1)


if __name__ == "__main__":
    raise SystemExit(main())

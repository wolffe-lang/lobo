#!/usr/bin/env python3
"""the rig's CI downloads, retried through a transient error of any kind.

    ci/fetch-retry-test.py

GitHub has answered a release download with HTTP 618, which curl's --retry does
not count as transient, so one bad answer ended a toolchain stage. Each row runs
exactly the command tools/lobo-fetch builds against a loopback HTTP server that
answers by a plan, so no network is used:

- fetch-retry-618: 618 once, then the bytes. Exit 0, the bytes on disk, two requests.
- fetch-retry-gives-up: 618 always. Exit 2 after at most four requests (one try and
  three retries): a lasting error is still an error.
- fetch-failure-named: that failure prints `FETCH-FAILURE <url> curl-exit=<n>`.
- fetch-argv-pinned-flags: -f, --retry 3, --retry-all-errors, --connect-timeout 30
  and --max-time 600 stay in the command.
- release-fetch-retry-618, release-fetch-fails-the-step: the exact shell of release.yml's fetch() is extracted
  from the workflow text and run under `bash -euo pipefail` against the same server: 618 once then the bytes (exit 0,
  two requests); 618 always (exit 2, the named line, at most four requests, and the next command of the step NOT run).
- release-fetch-delay-from-env: the function reads $FETCH_RETRY_DELAY, so these rows do not wait on its default.
- fetch-sites-use-the-ladder: the three download sites (the Linux and macOS nginx source in ci.yml, the published archive in release.yml)
  go through the ladder, so the rows above cover what they run.

Prints PASS or FAIL per row, then FETCH-RETRY-ROWS rows=N failed=M; exit 1 when any row fails.
"""
import http.server
import os
import re
import subprocess
import sys
import tempfile
import threading
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BODY = b'ladder-archive-bytes\n' * 64


class Plan:
    def __init__(self, statuses):
        self.statuses, self.requests = statuses, 0
        self.lock = threading.Lock()

    def next(self):
        with self.lock:
            i = self.requests
            self.requests += 1
        return self.statuses[min(i, len(self.statuses) - 1)]


def serve(plan):
    class H(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            code = plan.next()
            if code == 200:
                self.send_response(200)
                self.send_header('Content-Length', str(len(BODY)))
                self.end_headers()
                self.wfile.write(BODY)
            else:
                self.send_response(code, 'Transient')
                self.send_header('Content-Length', '0')
                self.end_headers()

        def log_message(self, *a):
            pass
    s = http.server.ThreadingHTTPServer(('127.0.0.1', 0), H)
    threading.Thread(target=s.serve_forever, daemon=True).start()
    return s


def sh(*args):
    tool = ROOT / 'tools' / 'lobo-fetch'
    if not tool.exists():
        return 127, '', 'tools/lobo-fetch does not exist'
    env = {'PATH': os.environ['PATH'], 'FETCH_RETRY_DELAY': '1'}
    d = subprocess.run([str(tool)] + list(args), capture_output=True, text=True, env=env, timeout=120)
    return d.returncode, d.stdout, d.stderr


def run_plan(statuses, work):
    plan = Plan(statuses)
    s = serve(plan)
    try:
        url = 'http://127.0.0.1:%d/lupin-0.0.0-target.tar.gz' % s.server_address[1]
        out = Path(work) / 'archive.tar.gz'
        code, o, err = sh(url, str(out))
        return code, plan.requests, (out.read_bytes() if out.exists() else None), err.strip(), url
    finally:
        s.shutdown(); s.server_close()


def row_618(work):
    code, requests, got, err, url = run_plan([618, 200], work)
    if code != 0:
        return 'exit %d after %d request(s): %s' % (code, requests, err)
    if got != BODY:
        return 'exit 0 but the bytes differ'
    return '' if requests == 2 else 'exit 0 after %d requests, wanted 2' % requests


def row_gives_up(work):
    code, requests, got, err, url = run_plan([618], work)
    if code != 2:
        return 'exit %d, wanted 2' % code
    return '' if requests <= 4 else '%d requests, past one and three retries' % requests


def row_named(work):
    code, requests, got, err, url = run_plan([618], work)
    return '' if re.search(r'^FETCH-FAILURE %s curl-exit=\d+' % re.escape(url), err, re.M) else 'no named line: %r' % err


def row_argv(work):
    code, out, err = sh('--print-curl-argv', 'URL', 'OUT')
    if code:
        return err.strip()
    words = out.split()
    if not any(w.startswith('-') and not w.startswith('--') and 'f' in w for w in words):
        return 'missing: -f'
    pairs = ['--retry 3', '--retry-all-errors', '--connect-timeout 30', '--max-time 600']
    text = ' ' + ' '.join(words) + ' '
    missing = [p for p in pairs if (' %s ' % p) not in text and (' %s' % p) not in text]
    return ('missing: ' + ', '.join(missing)) if missing else ''


def row_uses(work):
    ci = (ROOT / '.github' / 'workflows' / 'ci.yml').read_text()
    rel = (ROOT / '.github' / 'workflows' / 'release.yml').read_text()
    why = []
    if re.search(r'curl -sSLO', ci):
        why.append('ci.yml still downloads nginx with a bare curl -sSLO')
    if ci.count('tools/lobo-fetch') != 2:
        why.append('ci.yml calls tools/lobo-fetch %d times, wanted 2 (Linux and macOS nginx)' % ci.count('tools/lobo-fetch'))
    if re.search(r'curl -fsSL --retry 3 -o', rel):
        why.append('release.yml still downloads the archive with --retry 3 alone')
    if '--retry-all-errors' not in rel or 'FETCH-FAILURE' not in rel:
        why.append('release.yml download lacks --retry-all-errors or the named FETCH-FAILURE line')
    if '--max-time' not in rel:
        why.append('release.yml download is not bounded in time')
    if rel.count('fetch "$base/') != 2:
        why.append('release.yml does not fetch both the archive and its digest through fetch()')
    return '; '.join(why)


def release_fetch_script(after):
    """The exact shell of release.yml's fetch(), extracted from the workflow text, then `after`."""
    text = (ROOT / '.github' / 'workflows' / 'release.yml').read_text()
    m = re.search(r'^( +)fetch\(\) \{\n(.*?)^\1\}\n', text, re.M | re.S)
    if not m:
        return None
    ind = m[1]
    body = ''.join(l[len(ind):] + '\n' for l in (ind + 'fetch() {\n' + m[2] + ind + '}\n').splitlines())
    return 'set -euo pipefail\n' + body + after


def run_release(statuses, work, after):
    script = release_fetch_script(after)
    if script is None:
        return None
    plan = Plan(statuses)
    s = serve(plan)
    try:
        url = 'http://127.0.0.1:%d/lobo-0.0.0-target.tar.gz' % s.server_address[1]
        d = subprocess.run(['bash', '-c', script, 'bash', url, str(Path(work) / 'a.tar.gz')], capture_output=True, text=True,
                           env={'PATH': os.environ['PATH'], 'FETCH_RETRY_DELAY': '1'}, timeout=120)
        out = Path(work) / 'a.tar.gz'
        return d, plan.requests, (out.read_bytes() if out.exists() else None), url
    finally:
        s.shutdown(); s.server_close()


def row_release_618(work):
    got = run_release([618, 200], work, 'fetch "$1" "$2"\necho REACHED\n')
    if got is None:
        return 'no fetch() in release.yml'
    d, n, data, url = got
    if d.returncode != 0 or 'REACHED' not in d.stdout:
        return 'exit %d after %d request(s): %s' % (d.returncode, n, d.stderr.strip())
    if data != BODY:
        return 'exit 0 but the bytes differ'
    return '' if n == 2 else '%d requests, wanted 2' % n


def row_release_fails_the_step(work):
    got = run_release([618], work, 'fetch "$1" "$2"\necho CONTINUED\n')
    if got is None:
        return 'no fetch() in release.yml'
    d, n, data, url = got
    why = []
    if d.returncode != 2:
        why.append('exit %d, wanted 2' % d.returncode)
    if 'CONTINUED' in d.stdout:
        why.append('the step went on after a failed download')
    if not re.search(r'^FETCH-FAILURE %s curl-exit=\d+' % re.escape(url), d.stderr, re.M):
        why.append('no named FETCH-FAILURE line: %r' % d.stderr.strip())
    if n > 4:
        why.append('%d requests, past one and three retries' % n)
    return '; '.join(why)


def row_release_delay(work):
    text = (ROOT / '.github' / 'workflows' / 'release.yml').read_text()
    return '' if 'FETCH_RETRY_DELAY' in text else 'release.yml fixes the retry delay at 5 s, so its rows would wait about 15 s each'


def main():
    rows = [('fetch-retry-618', row_618), ('fetch-retry-gives-up', row_gives_up), ('fetch-failure-named', row_named),
            ('fetch-argv-pinned-flags', row_argv), ('fetch-sites-use-the-ladder', row_uses),
            ('release-fetch-retry-618', row_release_618), ('release-fetch-fails-the-step', row_release_fails_the_step),
            ('release-fetch-delay-from-env', row_release_delay)]
    failed = 0
    for name, row in rows:
        with tempfile.TemporaryDirectory() as work:
            try:
                got = row(work)
            except Exception as e:
                got = '%s: %s' % (type(e).__name__, e)
        if got:
            failed += 1
            print('FAIL %s %s' % (name, got), flush=True)
        else:
            print('PASS %s' % name, flush=True)
    print('FETCH-RETRY-ROWS rows=%d failed=%d' % (len(rows), failed), flush=True)
    return 1 if failed else 0


if __name__ == '__main__':
    sys.exit(main())

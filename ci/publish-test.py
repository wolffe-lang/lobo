#!/usr/bin/env python3
"""The release's publish step, run as release.yml spells it, against a stand-in `gh`.

A release may be public before the step runs: the Linux archive can be
published by hand while the macOS leg still waits for a runner. The step then
has to verify what is there and pass, so that the learner smoke runs; it still
refuses a release that lacks an archive, and a second release on the tag.
"""
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import textwrap

ROOT = Path(__file__).resolve().parents[1]
STEP = '      - name: publish the release, and prove there is exactly one\n'

GH = r'''#!/bin/sh
# Stand-in for `gh api`: the state is files under $STATE.
case "$*" in
    *"--method PATCH"*) echo patch >> "$STATE/patches"; echo false > "$STATE/draft" ;;
    *"/assets"*) cat "$STATE/assets" ;;
    *) n=$(grep -c . "$STATE/assets")
       while read -r id; do printf '%s\t%s\t%s\n' "$id" "$(cat "$STATE/draft")" "$n"; done < "$STATE/ids" ;;
esac
'''

FOUR = ['lobo-9.9.9-%s.tar.gz%s' % (host, suffix)
        for host in ('x86_64-unknown-linux-gnu', 'aarch64-apple-darwin')
        for suffix in ('', '.sha256')]


def script():
    text = (ROOT / '.github' / 'workflows' / 'release.yml').read_text()
    after = text.split(STEP, 1)[1].split('        run: |\n', 1)[1]
    body = []
    for line in after.splitlines(keepends=True):
        if line.strip() and not line.startswith('          '):
            break
        body.append(line)
    return textwrap.dedent(''.join(body))


def run(draft, assets, ids=('7',)):
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        (tmp / 'bin').mkdir()
        (tmp / 'bin' / 'gh').write_text(GH)
        (tmp / 'bin' / 'gh').chmod(0o755)
        (tmp / 'draft').write_text(draft + '\n')
        (tmp / 'assets').write_text(''.join(a + '\n' for a in assets))
        (tmp / 'ids').write_text(''.join(i + '\n' for i in ids))
        (tmp / 'step.sh').write_text(script())
        env = dict(os.environ, PATH=str(tmp / 'bin') + os.pathsep + os.environ['PATH'], STATE=str(tmp),
                   GITHUB_REF_NAME='v9.9.9', GH_REPO='owner/lobo', RELEASE_ID='7')
        got = subprocess.run(['bash', '--noprofile', '--norc', '-e', '-o', 'pipefail', str(tmp / 'step.sh')],
                             cwd=tmp, env=env, capture_output=True, text=True, timeout=60)
        patches = (tmp / 'patches').read_text().count('patch') if (tmp / 'patches').exists() else 0
        return got.returncode, patches, got.stdout + got.stderr


ROWS = [
    # name, arguments, passes, times the release is patched
    ('a complete draft is published', ('true', FOUR), True, 1),
    ('a complete release already public passes, untouched', ('false', FOUR), True, 0),
    ('a draft with one host is left a draft', ('true', FOUR[:2]), False, 0),
    ('a public release with one host is refused', ('false', FOUR[:2]), False, 0),
    ('two releases on the tag are refused', ('true', FOUR, ('7', '8')), False, 0),
    ('another release than the one created is refused', ('false', FOUR, ('8',)), False, 0),
]


def main():
    red = 0
    for name, args, passes, patches in ROWS:
        code, patched, log = run(*args)
        ok = (code == 0) == passes and patched == patches
        print('%s publish: %s (exit %d, patched %d)' % ('PASS' if ok else 'FAIL', name, code, patched))
        if not ok:
            red += 1
            print(textwrap.indent(log, '    '))
    print('publish-test: %s' % ('GREEN' if not red else 'FAILED, %d rows' % red))
    return 1 if red else 0


if __name__ == '__main__':
    sys.exit(main())

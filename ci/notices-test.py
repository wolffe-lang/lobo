#!/usr/bin/env python3
"""lobo's archives carry third-party notices, and tools/lobo-dist refuses to make one without them. The real tools/lobo-dist
runs here on a copy of the tree with a stand-in compiler; it packs its archive and then stops, because the stand-in lobo
refuses its configuration, so no server starts."""
import hashlib
import io
import json
import os
from pathlib import Path
import platform
import re
import shutil
import subprocess
import sys
import tarfile
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
CARRIED = ROOT / 'tools/notices/RUNTIME-NOTICES'
NOTICES = 'THIRD-PARTY-NOTICES'
LINUX, MAC = 'x86_64-unknown-linux-gnu', 'aarch64-apple-darwin'
HOST = {('Linux', 'x86_64'): LINUX, ('Darwin', 'arm64'): MAC}.get((platform.system(), platform.machine()))
OMITTED = ('addr2line 0.25.1', 'object 0.37.3', 'memchr 2.7.6', 'miniz_oxide 0.8.9', 'adler2 2.0.1', 'compiler_builtins 0.1.160')


def tool(*args, root=ROOT):
    r = subprocess.run([sys.executable, '-I', '-B', str(root / 'tools/lobo-notices'), *map(str, args)], capture_output=True, text=True)
    return r.returncode, r.stdout + r.stderr


class Case(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory(prefix='lobo-notices-')
        self.addCleanup(t.cleanup)
        self.dir = Path(t.name)

    def refused(self, got, word):
        self.assertEqual(got[0], 1, got[1])
        self.assertIn('REFUSED', got[1])
        self.assertIn(word, got[1])

    def make(self, compiler='wolf 0.2.47 (wolfgang, pin 14ed91f)', host=MAC, runtime=None):
        out = self.dir / NOTICES
        got = tool('write', '--compiler', compiler, '--host', host, '--toolchain', runtime or self.dir, '--out', out)
        return got, out


class Notices(Case):
    def test_the_runtime_notices_are_whole_and_recorded(self):
        got, out = self.make()
        self.assertEqual(got[0], 0, got[1])
        self.assertTrue(CARRIED.read_bytes() in out.read_bytes())
        self.assertIn(hashlib.sha256(out.read_bytes()).hexdigest(), got[1])

    def test_a_compiler_with_no_known_notices_is_refused(self):
        self.refused(self.make('wolf 9.9.9 (test)')[0], '9.9.9')

    def test_the_toolchains_own_notices_win(self):
        (self.dir / 'RUNTIME-NOTICES').write_text('of wolf 9.9.9\n')
        got, out = self.make('wolf 9.9.9 (test)')
        self.assertEqual(got[0], 0, got[1])
        self.assertTrue(b'of wolf 9.9.9\n' in out.read_bytes())
        self.assertFalse(CARRIED.read_bytes() in out.read_bytes())

    def test_the_carried_file_is_the_pinned_one_and_knows_the_pinned_compiler(self):
        pin = json.loads((ROOT / 'tools/notices/runtime.json').read_text())
        self.assertEqual(hashlib.sha256(CARRIED.read_bytes()).hexdigest(), pin['sha256'])
        section = (ROOT / 'wolf-toolchain.toml').read_text().split('[wolf]', 1)[1].split('\n[', 1)[0]
        self.assertIn(re.search(r'^version_line = "wolf (\S+)', section, re.M).group(1), pin['compilers'])
        for part in OMITTED:
            self.assertTrue(f'\n  {part}: '.encode() in CARRIED.read_bytes(), part)

    @unittest.skipUnless(shutil.which('dpkg'), 'only a Debian or Ubuntu system can name the owners of its start files')
    def test_a_linux_archive_names_the_build_images_start_files(self):
        got, out = self.make(host=LINUX)
        self.assertEqual(got[0], 0, got[1])
        for word in (b'Scrt1.o', b'crtbeginS.o', b'libc6-dev', b'RUNTIME LIBRARY EXCEPTION'):
            self.assertTrue(word in out.read_bytes(), word)


class Archive(Case):
    def pack(self, host, notices, recorded=None):
        stem = f'lobo-9.9.9-{host}'
        files = {'lobo': b'program', 'BUILD': f'lobo 9.9.9\nnotices: {NOTICES} sha256 {hashlib.sha256(recorded or notices or b"").hexdigest()}\n'.encode()}
        if notices is not None:
            files[NOTICES] = notices
        p = self.dir / f'{stem}.tar.gz'
        with tarfile.open(p, 'w:gz') as t:
            for n, d in files.items():
                i = tarfile.TarInfo(f'{stem}/{n}')
                i.size = len(d)
                t.addfile(i, io.BytesIO(d))
        return p

    def test_the_check_refuses_a_missing_or_other_file(self):
        good = self.make()[1].read_bytes()
        code, text = tool('check', self.pack(MAC, good))
        self.assertEqual(code, 0, text)
        self.refused(tool('check', self.pack(MAC, None)), f'holds no {NOTICES}')
        self.refused(tool('check', self.pack(MAC, good + b'x', recorded=good)), 'BUILD')
        self.refused(tool('check', self.pack(MAC, b'short\n')), 'runtime')
        self.refused(tool('check', self.pack(LINUX, good)), 'start files')


@unittest.skipUnless(HOST, 'tools/lobo-dist serves Linux x86-64 and macOS arm64')
class Dist(Case):
    def dist(self, edit=None):
        root = self.dir / 'lobo'
        names = subprocess.run(['git', 'ls-files', '-z', '--', ':!tests', ':!demo'], cwd=ROOT, capture_output=True, check=True).stdout.decode().split('\0')
        for name in filter(None, names):
            (root / name).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(ROOT / name, root / name)
        pin = (root / 'wolf-toolchain.toml').read_text()

        def value(section, key):
            return re.search(rf'^{key} = "([^"]+)"', pin.split(f'\n[{section}]\n', 1)[1], re.M).group(1)
        line = subprocess.run(['sh', 'tools/lobo-stamp', '--print'], cwd=root, capture_output=True, text=True, check=True).stdout
        line = re.search(r'^version_line=(.*)$', line, re.M).group(1)
        lobo = f'#!/bin/sh\n[ "$1" = -v ] && {{ echo "{line}"; exit 0; }}\necho "stand-in: no server here"; exit 1\n'
        bin = root / '.wolf-bin'
        (bin / 'std').mkdir(parents=True)
        (bin / 'std/STD-REV').write_text(value('std', 'rev') + '\n')
        (bin / 'libwolf_rt.a').write_text('')
        (bin / 'wolf').write_text(f'#!/bin/sh\n[ "$1" = --version ] && {{ echo "{value("wolf", "version_line")}"; exit 0; }}\n'
                                  'while [ $# -gt 0 ]; do [ "$1" = -o ] && o=$2; shift; done\ncp "$(dirname "$0")/lobo-stand-in" "$o"\n')
        (bin / 'lupin').write_text(f'#!/bin/sh\necho "{value("lupin", "version_line")}"\n')
        (bin / 'lobo-stand-in').write_text(lobo)
        for f in ('wolf', 'lupin', 'lobo-stand-in'):
            (bin / f).chmod(0o755)
        if HOST == LINUX:  # the stand-in is no ELF file, and the glibc ceiling has a test of its own
            (root / 'tools/lobo-elf-floor').write_text('')
        if edit:
            edit(root)
        env = {k: v for k, v in os.environ.items() if not k.startswith(('WOLF', 'LUPIN', 'LOBO'))}
        r = subprocess.run(['sh', 'tools/lobo-dist'], cwd=root, capture_output=True, text=True, env=dict(env, SHELL='/bin/sh', HOME=str(self.dir)), timeout=120)
        return r.stdout + r.stderr, sorted((root / 'target/dist').glob('*.tar.gz'))

    def test_lobo_dist_ships_the_notices(self):
        text, archives = self.dist()
        self.assertIn('refused the stock config', text)  # it got past the archive, to the stand-in
        self.assertEqual(len(archives), 1, text)
        code, answer = tool('check', archives[0])
        self.assertEqual(code, 0, answer)
        self.assertIn('lobo-notices: PASS check', text)

    def test_lobo_dist_refuses_an_archive_without_them(self):
        def lose(root):
            p = root / 'tools/lobo-dist'
            s = p.read_text()
            self.assertEqual(s.count('# 5. the pack, twice\n'), 1)
            p.write_text(s.replace('# 5. the pack, twice\n', f'rm -f "$stage/{NOTICES}"\n# 5. the pack, twice\n'))
        text, _ = self.dist(lose)
        self.assertIn(f'holds no {NOTICES}', text)
        self.assertNotIn('packed twice, identical', text)

    def test_the_release_passes_on_the_toolchains_notices(self):
        text = (ROOT / '.github/workflows/release.yml').read_text()
        stage = text.split('- name: stage .wolf-bin\n', 1)[1].split('- name: ', 1)[0]
        self.assertIn('crates/wolf_rt/notices/RUNTIME-NOTICES', stage)


if __name__ == '__main__':
    unittest.main(verbosity=2)

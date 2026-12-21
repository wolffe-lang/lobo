#!/usr/bin/env python3
"""Pin the archive inspector's release acceptance boundary."""
import importlib.machinery
import importlib.util
import io
from pathlib import Path
import re
import subprocess
import tarfile
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
loader = importlib.machinery.SourceFileLoader('lobo_elf_floor', str(ROOT / 'tools/lobo-elf-floor'))
spec = importlib.util.spec_from_loader(loader.name, loader)
subject = importlib.util.module_from_spec(spec)
loader.exec_module(subject)


def floor():
    """The one declared floor: tools/GLIBC-FLOOR's `glibc = X.Y` line."""
    values = re.findall(r'^glibc = (\S+)$', (ROOT / 'tools/GLIBC-FLOOR').read_text(), re.M)
    if len(values) != 1:
        raise AssertionError(f'tools/GLIBC-FLOOR must hold exactly one glibc line, found {values}')
    subject.number(values[0])
    return values[0]


def jobs(path):
    """Top-level jobs of a workflow file, by name, as their text."""
    body = (ROOT / path).read_text().split('\njobs:\n', 1)[1]
    return dict(re.findall(r'^  ([A-Za-z0-9_-]+):\n(.*?)(?=^  [A-Za-z0-9_-]+:\n|\Z)', body, re.M | re.S))


def fake_readelf(args, **kwargs):
    contents = Path(args[-1]).read_bytes()
    versions = {b'\x7fELFbaseline': ('2.9', '2.35'), b'\x7fELFtoo-new': ('2.39',)}[contents]
    result = "Version needs section '.gnu.version_r' contains 1 entry:\n"
    result += f"  File: libc.so.6  Cnt: {len(versions)}\n"
    result += ''.join(f'  Name: GLIBC_{v}  Flags: none\n' for v in versions)
    return subprocess.CompletedProcess(args, 0, result, '')


class ArchiveFloor(unittest.TestCase):
    def bundle(self, file, members):
        with tarfile.open(file, 'w:gz') as out:
            for name, data in members:
                m = tarfile.TarInfo(name)
                m.size = len(data)
                out.addfile(m, io.BytesIO(data))

    def test_release_glibc_ceiling(self):
        with tempfile.TemporaryDirectory() as temp, patch.object(subject.subprocess, 'run', fake_readelf):
            p = Path(temp) / 'candidate.tgz'
            self.bundle(p, [('dist/readme', b'docs'), ('dist/lobo', b'\x7fELFbaseline')])
            self.assertEqual(subject.inspect(p, (2, 35)), [('dist/lobo', (2, 35))])
            self.bundle(p, [('dist/lobo', b'\x7fELFbaseline'), ('dist/helper', b'\x7fELFtoo-new')])
            with self.assertRaisesRegex(RuntimeError, r'dist/helper.*GLIBC_2\.39.*GLIBC_2\.35'):
                subject.inspect(p, (2, 35))
            self.bundle(p, [('dist/readme', b'docs')])
            with self.assertRaisesRegex(RuntimeError, 'no ELF members'):
                subject.inspect(p, (2, 35))


class DeclaredFloor(unittest.TestCase):
    def test_dist_gate_reads_the_declared_floor(self):
        dist = (ROOT / 'tools/lobo-dist').read_text()
        self.assertIsNone(re.search(r'--ceiling\s+[0-9]', dist), 'tools/lobo-dist names its own ceiling')
        self.assertIn('tools/GLIBC-FLOOR', dist, 'tools/lobo-dist does not read tools/GLIBC-FLOOR')
        self.assertIn('--ceiling "$glibc_floor"', dist)

    def test_readme_states_the_declared_floor(self):
        readme = ' '.join((ROOT / 'README.md').read_text().split())
        want = f'needs glibc {floor()} or newer'
        self.assertTrue(want in readme, f'README.md does not say "{want}"')

    def test_release_builds_linux_on_the_gauntlet_image(self):
        dist = jobs('.github/workflows/release.yml')['dist']
        linux = re.findall(r'- os: (\S+)\n\s+host: x86_64-unknown-linux-gnu\n', dist)
        gauntlet = re.findall(r'^    runs-on: (\S+)$', jobs('.github/workflows/ci.yml')['gauntlet'], re.M)
        self.assertEqual(len(linux), 1, linux)
        self.assertEqual(len(gauntlet), 1, gauntlet)
        self.assertFalse(linux[0].endswith('-latest'), f'the Linux archive is built on a moving image: {linux[0]}')
        self.assertEqual(linux[0], gauntlet[0], 'the Linux archive is not built on the image the gauntlet measures')


if __name__ == '__main__':
    unittest.main()

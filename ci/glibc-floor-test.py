#!/usr/bin/env python3
"""Pin the archive inspector's release acceptance boundary."""
import importlib.machinery
import importlib.util
import io
from pathlib import Path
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


if __name__ == '__main__':
    unittest.main()

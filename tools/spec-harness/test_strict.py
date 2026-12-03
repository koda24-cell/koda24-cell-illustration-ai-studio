import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from test_harness import SPEC

class StrictTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.git('init', '-q')
        self.git('config', 'user.email', 'fixture@example.invalid')
        self.git('config', 'user.name', 'Fixture')
        self.script = self.root / 'gate.py'
        shutil.copyfile(Path(__file__).with_name('harness.py'), self.script)
        self.commit('base')
        self.base = self.git('rev-parse', 'HEAD')
        self.path = self.root / 'docs/specs/portable/spec.json'
        self.path.parent.mkdir(parents=True)
    def git(self, *args):
        return subprocess.check_output(['git', *args], cwd=self.root, text=True).strip()
    def commit(self, msg):
        self.git('add', '-A')
        self.git('commit', '-qm', msg)
    def write_spec(self):
        self.path.write_text(json.dumps(SPEC), encoding='utf-8')
    def check(self, strict=True):
        cmd = [sys.executable, '-B', str(self.script), 'pr-check', '--base', self.base]
        return subprocess.run(cmd + (['--strict'] if strict else []), cwd=self.root, capture_output=True, text=True)
    def test_portable_history(self):
        self.write_spec()
        self.commit('spec first')
        (self.root / 'harness').mkdir()
        (self.root / 'harness/model.txt').write_text('fixture')
        self.commit('implement')
        self.assertEqual(self.check().returncode, 0)
        (self.root / 'unrelated.txt').write_text('out of scope')
        self.commit('outside')
        self.assertNotEqual(self.check().returncode, 0)
    def test_no_spec_legacy_only(self):
        (self.root / 'x.txt').write_text('x')
        self.commit('no spec')
        self.assertNotEqual(self.check().returncode, 0)
        self.assertEqual(self.check(False).returncode, 0)
    def test_mixed_first_commit(self):
        self.write_spec()
        (self.root / 'harness').mkdir()
        (self.root / 'harness/model.txt').write_text('mixed')
        self.commit('mixed spec and implementation')
        self.assertNotEqual(self.check().returncode, 0)
        self.assertEqual(self.check(False).returncode, 0)
    def test_removed_spec(self):
        self.write_spec()
        self.commit('spec')
        self.path.unlink()
        self.commit('delete spec')
        self.assertNotEqual(self.check().returncode, 0)

    def test_production_job_scope(self):
        spec = json.loads(json.dumps(SPEC))
        spec['scope'] = ['jobs/queue/*.yaml']
        self.path.write_text(json.dumps(spec), encoding='utf-8')
        self.commit('spec first')
        job = 'jobs/queue/demo.yaml'
        p = self.root / job
        p.parent.mkdir(parents=True)
        p.write_text('job_id: demo\n', encoding='utf-8')
        self.commit('production instruction')
        self.assertEqual(self.check().returncode, 0)
        diff = self.git('--literal-pathspecs', 'diff', '--no-renames',
                        '--name-only', '--diff-filter=AM', self.base + '...HEAD', '--', job)
        self.assertEqual(diff, job)
        self.assertEqual(self.git('--literal-pathspecs', 'diff', '--no-renames',
                        '--name-only', '--diff-filter=AM', self.base + '...HEAD', '--',
                        'jobs/queue/absent.yaml'), '')
        other = self.root / 'jobs' / 'unrelated.yaml'
        other.write_text('job_id: outside\n', encoding='utf-8')
        self.commit('unrelated production')
        self.assertNotEqual(self.check().returncode, 0)

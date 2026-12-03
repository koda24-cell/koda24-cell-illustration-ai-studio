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


class ProductionPreflightTests(unittest.TestCase):
    job = "jobs/queue/demo.yaml"

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.git("init", "-q")
        self.git("config", "user.email", "fixture@example.invalid")
        self.git("config", "user.name", "Fixture")
        for name in ("harness.py", "production_preflight.py"):
            shutil.copyfile(Path(__file__).with_name(name), self.root / name)
        self.write("jobs/queue/old.yaml", "job_id: old\n")
        self.commit("base")
        self.base = self.git("rev-parse", "HEAD")

    def git(self, *args):
        return subprocess.check_output(["git", *args], cwd=self.root, text=True).strip()

    def write(self, path, content):
        p = self.root / path
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(content, encoding="utf-8")

    def commit(self, message):
        self.git("add", "-A")
        self.git("commit", "-qm", message)

    def spec(self):
        spec = json.loads(json.dumps(SPEC))
        spec["scope"] = ["jobs/queue/*.yaml"]
        self.write("docs/specs/portable/spec.json", json.dumps(spec))

    def ready(self):
        self.spec()
        self.commit("spec first")
        self.write(self.job, "job_id: demo\n")
        self.commit("job")

    def check(self, job=None, head=None):
        return subprocess.run([sys.executable, "-B", "production_preflight.py",
                               "--base", self.base,
                               "--head", head or self.git("rev-parse", "HEAD"),
                               "--job", job if job is not None else self.job],
                              cwd=self.root, capture_output=True, text=True)

    def test_actual_production_gate(self):
        self.ready()
        result = self.check()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("production preflight PASS", result.stdout)

    def test_missing_spec(self):
        self.write(self.job, "job_id: demo\n")
        self.commit("job first")
        self.assertNotEqual(self.check().returncode, 0)

    def test_late_spec(self):
        self.write(self.job, "job_id: demo\n")
        self.commit("job first")
        self.spec()
        self.commit("late spec")
        self.assertNotEqual(self.check().returncode, 0)

    def test_mixed_spec(self):
        self.spec()
        self.write(self.job, "job_id: demo\n")
        self.commit("mixed")
        self.assertNotEqual(self.check().returncode, 0)

    def test_scope(self):
        self.ready()
        self.write("outside.txt", "outside")
        self.commit("scope violation")
        self.assertNotEqual(self.check().returncode, 0)

    def test_unchanged_and_missing_job(self):
        self.ready()
        for job in ("jobs/queue/old.yaml", "jobs/queue/missing.yaml"):
            with self.subTest(job=job):
                self.assertNotEqual(self.check(job=job).returncode, 0)

    def test_invalid_path(self):
        self.ready()
        for job in ("jobs/../x.yaml", "/jobs/demo.yaml", "jobs/queue/*.yaml"):
            with self.subTest(job=job):
                self.assertNotEqual(self.check(job=job).returncode, 0)

    def test_stale_commit(self):
        self.ready()
        self.assertNotEqual(self.check(head=self.base).returncode, 0)

    def test_modified_job(self):
        self.ready()
        self.write(self.job, "job_id: changed\n")
        self.assertNotEqual(self.check().returncode, 0)

    @unittest.skipIf(os.name == "nt", "symlink privileges vary on Windows")
    def test_symlink_job(self):
        self.spec()
        self.commit("spec first")
        (self.root / self.job).symlink_to("old.yaml")
        self.commit("link")
        self.assertNotEqual(self.check().returncode, 0)

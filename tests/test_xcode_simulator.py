"""Simulator handoff tests use local Git fixtures and no provider or Xcode calls."""

import io
import json
from pathlib import Path
import subprocess
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch
import uuid

SCRIPTS = Path(__file__).resolve().parents[1] / "plugins/acp/skills/acp-control-plane/scripts"
sys.path.insert(0, str(SCRIPTS))
import xcode_simulator as sim


class HandoffTests(unittest.TestCase):
    def setUp(self):
        scratch = tempfile.TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        self.root = Path(scratch.name).resolve() / "worker"
        self.root.mkdir()
        self.job = self.root.parent / "job"
        self.edit = self.root / "tracked"
        self.edit.write_text("before\n")
        (self.root / ".gitignore").write_text(".acp/\nignored\n")
        sim.git(self.root, "init", "-q")
        sim.git(self.root, "add", ".")
        sim.git(self.root, "-c", "user.name=Fixture", "-c", "user.email=test@example.org",
                "commit", "-qm", "base", "--no-gpg-sign")
        self.edit.write_text("reviewed\n")
        (self.root / "ignored").write_text("worker only\n")
        self.digest = sim.snapshot(self.root)[2]
        self.options = SimpleNamespace(worktree=self.root, job=self.job, reviewed=self.digest)
        self.path = sim.marker(self.root, self.job)
        self.path.parent.mkdir()
        self.path.write_text(uuid.uuid4().hex + " " + self.digest)
        output = patch.object(sys, "stdout", io.StringIO())
        output.start()
        self.addCleanup(output.stop)

    def test_worker_accepts_only_matching_private_snapshot(self):
        self.path.unlink()
        with subprocess.Popen([sys.executable, "-I", str(SCRIPTS / "xcode_simulator.py"),
                               "request", "--job", str(self.job), "--timeout", "15"],
                              cwd=self.root, stdout=subprocess.PIPE) as worker:
            try:
                review = subprocess.check_output(
                    [sys.executable, "-I", str(SCRIPTS / "xcode_simulator.py"), "inspect",
                     "--worktree", str(self.root), "--job", str(self.job), "--timeout", "5"])
                self.assertIn(self.digest.encode(), review)
                with patch.object(sim, "run_test", return_value={"passed": True}):
                    self.assertEqual(sim.host(self.options), 0)
                data = json.loads(worker.communicate(timeout=5)[0])
                self.assertEqual(worker.returncode, 0)
            finally:
                if worker.poll() is None:
                    worker.kill()
        self.assertEqual(data["digest"], self.digest)
        self.assertEqual((self.job / "source/tracked").read_text(), "reviewed\n")
        self.assertFalse((self.job / "source/ignored").exists())
        self.assertFalse(self.path.exists())
        with self.assertRaises(ValueError):
            sim.host(self.options)

    def test_refuse_different_review_or_untracked_file_before_testing(self):
        with patch.object(sim, "run_test") as run:
            self.options.reviewed = "0" * 64
            with self.assertRaisesRegex(ValueError, "reviewed"):
                sim.host(self.options)
            self.options.reviewed = self.digest
            (self.root / "untracked").touch()
            with self.assertRaisesRegex(ValueError, "untracked"):
                sim.host(self.options)
            run.assert_not_called()
        self.assertFalse(self.job.exists())

    def test_changed_worktree_cannot_produce_a_pass(self):
        def change(options, source):
            self.edit.write_text("different\n")
            return {"passed": True}
        with patch.object(sim, "run_test", side_effect=change):
            self.assertEqual(sim.host(self.options), 1)
        self.assertFalse(json.loads((self.job / "result.json").read_text())["passed"])

    def test_timeout_removes_only_its_own_request(self):
        self.path.unlink()
        with patch.dict(sim.os.environ), patch.object(sim, "time") as clock:
            clock.monotonic.side_effect = [0, 10]
            with self.assertRaises(TimeoutError):
                sim.request(self.root, self.job, 5)
        self.assertFalse(self.path.exists())
        self.assertFalse(self.job.exists())

    def test_reject_stale_receipt_and_clean_up_marker(self):
        self.path.unlink()

        def respond(_):
            self.job.mkdir()
            (self.job / "result.json").write_text(json.dumps({
                "nonce": "stale", "digest": self.digest, "worktree": str(self.root), "passed": True,
            }))

        with patch.dict(sim.os.environ), patch.object(sim, "time") as clock:
            clock.monotonic.return_value = 0
            clock.sleep.side_effect = respond
            with self.assertRaisesRegex(ValueError, "stale"):
                sim.request(self.root, self.job, 5)
        self.assertFalse(self.path.exists())


class ResultTests(unittest.TestCase):
    def test_only_a_nonempty_success_on_the_requested_simulator_passes(self):
        with tempfile.TemporaryDirectory() as scratch, patch.dict(sim.os.environ, clear=True):
            source = Path(scratch).resolve()
            (source / "App.xcodeproj").mkdir()
            options = SimpleNamespace(project="App.xcodeproj", scheme="App", device=uuid.uuid4(),
                                      only_testing=None, seed=None, timeout=1)
            for name, changes, status in (
                ("success", {}, 0), ("failure", {"failedTests": 1}, 0),
                ("empty", {"passedTests": 0}, 0), ("skipped", {"skippedTests": 1}, 0),
                ("exit", {}, 65), ("bad-summary", {"result": "Failed"}, 0),
                ("wrong-device", {"devicesAndConfigurations": [{"device": {
                    "platform": "iOS Simulator", "deviceId": str(uuid.uuid4())}}]}, 0),
                ("missing", {}, 0),
            ):
                options.job = source / name
                options.job.mkdir()
                if name != "missing":
                    (options.job / "tests.xcresult").mkdir()
                summary = dict(passedTests=1, skippedTests=0, failedTests=0, result="Passed",
                               devicesAndConfigurations=[{"device": {
                                   "platform": "iOS Simulator", "deviceId": str(options.device)}}])
                summary.update(changes)
                with self.subTest(name=name), patch.object(subprocess, "Popen") as process, \
                        patch.object(subprocess, "check_output", return_value=json.dumps(summary)):
                    process.return_value.__enter__.return_value.returncode = status
                    if name in ("wrong-device", "missing"):
                        with self.assertRaises(ValueError):
                            sim.run_test(options, source)
                    else:
                        self.assertEqual(sim.run_test(options, source)["passed"], name == "success")


if __name__ == "__main__":
    unittest.main()

"""Exercise the installed read-only command without a daemon, credentials or providers."""

import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
import uuid


HELPER = Path(__file__).resolve().parents[1] / "plugins/acp/skills/acp-control-plane/scripts/audit_recovery.py"


class AuditRecovery(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        self.reviewer = {"provider": "claude", "model": "opus", "effort": "medium"}
        expected = {"reviewer": self.reviewer}
        self.request = {
            "task": {"id": "audit-" + str(uuid.uuid4()), "title": "private title",
                     "description": "Inspect the selected revision.", "files": [], "acceptance": ["report"]},
            "selection": {"baseRef": "first", "target": {"kind": "revision", "revision": "second"}},
            "reviewer": self.reviewer,
            "expectedChecks": expected,
        }
        self.preflight = {
            "preflightVersion": 1, "auditOptionsVersion": 1, "mode": "audit", "selection": "auditReviewer", "blocked": False,
            "workers": [{"role": "reviewer", "assignment": self.reviewer}],
            "expectedChecks": expected,
        }
        self.execution = {
            "mode": "audit", "auditSelection": self.request["selection"], "guardedAudit": True,
            "steps": {"verify": False, "review": True},
            "assignments": {"reviewer": self.reviewer, "builder": {"provider": "claude", "model": "sonnet"}},
        }
        self.run = {"runId": str(uuid.uuid4()), "task": self.request["task"], "execution": self.execution,
                    "repoRoot": "/repo", "stateDir": "/state"}
        self.status = {"historyIncomplete": False, "skippedEventLines": 0, "incompatibleEventLines": 0,
                       "stateDir": "/state", "runs": [self.run]}

    def invoke(self, ok, check=False, raw=None):
        args = [sys.executable, str(HELPER), "check" if check else "recover"]
        for name, data in [("request", self.request), ("preflight", self.preflight)]:
            path = self.root / name
            path.write_text(json.dumps(data))
            args.append(str(path))
        if not check:
            args.extend(["/repo", "/state"])
        result = subprocess.run(args, input=raw if raw is not None else json.dumps(self.status),
                                capture_output=True, text=True, timeout=10)
        self.assertEqual(result.returncode, 0 if ok else 2, result.stderr)
        self.assertNotIn("private title", result.stdout + result.stderr)
        payload = json.loads(result.stdout)
        if not ok:
            self.assertEqual(payload["action"], "hold")
            self.assertNotIn("runId", payload)
        return payload

    def test_new_id(self):
        cmd = [sys.executable, str(HELPER), "new-id"]
        ids = [subprocess.check_output(cmd, text=True, timeout=10).strip() for _ in range(2)]
        self.assertNotEqual(*ids)
        for value in ids:
            self.assertEqual(value[:6], "audit-")
            self.assertEqual(uuid.UUID(value[6:]).version, 4)

    def test_only_returns_identity_for_polling(self):
        self.assertEqual(self.invoke(True, check=True)["action"], "matchedPreflight")
        self.assertEqual(self.invoke(True), {"action": "inspect", "runId": self.run["runId"]})

    def test_saved_team_preserves_enabled_checks(self):
        del self.request["reviewer"]
        self.preflight["selection"] = "savedTeam"
        self.preflight["workers"].append({"role": "security", "assignment": self.reviewer})
        self.request["expectedChecks"]["security"] = self.reviewer
        self.execution["steps"]["security"] = True
        self.execution["assignments"]["security"] = self.reviewer
        self.invoke(True)
        self.execution["steps"]["security"] = False
        self.invoke(False)

    def test_changed_checks_must_be_resolved_before_submission(self):
        self.request["expectedChecks"] = {}
        self.invoke(False, check=True)
        del self.request["expectedChecks"]
        self.invoke(False, check=True)

    def test_legacy_plain_saved_team(self):
        del self.request["reviewer"]
        del self.request["expectedChecks"]
        del self.preflight["auditOptionsVersion"]
        del self.preflight["expectedChecks"]
        del self.execution["guardedAudit"]
        self.preflight["selection"] = "savedTeam"
        self.invoke(True)

    def test_only_guarded_immutable_no_match_can_reach_host_replay_checks(self):
        self.status["runs"] = []
        target = self.request["selection"]["target"]
        self.request["selection"]["baseRef"] = "a" * 40
        self.invoke(False)
        target["revision"] = "b" * 40
        self.assertEqual(self.invoke(True), {"action": "verifyReplayConditions"})
        self.status["historyIncomplete"] = True
        self.invoke(False)
        self.status["historyIncomplete"] = False
        self.status["runs"] = {}
        self.invoke(False)
        self.status["runs"] = [dict(self.run, repoRoot="/other", task={"id":"other"})]
        self.invoke(False)
        self.status["runs"] = []
        self.request["selection"]["target"] = {"kind": "workingTree"}
        self.invoke(False)

    def test_older_or_blocked_owner_never_silently_selects_saved_team(self):
        for changes in [{"blocked": True}, {"selection": "savedTeam"}, {"mode": "build"},
                        {"workers": []}, {"workers": self.preflight["workers"] * 2},
                        {"workers": [{"role": "reviewer", "assignment": dict(self.reviewer, effort="high")}]},
                        {"workers": [{"role": "builder", "assignment": self.reviewer}]}]:
            with self.subTest(changes=changes):
                original = self.preflight
                self.preflight = dict(original, **changes)
                self.invoke(False, check=True)
                self.preflight = original

    def test_visual_scope_is_bound_and_requires_a_capable_owner(self):
        self.request["inspectImages"] = True
        self.invoke(False)
        self.execution["inspectImages"] = True
        self.invoke(True)
        del self.request["inspectImages"]
        self.invoke(False)
        del self.preflight["auditOptionsVersion"]
        self.invoke(False, check=True)

    def test_unknown_ambiguous_and_damaged_history(self):
        for changes in [{"runs": []}, {"runs": [self.run, dict(self.run, runId=str(uuid.uuid4()))]},
                        {"historyIncomplete": True}, {"incompatibleEventLines": 1},
                        {"skippedEventLines": 1}, {"stateDir": "/another"}]:
            with self.subTest(changes=changes):
                original = self.status
                self.status = dict(original, **changes)
                self.invoke(False)
                self.status = original

    def test_changed_request_team_or_repository(self):
        for changes in [{"repoRoot": "/another"}, {"stateDir": "/another"}, {"runId": "invalid"},
                        {"task": dict(self.run["task"], title="other")},
                        {"execution": dict(self.execution, auditSelection={})},
                        {"execution": dict(self.execution, mode="build")},
                        {"execution": dict(self.execution, guardedAudit=False)},
                        {"execution": dict(self.execution, assignments={})},
                        {"execution": dict(self.execution, leadOwnerRunId=str(uuid.uuid4()))}]:
            with self.subTest(changes=changes):
                self.status["runs"] = [dict(self.run, **changes)]
                self.invoke(False)

    def test_no_guess_on_malformed_input_or_reused_free_form_id(self):
        self.invoke(False, raw='{"runs":')
        self.invoke(False, raw='{"runs":[],' + json.dumps(self.status)[1:])
        self.request["task"]["id"] = "audit-1"
        self.invoke(False)


if __name__ == "__main__":
    unittest.main()

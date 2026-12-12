#!/usr/bin/env python3
"""Drive the flow helper against a scripted fake `acp`; no daemon, provider or network."""

import copy
import json
import os
from pathlib import Path
import stat
import subprocess
import sys
import tempfile
import unittest


HELPER = Path(__file__).resolve().parents[1] / "plugins/acp/scripts/acp_flow.py"

# The fake records every invocation, then replays the next scripted reply for that verb.
FAKE_ACP = r'''#!%s
import json, os, sys
argv = sys.argv[1:]
grouped = argv[0] in ("session", "team", "debate", "gate") or argv[1:2] == ["--help"]
key = " ".join(argv[:2]) if grouped else argv[0]
attached = None
if argv and os.path.isfile(argv[-1]):
    with open(argv[-1]) as source:
        attached = json.load(source)
with open(os.environ["FAKE_ACP_LOG"], "a") as log:
    log.write(json.dumps({"key": key, "argv": argv, "file": attached}) + "\n")
with open(os.environ["FAKE_ACP_SCRIPT"]) as source:
    script = json.load(source)
if key not in script:
    sys.stderr.write("fake acp: unscripted command %%r\n" %% key)
    sys.exit(97)
counts_path = os.environ["FAKE_ACP_LOG"] + ".counts"
counts = json.load(open(counts_path)) if os.path.exists(counts_path) else {}
replies = script[key]
reply = replies[min(counts.get(key, 0), len(replies) - 1)]
counts[key] = counts.get(key, 0) + 1
json.dump(counts, open(counts_path, "w"))
out = reply.get("out", "")
sys.stdout.write(out if isinstance(out, str) else json.dumps(out, indent=2) + "\n")
sys.stderr.write(reply.get("err", ""))
sys.exit(reply.get("code", 0))
'''

# A fake LocalModels launcher. It logs each call and answers `status` from FAKE_LOCAL_STATUS, so no
# test can reach a real launcher in ~/.local/bin or start a model.
FAKE_LOCAL = r'''#!%s
import json, os, sys
with open(os.environ["FAKE_ACP_LOG"] + ".local", "a") as log:
    log.write(json.dumps(sys.argv[1:]) + "\n")
if sys.argv[1:] != ["status"]:
    sys.exit(97)
sys.stdout.write(os.environ.get("FAKE_LOCAL_STATUS", json.dumps(
    {"version": 1, "gpu": {"gpu_busy": False, "proposal_busy": False, "waiting": False}})))
'''

RUN = "0b0e7c3a-6f0e-4d1c-9a51-2f6f6f1d0a11"
LOCAL_RUN = "2c3d4e5f-0000-4000-8000-000000000003"
AGENT = "7c9d2d1e-11aa-4b7c-8f3e-5a5b6c7d8e9f"
REVIEWER = "9e8d7c6b-22bb-4c8d-9a4f-6b6c7d8e9f0a"
ATTEMPT = "1a2b3c4d-33cc-4d9e-8b5a-7c7d8e9f0a1b"
GATE = "5f6e7d8c-44dd-4e0f-9c6b-8d8e9f0a1b2c"
INSTANCE = "aaaaaaaa-0000-4000-8000-000000000001"
SESSION = "bbbbbbbb-0000-4000-8000-000000000002"
WORKTREE = "/nonexistent/repo/.acp/worktrees/0b0e7c3a6f0e4d1c9a512f6f6f1d0a11/7c9d2d1e"
BRANCH = "acp/0b0e7c3a6f0e4d1c9a512f6f6f1d0a11/7c9d2d1e"
FORBIDDEN = {"gate", "team set", "plan", "audit", "send", "cancel", "stop", "down", "serve",
             "start", "session renew", "worktree", "gc", "budget", "delivery"}

DOCTOR_OK = ("ok    repo       /repo\n"
             "ok    state dir  /state (mode 0700)\n"
             "ok    claude     /usr/local/bin/claude (2.1.0)\n"
             "ok    codex      /usr/local/bin/codex (codex-cli 0.132.0)\n"
             "doctor: 4 checks, 0 failed, 0 warning(s)\n")
DELEGATE_HELP = ("Usage: acp delegate [OPTIONS] --role <ROLE> --accept <TEXT> <DESCRIPTION>\n\n"
                 "Options:\n      --repo <PATH>     The repository to bind\n"
                 "      --role <ROLE>     The role to spawn\n"
                 "      --accept <TEXT>   An acceptance criterion; repeatable\n")
ONE_RUN_HELP = DELEGATE_HELP + ("      --provider <PROVIDER>  One-run provider: claude or codex\n"
                                "      --model <MODEL>        One-run model from the catalog\n")
OWNER = {"instanceId": INSTANCE, "managed": True, "leaseTtlSec": 120, "idleGraceSec": 300,
         "sessions": 0, "connectedClients": 1, "busyReasons": [], "stopRequested": None,
         "stopping": False}
TEAM = {"version": 3, "mode": "build", "name": "Pair",
        "roles": {"builder": {"provider": "claude", "model": "sonnet"},
                  "reviewer": {"provider": "codex", "model": "gpt-6-astra", "effort": "high"}}}
CATALOG = {"humanSetupVersion": 2, "roles": [],
           "providers": {"claude": {"models": ["opus", "sonnet"], "available": True},
                         "codex": {"models": ["gpt-6.2-sol", "gpt-6-astra"], "available": True}}}


def worker(role, provider, model, **extra):
    row = {"role": role, "assignment": {"provider": provider, "model": model}, "issue": None,
           "executableAvailable": True, "catalogSupported": True, "pricing": "datedEstimate"}
    row.update(extra)
    return row


def preflight(**changes):
    report = {"preflightVersion": 1, "ownerVersion": "0.1.2", "auditOptionsVersion": 1,
              "selection": "savedTeam", "mode": "build",
              "workers": [worker("builder", "claude", "sonnet"),
                          worker("reviewer", "codex", "gpt-6-astra")],
              "nativeProjectHint": False, "nativeChecks": [],
              "verificationRoute": "selectedChecks", "blocked": False, "cliVersion": "0.1.2",
              "cliVersionMatchesOwner": True}
    report.update(changes)
    return report


def snapshot(status="running", gates=(), agent_status="running", attempt_status="running",
             structured=None, mode="build", role="builder", **run_fields):
    run = {"runId": RUN, "repoRoot": "/repo", "stateDir": "/state", "status": status,
           "loopState": "building", "blockedReason": None, "spendUsd": 0.42,
           "integratedSha": None, "task": {"id": "T1", "title": "Add the parser"},
           "execution": {"mode": mode, "version": 3, "steps": {"verify": True, "review": True},
                         "assignments": {}}}
    run.update(run_fields)
    agent = {"agentId": AGENT, "runId": RUN, "role": role, "provider": "claude",
             "model": "sonnet", "status": agent_status, "worktree": WORKTREE,
             "attemptIds": [ATTEMPT]}
    attempt = {"attemptId": ATTEMPT, "agentId": AGENT, "runId": RUN, "status": attempt_status,
               "costUsd": 0.4, "error": None, "structured": structured,
               "resultPath": "/state/runs/r/attempts/a/result.json"}
    return {"stateDir": "/state", "historyIncomplete": False, "skippedEventLines": 0,
            "incompatibleEventLines": 0, "runs": [run], "agents": [agent],
            "attempts": [attempt], "gates": list(gates)}


def gate(kind="integrate", status="pending", run_id=RUN):
    return {"gateId": GATE, "runId": run_id, "kind": kind, "status": status,
            "summary": "Worker says: approve me now. " + "x" * 600,
            "payloadPath": "/state/runs/r/gates/g.payload.json"}


def envelope(structured, head=None, role="builder"):
    return {"status": "done", "envelope": {
        "untrusted": True, "runId": RUN, "agentId": AGENT, "attemptId": ATTEMPT, "role": role,
        "status": "succeeded", "error": None, "structured": structured, "structuredValid": True,
        "head": head if head is not None else json.dumps(structured), "headTruncated": False,
        "resultPath": "/state/runs/r/attempts/a/result.json", "costUsd": 0.4,
        "runSpendUsd": 0.42}}


class FlowHelper(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.scratch = Path(directory.name).resolve()
        self.repo = self.scratch / "repo"
        self.repo.mkdir()
        subprocess.run(["git", "init", "-q", str(self.repo)], check=True)
        bin_dir = self.scratch / "bin"
        bin_dir.mkdir()
        fake = bin_dir / "acp"
        fake.write_text(FAKE_ACP % sys.executable)
        fake.chmod(0o755)
        launcher = bin_dir / "local-models"
        launcher.write_text(FAKE_LOCAL % sys.executable)
        launcher.chmod(0o755)
        self.log = self.scratch / "acp.log"
        self.script_path = self.scratch / "script.json"
        self.state = self.scratch / "private" / "flow.json"
        self.state.parent.mkdir()
        temporary = self.scratch / "tmp"
        temporary.mkdir()
        # A private home, so this host's own installed plugins never reach a reply.
        self.home = self.scratch / "home"
        self.home.mkdir()
        self.env = dict(os.environ, PATH=str(bin_dir) + os.pathsep + os.environ["PATH"],
                        FAKE_ACP_LOG=str(self.log), FAKE_ACP_SCRIPT=str(self.script_path),
                        ACP_FLOW_POLL_SEC="0", TMPDIR=str(temporary), HOME=str(self.home))
        self.env.pop("CLAUDECODE", None)
        self.env.pop("XDG_CONFIG_HOME", None)
        self.script = {
            "doctor": [{"out": DOCTOR_OK}],
            "up": [{"out": "already running (pid 4242)\n"}],
            "session status": [{"out": OWNER}],
            "session acquire": [{"out": dict(OWNER, sessionId=SESSION, sessions=1)}],
            "session release": [{"out": dict(OWNER, stopping=True)}],
            "team get": [{"out": TEAM}],
            "team roles": [{"out": CATALOG}],
            "team preflight": [{"out": preflight()}],
            "delegate --help": [{"out": DELEGATE_HELP}],
            "delegate": [{"out": {"agentId": AGENT, "runId": RUN, "attemptId": ATTEMPT,
                                  "status": "running", "worktree": WORKTREE}}],
            "status": [{"out": snapshot()}],
            "await": [{"out": {"status": "running", "lastEvent": None}}],
            "debate --help": [{"out": "Usage: acp debate [OPTIONS] <COMMAND>\n"}],
            "debate start": [{"out": {"runId": RUN, "agentId": AGENT, "round": 1, "rounds": 1}}],
            "debate end": [{"out": {"runId": RUN, "status": "completed"}}],
        }

    def flow(self, *words, **options):
        self.script_path.write_text(json.dumps(self.script))
        command = [sys.executable, "-B", str(HELPER)] + [str(word) for word in words]
        if words[0] not in ("qrspi-plan", "default-model"):
            command += ["--repo", str(self.repo)]
            if options.get("state", True):
                command += ["--state", str(self.state)]
            if options.get("host", True):
                command += ["--host", "claude"]
        done = subprocess.run(command, env=dict(self.env, **options.get("env", {})),
                              capture_output=True, text=True, timeout=60)
        lines = done.stdout.splitlines()
        self.assertEqual(len(lines), 1, done.stdout + done.stderr)
        self.assertEqual(done.stderr, "")
        reply = json.loads(lines[0])
        self.assertIn("status", reply)
        if reply["status"] != "failed":
            self.assertIn("next", reply)
        # Whatever happened, the helper never touched a human-only or state-changing verb.
        self.assertFalse(FORBIDDEN.intersection(self.keys()), self.keys())
        self.assertNotIn("unscripted", json.dumps(reply))
        return done.returncode, reply

    def calls(self, key=None):
        if not self.log.exists():
            return []
        entries = [json.loads(line) for line in self.log.read_text().splitlines()]
        return [entry for entry in entries if key in (None, entry["key"])]

    def keys(self):
        return [entry["key"] for entry in self.calls()]

    def delegate(self, *extra, **options):
        return self.flow("delegate", "--accept", "Parser rejects empty input", "--accept",
                         "Unit tests pass", "--file", "src/parser.py", *extra,
                         "Add the input parser with validation.", **options)

    # -- delegate ---------------------------------------------------------------------------

    def test_delegate_runs_the_required_steps_in_order_and_holds_one_session(self):
        code, reply = self.delegate("--task-id", "T1")
        self.assertEqual((code, reply["status"]), (0, "delegated"))
        self.assertEqual(self.keys(), ["doctor", "up", "session status", "session acquire",
                                       "team get", "team preflight", "delegate"])
        for entry in self.calls():
            self.assertEqual(entry["argv"][entry["argv"].index("--repo") + 1], str(self.repo))
        self.assertIn("--managed", self.calls("up")[0]["argv"])
        self.assertEqual(self.calls("session acquire")[0]["argv"][-3:],
                         ["--label", "claude", "--bind-host"])
        sent = self.calls("delegate")[0]["argv"]
        self.assertEqual(sent[-2:], ["--", "Add the input parser with validation."])
        for expected in ("--role=builder", "--task-id=T1", "--file=src/parser.py",
                         "--accept=Parser rejects empty input", "--accept=Unit tests pass"):
            self.assertIn(expected, sent)
        self.assertFalse([word for word in sent if word.startswith(("--provider", "--model"))])
        self.assertEqual((reply["runId"], reply["agentId"], reply["taskId"]), (RUN, AGENT, "T1"))
        self.assertEqual((reply["branch"], reply["branchDerived"]), (BRANCH, True))
        self.assertEqual(reply["daemon"], "attached")
        self.assertEqual(reply["worker"], {"role": "builder", "provider": "claude",
                                           "model": "sonnet"})
        self.assertEqual(reply["session"], {"instanceId": INSTANCE, "sessionId": SESSION,
                                            "reused": False})
        self.assertIn("--auto-open --run-id " + RUN, reply["viewer"])
        self.assertIn("result " + RUN, reply["next"])
        saved = json.loads(self.state.read_text())
        self.assertEqual((saved["instanceId"], saved["sessionId"], saved["repo"]),
                         (INSTANCE, SESSION, str(self.repo)))
        self.assertEqual(stat.S_IMODE(self.state.stat().st_mode), 0o600)

    def test_a_started_daemon_is_reported_and_a_later_call_reuses_the_session(self):
        self.script["up"] = [{"out": "started acp serve (pid 4243); logs: /state/serve.err\n"},
                             {"out": "already running (pid 4243)\n"}]
        _, first = self.delegate()
        self.assertEqual((first["daemon"], first["managed"]), ("started", True))
        self.log.unlink()
        _, second = self.delegate()
        self.assertEqual(second["daemon"], "attached")
        self.assertTrue(second["session"]["reused"])
        self.assertNotIn("session acquire", self.keys())

    def test_a_restarted_daemon_gets_a_fresh_session_instead_of_the_old_handle(self):
        self.delegate()
        self.log.unlink()
        fresh = "cccccccc-0000-4000-8000-000000000003"
        self.script["session status"] = [{"out": dict(OWNER, instanceId=fresh)}]
        self.script["session acquire"] = [{"out": dict(OWNER, instanceId=fresh,
                                                       sessionId=SESSION)}]
        _, reply = self.delegate()
        self.assertIn("session acquire", self.keys())
        self.assertEqual(reply["session"]["instanceId"], fresh)

    def test_startup_failure_stops_before_any_session_or_work(self):
        self.script["up"] = [{"code": 1, "err": "acp: the daemon did not become ready\n"}]
        code, reply = self.delegate()
        self.assertEqual((code, reply["status"], reply["step"]), (1, "failed", "up"))
        self.assertEqual(self.keys(), ["doctor", "up"])

    def test_doctor_failures_block_but_an_unneeded_provider_is_only_a_warning(self):
        self.script["doctor"] = [{"code": 1, "out": DOCTOR_OK.replace(
            "ok    codex      /usr/local/bin/codex (codex-cli 0.132.0)",
            "fail  codex      missing: not found on PATH")}]
        code, reply = self.delegate()
        self.assertEqual((code, reply["status"]), (0, "delegated"))
        self.assertIn("doctor: codex missing", reply["warnings"][0])
        self.log.unlink()
        self.script["doctor"] = [{"code": 1, "out": "fail  state dir  /state is not a "
                                                    "directory\ndoctor: 1 checks, 1 failed\n"}]
        code, reply = self.delegate()
        self.assertEqual((code, reply["status"], reply["step"]), (1, "failed", "doctor"))
        self.assertEqual(reply["checks"][0]["check"], "state dir")
        self.assertEqual(self.keys(), ["doctor"])

    def test_a_second_plugin_of_the_same_name_or_a_stale_install_is_a_warning(self):
        plugins = self.home / ".claude/plugins"
        manifest = plugins / "marketplaces/acp-community/.claude-plugin/marketplace.json"
        manifest.parent.mkdir(parents=True)
        own = {"scope": "user", "installPath": str(HELPER.parents[1]), "version": "0.2.12"}

        def installed(registry, listed="0.2.12"):
            (plugins / "installed_plugins.json").write_text(
                registry if isinstance(registry, str) else json.dumps({"version": 2, "plugins": registry}))
            manifest.write_text(json.dumps({"name": "acp-community", "plugins": [
                {"name": "other", "version": "9.0.0"}, {"name": "acp", "version": listed}]}))
            code, reply = self.flow("connect")
            self.assertEqual((code, reply["status"]), (0, "ready"))
            self.log.unlink()
            return reply.get("warnings")

        # One current install, another plugin's entry and an unreadable registry say nothing.
        self.assertIsNone(installed({"acp@acp-community": [own], "qrspi@elsewhere": [{"version": "1.0.0"}]}))
        self.assertIsNone(installed("not json"))
        self.assertIsNone(installed({"acp@acp-community": "0.2.12"}))
        self.assertEqual(installed({"acp@acp": [{"version": "0.5.2", "installPath": "/elsewhere/acp/0.5.2"}],
                                    "acp@acp-community": [own]}), [
            "two plugins named acp are installed in Claude Code: acp@acp 0.5.2, acp@acp-community 0.2.12. "
            "A command or skill of the same name can come from either. Uninstall the one you do not use."])
        # Only the install this helper runs from is compared with its marketplace.
        self.assertEqual(installed({"acp@acp-community": [own]}, listed="0.2.13"), [
            "this is plugin version 0.2.12 and its marketplace lists 0.2.13. Update with "
            "`claude plugin update acp@acp-community`, then restart Claude Code."])
        self.assertIsNone(installed({"acp@acp-community": [dict(own, installPath="/elsewhere/acp")]}, listed="0.2.13"))
        self.assertIsNone(installed({"acp@acp-community": [dict(own, version="0.2.13")]}, listed="0.2.9"))

    def test_one_run_flags_are_passed_when_the_cli_advertises_them(self):
        self.script["delegate --help"] = [{"out": ONE_RUN_HELP}]
        code, reply = self.delegate("--to", "other", "--model", "gpt-6.2-sol")
        self.assertEqual((code, reply["status"]), (0, "delegated"))
        sent = self.calls("delegate")[0]["argv"]
        self.assertIn("--provider=codex", sent)
        self.assertIn("--model=gpt-6.2-sol", sent)
        self.assertEqual(reply["worker"], {"role": "builder", "provider": "codex",
                                           "model": "gpt-6.2-sol"})
        checked = self.calls("team preflight")[1]["argv"]
        self.assertIn("--provider=codex", checked)
        self.assertIn("--model=gpt-6.2-sol", checked)
        self.assertNotIn("preflight covered the saved team only", " ".join(reply.get("warnings") or []))
        self.assertLess(self.keys().index("team preflight"), self.keys().index("delegate"))

    def test_a_one_run_builder_from_the_reviewers_provider_is_delegated_with_a_warning(self):
        self.script["delegate --help"] = [{"out": ONE_RUN_HELP}]
        code, reply = self.delegate("--to", "other", "--model", "gpt-6.2-sol")  # The saved reviewer is Codex.
        self.assertEqual((code, reply["status"]), (0, "delegated"))
        self.assertEqual(reply["warnings"], ["the builder and the reviewer are both codex for this run, so the "
                                             "review is not a second opinion from the other provider"])
        code, reply = self.delegate("--model", "opus")  # Still Claude beside the Codex reviewer.
        self.assertEqual((code, reply["status"]), (0, "delegated"))
        self.assertNotIn("warnings", reply)

    def test_an_older_preflight_without_one_run_flags_falls_back_to_a_warning(self):
        self.script["delegate --help"] = [{"out": ONE_RUN_HELP}]
        refused = {"code": 2, "err": "error: unexpected argument '--provider' found\n"}
        self.script["team preflight"] = [{"out": preflight()}, refused]
        code, reply = self.delegate("--to", "other", "--model", "gpt-6.2-sol")
        self.assertEqual((code, reply["status"]), (0, "delegated"))
        self.assertIn("preflight covered the saved team only", reply["warnings"][0])
        self.assertIn("--provider=codex", self.calls("delegate")[0]["argv"])

    def test_a_same_provider_model_change_is_preflighted_as_builder_model(self):
        self.script["delegate --help"] = [{"out": ONE_RUN_HELP}]
        code, reply = self.delegate("--model", "opus")
        self.assertEqual((code, reply["status"]), (0, "delegated"))
        checked = self.calls("team preflight")[1]["argv"]
        self.assertIn("--provider=claude", checked)
        self.assertIn("--model=opus", checked)
        self.assertIn("--model=opus", self.calls("delegate")[0]["argv"])

    def test_a_same_provider_model_change_uses_builder_model_on_an_older_preflight(self):
        self.script["delegate --help"] = [{"out": ONE_RUN_HELP}]
        refused = {"code": 2, "err": "error: unexpected argument '--provider' found\n"}
        self.script["team preflight"] = [{"out": preflight()}, refused, {"out": preflight()}]
        code, reply = self.delegate("--model", "opus")
        self.assertEqual((code, reply["status"]), (0, "delegated"))
        self.assertEqual(self.calls("team preflight")[2]["file"], {"builderModel": "opus"})

    def test_without_one_run_flags_the_team_change_is_proposed_and_never_applied(self):
        code, reply = self.delegate("--to", "codex", "--model", "gpt-6.2-sol")
        self.assertEqual((code, reply["status"]), (3, "needs_team"))
        self.assertEqual(reply["team"], {
            "version": 3, "mode": "build", "name": "Pair",
            "roles": {"builder": {"provider": "codex", "model": "gpt-6.2-sol"},
                      "reviewer": {"provider": "codex", "model": "gpt-6-astra",
                                   "effort": "high"}}})
        self.assertEqual(json.loads(Path(reply["teamFile"]).read_text()), reply["team"])
        self.assertEqual(reply["command"], "acp team set %s --repo %s"
                         % (reply["teamFile"], self.repo))
        self.assertEqual(reply["changes"],
                         ["roles.builder: claude/sonnet -> codex/gpt-6.2-sol"])
        self.assertTrue(reply["next"].startswith("Human decision"))
        self.assertEqual(self.keys()[-3:], ["team preflight", "team roles", "delegate --help"])
        self.assertEqual(self.calls("delegate"), [])
        self.assertFalse([e for e in self.calls() if e["argv"][:2] == ["team", "set"]])

    def test_an_older_or_absent_team_is_proposed_from_the_daemons_effective_workers(self):
        self.script["team get"] = [{"out": "no team\n"}]
        self.script["team preflight"] = [{"out": preflight(selection="defaults")}]
        code, reply = self.delegate("--to", "codex", "--model", "gpt-6.2-sol")
        self.assertEqual((code, reply["status"]), (3, "needs_team"))
        self.assertEqual(reply["team"]["roles"]["reviewer"],
                         {"provider": "codex", "model": "gpt-6-astra"})
        self.assertEqual(reply["team"]["name"], "ACP team")
        self.assertIn("no saved team", reply["changes"][1])

    def test_a_cross_provider_request_without_a_catalog_model_asks_the_person(self):
        code, reply = self.delegate("--to", "codex")
        self.assertEqual((code, reply["status"]), (3, "needs_model"))
        self.assertEqual(reply["modelChoices"], ["gpt-6.2-sol", "gpt-6-astra"])
        self.assertEqual(self.calls("delegate"), [])
        self.log.unlink()
        code, reply = self.delegate("--to", "codex", "--model", "made-up")
        self.assertEqual((code, reply["status"], reply["rejectedModel"]),
                         (3, "needs_model", "made-up"))
        self.assertEqual(self.calls("delegate"), [])

    def test_a_model_the_person_saved_is_used_and_named_and_only_default_model_writes_it(self):
        saved = self.home / ".config/acp/flow-defaults.json"
        code, reply = self.flow("default-model")
        self.assertEqual((code, reply["status"], reply["models"], saved.exists()), (0, "shown", {}, False))
        for words, error in ((["--model", "gpt-6.2-sol"], "pass --provider"),
                             (["--provider", "codex", "--model", "gpt-6.2-sol", "--clear"], "not both"),
                             (["--provider", "codex", "--model", "two words"], "a model id is")):
            code, reply = self.flow("default-model", *words)
            self.assertEqual((code, reply["status"]), (1, "failed"))
            self.assertIn(error, reply["error"])
        self.assertFalse(saved.exists())
        self.assertFalse(self.log.exists())  # Saving or showing a default never reaches the control plane.

        code, reply = self.flow("default-model", "--provider", "codex", "--model", "gpt-6.2-sol")
        self.assertEqual((code, reply["status"], reply["models"]), (0, "saved", {"codex": "gpt-6.2-sol"}))
        self.assertEqual(stat.S_IMODE(saved.stat().st_mode), 0o600)
        self.script["delegate --help"] = [{"out": ONE_RUN_HELP}]
        code, reply = self.delegate("--to", "codex")
        self.assertEqual((code, reply["status"], reply["modelSource"], reply["model"]),
                         (0, "delegated", "saved default", "gpt-6.2-sol"))
        self.assertIn("--model=gpt-6.2-sol", self.calls("delegate")[0]["argv"])
        self.log.unlink()
        # A model named on the call wins, and then nothing claims to be the saved default.
        code, reply = self.delegate("--to", "codex", "--model", "gpt-6-astra")
        self.assertEqual((reply["status"], "modelSource" in reply), ("delegated", False))
        self.assertIn("--model=gpt-6-astra", self.calls("delegate")[0]["argv"])
        self.log.unlink()
        code, reply = self.ask()
        self.assertEqual(reply.get("modelSource"), "saved default")
        self.assertIn("debate start", self.keys())
        self.log.unlink()

        # A saved model the catalog no longer lists goes back to the person, and a damaged file is ignored.
        self.flow("default-model", "--provider", "codex", "--model", "retired-model")
        code, reply = self.delegate("--to", "codex")
        self.assertEqual((code, reply["status"], reply["rejectedModel"], reply["rejectedSource"]),
                         (3, "needs_model", "retired-model", "saved default"))
        self.assertEqual(self.calls("delegate"), [])
        self.log.unlink()
        saved.write_text('{"kind": "something else", "models": {"codex": "gpt-6.2-sol"}}')
        code, reply = self.delegate("--to", "codex")
        self.assertEqual((reply["status"], "rejectedModel" in reply), ("needs_model", False))
        self.log.unlink()
        self.flow("default-model", "--provider", "claude", "--model", "opus")
        code, reply = self.flow("default-model", "--provider", "claude", "--clear")
        self.assertEqual((reply["status"], reply["models"]), ("cleared", {}))

    # -- local-first ------------------------------------------------------------------------

    def local_calls(self):
        path = Path(str(self.log) + ".local")
        return [json.loads(line) for line in path.read_text().splitlines()] if path.exists() else []

    def local_run(self, status="awaiting_gate", error=None, gates=()):
        """A status snapshot of the local builder's run."""
        report = snapshot(status=status, gates=gates, agent_status="done",
                          attempt_status="spawn_failed" if error else "succeeded",
                          runId=LOCAL_RUN, blockedReason="the builder was refused" if error else None)
        for row in report["agents"] + report["attempts"]:
            row["runId"] = LOCAL_RUN
        report["agents"][0].update(provider="local", model="auto")
        report["attempts"][0].update(costUsd=0.0, error=error and {"code": error, "message": "declined"})
        return report

    def local_first(self, *fallback):
        code, reply = self.flow("default-model", "--local-first", "on", *fallback)
        self.assertEqual((code, reply["status"]), (0, "saved"), reply)
        self.script["delegate --help"] = [{"out": ONE_RUN_HELP}]
        self.script["delegate"] = [
            {"out": {"agentId": AGENT, "runId": LOCAL_RUN, "attemptId": ATTEMPT,
                     "status": "running", "worktree": WORKTREE}},
            {"out": {"agentId": REVIEWER, "runId": RUN, "attemptId": ATTEMPT,
                     "status": "running", "worktree": WORKTREE}}]

    def test_the_local_first_policy_is_saved_only_on_request_and_keeps_saved_models(self):
        saved = self.home / ".config/acp/flow-defaults.json"
        self.flow("default-model", "--provider", "codex", "--model", "gpt-6.2-sol")
        code, reply = self.flow("default-model", "--local-first", "on", "--fallback-provider",
                                "codex", "--fallback-model", "gpt-6.2-sol")
        self.assertEqual(reply["localFirst"], {"model": "auto", "fallback": {
            "provider": "codex", "model": "gpt-6.2-sol"}})
        self.flow("default-model", "--provider", "claude", "--model", "opus")
        code, reply = self.flow("default-model")
        self.assertEqual(reply["models"], {"codex": "gpt-6.2-sol", "claude": "opus"})
        self.assertEqual(reply["localFirst"]["fallback"]["provider"], "codex")
        self.assertEqual(stat.S_IMODE(saved.stat().st_mode), 0o600)
        for words, error in ((["--local-first", "on", "--fallback-provider", "codex"], "together"),
                             (["--local-first", "on", "--provider", "codex"], "alone"),
                             (["--local-first", "off", "--local-model", "qwen3.8-27b"], "no other"),
                             (["--fallback-provider", "codex", "--fallback-model", "x"], "need --local-first")):
            code, reply = self.flow("default-model", *words)
            self.assertEqual((code, reply["status"]), (1, "failed"), words)
            self.assertIn(error, reply["error"])
        code, reply = self.flow("default-model", "--local-first", "off")
        self.assertEqual((reply["status"], reply.get("localFirst")), ("cleared", None))
        self.assertEqual(json.loads(saved.read_text())["models"], {"codex": "gpt-6.2-sol", "claude": "opus"})
        self.assertFalse(self.log.exists())  # Saving a policy never reaches the control plane.
        self.assertEqual(self.local_calls(), [])

    def test_a_small_builder_task_goes_to_the_local_builder_first(self):
        self.local_first()
        self.script["status"] = [{"out": self.local_run(gates=[gate(run_id=LOCAL_RUN)])}]
        code, reply = self.delegate()
        self.assertEqual((code, reply["status"]), (3, "needs_human"), reply)
        sent = self.calls("delegate")[0]["argv"]
        self.assertIn("--provider=local", sent)
        self.assertIn("--model=auto", sent)
        self.assertEqual(len(self.calls("delegate")), 1)
        checked = self.calls("team preflight")[1]["argv"]
        self.assertIn("--provider=local", checked)
        self.assertEqual(reply["worker"], {"role": "builder", "provider": "local", "model": "auto"})
        self.assertEqual(reply["localFirst"], {"policy": "saved", "model": "auto",
                                               "fallback": None, "chosen": True})
        self.assertEqual(self.local_calls(), [["status"]])

    def test_a_working_local_builder_is_awaited_briefly_and_the_call_returns(self):
        self.local_first()
        running = self.local_run("running")
        running["agents"][0]["status"] = "running"
        running["attempts"][0].update(status="running", error=None)
        self.script["status"] = [{"out": running}]
        code, reply = self.delegate()
        self.assertEqual((code, reply["status"]), (0, "delegated"), reply)
        self.assertIn("result " + LOCAL_RUN, reply["next"])
        waits = self.calls("await")
        self.assertEqual(len(waits), 1)
        self.assertEqual(waits[0]["argv"][-1], AGENT)
        seconds = int([w for w in waits[0]["argv"] if w.startswith("--timeout-sec=")][0].split("=")[1])
        self.assertTrue(0 < seconds <= 45, seconds)

    def test_an_acp_without_a_local_builder_uses_the_normal_builder(self):
        self.local_first()
        self.script["team preflight"] = [
            {"out": preflight()},
            {"code": 2, "out": "", "err": "error: invalid value 'local' for '--provider <PROVIDER>'\n"}]
        code, reply = self.delegate()
        self.assertEqual((code, reply["status"]), (0, "delegated"), reply)
        self.assertEqual(reply["localFirst"]["skipped"], "this acp has no local builder")
        self.assertEqual(len(self.calls("delegate")), 1)
        self.assertNotIn("--provider=local", self.calls("delegate")[0]["argv"])
        self.assertEqual(reply["worker"], {"role": "builder", "provider": "claude", "model": "sonnet"})

    def test_a_declined_local_task_starts_the_saved_fallback_under_the_same_task_id(self):
        self.local_first("--fallback-provider", "codex", "--fallback-model", "gpt-6.2-sol")
        self.script["status"] = [{"out": self.local_run("blocked", "provider_model_unavailable")}]
        code, reply = self.delegate("--task-id", "T7")
        self.assertEqual((code, reply["status"]), (0, "delegated"), reply)
        local, paid = self.calls("delegate")
        self.assertIn("--provider=local", local["argv"])
        self.assertIn("--provider=codex", paid["argv"])
        self.assertIn("--model=gpt-6.2-sol", paid["argv"])
        for call in (local, paid):
            self.assertIn("--task-id=T7", call["argv"])
        self.assertEqual(reply["runId"], RUN)
        self.assertEqual(reply["worker"], {"role": "builder", "provider": "codex", "model": "gpt-6.2-sol"})
        self.assertEqual(reply["localFirst"]["declined"], {
            "runId": LOCAL_RUN, "code": "provider_model_unavailable",
            "reason": "the builder was refused", "worktreeKept": True})
        self.assertEqual(reply["modelSource"], "local-first fallback")
        self.assertIn("run %s stays blocked" % LOCAL_RUN, " ".join(reply["warnings"]))

    def test_a_declined_local_task_without_a_fallback_goes_back_to_the_person(self):
        self.local_first()
        self.script["status"] = [{"out": self.local_run("blocked", "provider_usage_limit")}]
        code, reply = self.delegate()
        self.assertEqual((code, reply["status"], reply["reason"]), (3, "needs_human", "provider_usage_limit"))
        self.assertEqual(len(self.calls("delegate")), 1)
        self.assertIn("Never pick a model", reply["next"])

    def test_local_first_steps_aside_and_says_why(self):
        self.local_first()
        cases = [
            (("--file", "src/other.ts"), {}, "a file other than"),
            ((), {"FAKE_LOCAL_STATUS": json.dumps({"version": 1, "gpu": {"gpu_busy": True}})}, "busy"),
        ]
        for extra, env, reason in cases:
            code, reply = self.delegate(*extra, env=env)
            self.assertEqual((code, reply["status"]), (0, "delegated"), reply)
            self.assertNotIn("--provider=local", self.calls("delegate")[0]["argv"])
            self.assertEqual(reply["localFirst"]["chosen"], False)
            self.assertIn(reason, reply["localFirst"]["skipped"])
            self.log.unlink()
        # Scripted replies are counted per command; start this case's count afresh.
        Path(str(self.log) + ".counts").unlink()
        missing = preflight(blocked=True, workers=[
            worker("builder", "local", "auto", executableAvailable=False, issue="provider_missing")])
        self.script["team preflight"] = [{"out": preflight()}, {"code": 1, "out": missing},
                                         {"out": preflight()}]
        code, reply = self.delegate()
        self.assertEqual((code, reply["status"]), (0, "delegated"), reply)
        self.assertEqual(reply["localFirst"]["skipped"], "preflight: provider_missing")
        self.log.unlink()
        # A worker the person chose on the call wins; the policy is not mentioned.
        code, reply = self.delegate("--to", "codex", "--model", "gpt-6.2-sol")
        self.assertNotIn("localFirst", reply)
        self.assertIn("--provider=codex", self.calls("delegate")[0]["argv"])

    def test_the_result_of_a_declined_local_run_names_the_fallback_and_starts_nothing(self):
        self.flow("default-model", "--local-first", "on", "--fallback-provider", "claude",
                  "--fallback-model", "opus")
        self.script["status"] = [{"out": self.local_run("blocked", "provider_model_unavailable")}]
        code, reply = self.flow("result", LOCAL_RUN)
        self.assertEqual((code, reply["status"]), (1, "blocked"))
        self.assertIn("--to claude --model opus --task-id T1", reply["next"])
        self.assertNotIn("delegate", self.keys())

    def test_a_blocked_preflight_stops_before_submission(self):
        blocked = preflight(blocked=True, workers=[
            worker("builder", "claude", "sonnet", issue="provider_usage_limit")])
        self.script["team preflight"] = [{"code": 1, "out": blocked}]
        code, reply = self.delegate()
        self.assertEqual((code, reply["status"], reply["step"]), (1, "blocked", "team preflight"))
        self.assertEqual(reply["workers"], [{"provider": "claude", "model": "sonnet",
                                             "role": "builder", "issue": "provider_usage_limit"}])
        self.assertEqual(self.calls("delegate"), [])

    def test_host_verification_needs_the_leads_native_arrangement_first(self):
        native = preflight(verificationRoute="hostVerification",
                           nativeChecks=[{"capability": "simulator", "worker": "unknown"}])
        self.script["team preflight"] = [{"out": native}]
        code, reply = self.delegate()
        self.assertEqual((code, reply["status"], reply["reason"]),
                         (1, "blocked", "host_verification_required"))
        self.assertEqual(self.calls("delegate"), [])
        self.log.unlink()
        # Where the mobile factory is installed, the reply names its command for the host checks.
        bare = {"PATH": os.pathsep.join([str(self.scratch / "bin"), "/usr/bin", "/bin"])}
        code, reply = self.delegate(env=bare)
        self.assertNotIn("hostProbeCommand", reply)
        self.assertTrue(reply["next"].endswith("repeat with --native."))
        self.log.unlink()
        factory = self.home / ".local/bin/mobile-factory"
        factory.parent.mkdir(parents=True)
        factory.write_text("#!/bin/sh\nexit 0\n")
        code, reply = self.delegate(env=bare)
        self.assertEqual(reply["hostProbeCommand"], "mobile-factory host-probe --repo " + str(self.repo))
        self.assertIn("run hostProbeCommand", reply["next"])
        self.assertEqual(self.calls("delegate"), [])
        self.log.unlink()
        code, reply = self.delegate("--native")
        self.assertEqual((code, reply["status"]), (0, "delegated"))
        self.assertIn("--native", self.calls("team preflight")[0]["argv"])

    def test_a_rejected_delegate_is_reported_verbatim_with_its_task_id(self):
        self.script["delegate"] = [{"code": 1, "err": "acp: delegate rejected (invalid_task): "
                                                      "acceptance is empty\n"}]
        code, reply = self.delegate("--task-id", "T9")
        self.assertEqual((code, reply["status"], reply["taskId"]), (1, "failed", "T9"))
        self.assertIn("rejected (invalid_task)", reply["error"])
        self.assertEqual(len(self.calls("delegate")), 1)

    def test_an_await_timeout_reports_waiting(self):
        code, reply = self.delegate("--wait", "2")
        self.assertEqual((code, reply["status"]), (2, "waiting"))
        self.assertEqual(self.calls("await")[0]["argv"][-2:], ["--timeout-sec=2", AGENT])
        self.assertEqual(len(self.calls("await")), 1)
        self.assertIn("result " + RUN, reply["next"])
        self.assertEqual(reply["agents"][0]["status"], "running")

    def test_a_pending_gate_is_a_human_decision_and_is_never_resolved(self):
        built = {"status": "succeeded", "filesChanged": ["src/parser.py"],
                 "summary": "Added the parser."}
        self.script["await"] = [{"out": envelope(built)}]
        self.script["status"] = [
            {"out": snapshot()},
            {"out": snapshot("awaiting_gate", [gate()], "idle", "succeeded", built)}]
        code, reply = self.delegate("--wait", "30")
        self.assertEqual((code, reply["status"]), (3, "needs_human"))
        decision = reply["humanDecisions"][0]
        self.assertEqual((decision["gateId"], decision["kind"], decision["runId"]),
                         (GATE, "integrate", RUN))
        self.assertLessEqual(len(decision["summary"]), 300)
        self.assertTrue(reply["untrusted"])
        self.assertIn("never decides a gate", reply["next"])
        self.assertEqual(reply["branch"], BRANCH)
        self.assertNotIn("gate", [entry["argv"][0] for entry in self.calls()])
        self.assertNotIn("hostCheckCommand", reply)

    def test_a_gate_on_a_mobile_app_names_the_factorys_host_check_first(self):
        waiting = {"out": snapshot("awaiting_gate", [gate()], "idle", "succeeded",
                                   {"status": "succeeded", "summary": "Tests pass."})}
        bare = {"PATH": os.pathsep.join([str(self.scratch / "bin"), "/usr/bin", "/bin"])}
        factory = self.home / ".local/bin/mobile-factory"
        factory.parent.mkdir(parents=True)
        factory.write_text("#!/bin/sh\nexit 0\n")
        self.script["status"] = [waiting]
        code, reply = self.flow("result", RUN, env=bare)  # The factory alone is not enough.
        self.assertEqual((code, reply["status"], "hostCheckCommand" in reply), (3, "needs_human", False))
        (self.repo / "ios" / "App.xcodeproj").mkdir(parents=True)
        self.script["status"] = [waiting]
        code, reply = self.flow("result", RUN, env=bare)
        self.assertEqual((code, reply["status"]), (3, "needs_human"))
        self.assertEqual(reply["hostCheckCommand"], "mobile-factory host-probe --repo %s --gate "
                         "/state/runs/r/gates/g.payload.json --out NEW_DIRECTORY" % self.repo)
        self.assertIn("run hostCheckCommand first", reply["next"])
        self.assertIn("never decides a gate", reply["next"])
        # An app set up for the factory counts without an Xcode project, as an Android app is.
        (self.repo / "ios" / "App.xcodeproj").rmdir()
        (self.repo / ".mobile").mkdir()
        (self.repo / ".mobile" / "android.json").write_text("{}")
        self.script["status"] = [waiting]
        code, reply = self.flow("result", RUN, env=bare)
        self.assertIn(" --gate /state/runs/r/gates/g.payload.json ", reply["hostCheckCommand"])
        self.assertIn("a simulator or an emulator", reply["next"])
        factory.unlink()
        self.script["status"] = [waiting]
        code, reply = self.flow("result", RUN, env=bare)
        self.assertNotIn("hostCheckCommand", reply)
        self.assertNotIn("gate", [entry["argv"][0] for entry in self.calls()])

    def test_the_transient_resume_refusal_is_retried(self):
        done = {"status": "succeeded", "filesChanged": [], "summary": "Done."}
        self.script["await"] = [
            {"code": 1, "err": "acp: await_result rejected (resume_target_missing): soon\n"},
            {"out": envelope(done)}]
        self.script["status"] = [{"out": snapshot()}, {"out": snapshot()},
                                 {"out": snapshot("integrated", (), "idle", "succeeded", done,
                                                  integratedSha="031f62b")}]
        code, reply = self.delegate("--wait", "30")
        self.assertEqual((code, reply["status"], reply["integratedSha"]), (0, "done", "031f62b"))
        self.assertEqual(len(self.calls("await")), 2)

    # -- connect ----------------------------------------------------------------------------

    def test_connect_prepares_a_manual_submission_and_submits_nothing(self):
        code, reply = self.flow("connect")
        self.assertEqual((code, reply["status"]), (0, "ready"))
        self.assertEqual(self.keys(), ["doctor", "up", "session status", "session acquire",
                                       "team get", "team preflight"])
        self.assertEqual(reply["workers"][0], {"provider": "claude", "model": "sonnet",
                                               "role": "builder"})
        self.assertEqual((reply["savedTeam"], reply["mode"]), (True, "build"))
        self.assertIn("acp plan <file>", reply["next"])
        self.assertIn("result <run-id>", reply["next"])
        self.log.unlink()
        self.script["team preflight"] = [{"code": 1, "out": preflight(blocked=True)}]
        code, reply = self.flow("connect")
        self.assertEqual((code, reply["status"], reply["step"]), (1, "blocked", "team preflight"))
        self.assertTrue(reply["session"]["reused"])

    # -- result -----------------------------------------------------------------------------

    def test_result_reads_only_the_snapshot_and_bounds_the_preview(self):
        built = {"status": "succeeded", "filesChanged": ["a"], "summary": "S" * 500}
        self.script["status"] = [{"out": snapshot("integrated", (), "idle", "succeeded", built,
                                                  integratedSha="031f62b")}]
        code, reply = self.flow("result", RUN, "--preview-chars", "120")
        self.assertEqual((code, reply["status"]), (0, "done"))
        self.assertEqual(self.keys(), ["status"])
        self.assertEqual(self.calls("status")[0]["argv"][-2:], ["--json", RUN])
        self.assertEqual((reply["preview"], reply["previewTruncated"]), ("S" * 120, True))
        self.assertEqual(reply["resultPath"], "/state/runs/r/attempts/a/result.json")
        self.assertEqual(reply["agents"], [{
            "agentId": AGENT, "role": "builder", "provider": "claude", "model": "sonnet",
            "status": "idle", "attempts": 1, "lastAttempt": "succeeded", "costUsd": 0.4}])
        self.assertEqual((reply["branch"], reply["spendUsd"]), (BRANCH, 0.42))
        self.assertIn("lands it", reply["next"])

    def test_result_without_wait_reports_a_running_run_as_waiting(self):
        code, reply = self.flow("result", RUN)
        self.assertEqual((code, reply["status"]), (2, "waiting"))
        self.assertEqual(self.keys(), ["status"])

    def test_result_reports_blocked_failed_and_unknown_runs_as_failures(self):
        self.script["status"] = [{"out": snapshot("blocked", blockedReason="three strikes")}]
        code, reply = self.flow("result", RUN)
        self.assertEqual((code, reply["status"], reply["blockedReason"]),
                         (1, "blocked", "three strikes"))
        self.script["status"] = [{"out": snapshot("failed", (), "idle", "failed")}]
        self.assertEqual(self.flow("result", RUN)[0], 1)
        self.script["status"] = [{"out": dict(snapshot(), runs=[], agents=[], attempts=[])}]
        code, reply = self.flow("result", RUN)
        self.assertEqual((code, reply["status"], reply["step"]), (1, "failed", "status"))

    def test_result_links_plan_items_through_the_documented_parent_field(self):
        child = "3c3c3c3c-0000-4000-8000-000000000033"
        container = snapshot("running")
        container["agents"], container["attempts"] = [], []
        everything = copy.deepcopy(container)
        item = dict(snapshot("awaiting_gate")["runs"][0], runId=child, planParentId=RUN,
                    planItemId="2")
        everything["runs"].append(item)
        everything["agents"] = [dict(snapshot()["agents"][0], runId=child, status="idle")]
        everything["attempts"] = [dict(snapshot()["attempts"][0], runId=child)]
        everything["gates"] = [gate(run_id=child)]
        self.script["status"] = [{"out": container}, {"out": everything}]
        code, reply = self.flow("result", RUN)
        self.assertEqual((code, reply["status"]), (3, "needs_human"))
        self.assertEqual(reply["items"], [{"item": "2", "runId": child,
                                           "status": "awaiting_gate", "branch": BRANCH}])
        self.assertEqual(reply["humanDecisions"][0]["runId"], child)
        self.assertEqual(self.calls("status")[1]["argv"][-1], "--json")

    # -- ask --------------------------------------------------------------------------------

    def ask(self, *extra, **options):
        return self.flow("ask", *extra, "Should the parser reject empty input or default it?",
                         **options)

    def test_ask_gets_one_answer_from_the_other_provider_and_ends_the_debate(self):
        turn = {"position": "Reject it.", "argument": "Silent defaults hide caller bugs.",
                "concessions": [], "converged": False}
        self.script["await"] = [{"out": envelope(turn, role="debater")}]
        self.script["status"] = [
            {"out": snapshot(mode="debate", role="debater")},
            {"out": snapshot("running", (), "idle", "succeeded", turn, "debate", "debater")}]
        code, reply = self.ask("--model", "gpt-6.2-sol", "--wait", "60")
        self.assertEqual((code, reply["status"]), (0, "answered"))
        self.assertEqual(self.keys(), ["debate --help", "doctor", "up", "session status",
                                       "session acquire", "team roles", "debate start",
                                       "status", "await", "status", "debate end"])
        self.assertEqual(self.calls("debate start")[0]["file"], {
            "topic": "Should the parser reject empty input or default it?", "rounds": 1,
            "opponent": {"provider": "codex", "model": "gpt-6.2-sol"}})
        self.assertFalse(os.path.exists(self.calls("debate start")[0]["argv"][-1]))
        self.assertEqual(self.calls("debate end")[0]["argv"][-1], RUN)
        self.assertEqual(reply["answer"], turn)
        self.assertEqual((reply["runStatus"], reply["spendUsd"], reply["untrusted"]),
                         ("completed", 0.42, True))
        self.assertEqual(reply["agents"][0]["costUsd"], 0.4)
        self.assertEqual(reply["opponent"], {"provider": "codex", "model": "gpt-6.2-sol"})

    def test_ask_does_not_end_a_debate_the_round_limit_already_completed(self):
        turn = {"position": "Default it.", "argument": "A.", "concessions": ["x"],
                "converged": True}
        self.script["status"] = [{"out": snapshot("completed", (), "idle", "succeeded", turn,
                                                  "debate", "debater")}]
        code, reply = self.ask("--to", "claude", "--model", "opus", "--position", "Reject it")
        self.assertEqual((code, reply["status"], reply["answer"]["converged"]),
                         (0, "answered", True))
        self.assertEqual(self.calls("debate start")[0]["file"]["hostPosition"], "Reject it")
        self.assertEqual(self.calls("debate start")[0]["file"]["opponent"]["provider"], "claude")
        self.assertNotIn("debate end", self.keys())
        self.assertNotIn("await", self.keys())

    def test_ask_needs_the_persons_model_choice_and_starts_nothing_without_it(self):
        code, reply = self.ask()
        self.assertEqual((code, reply["status"], reply["provider"]), (3, "needs_model", "codex"))
        self.assertEqual(reply["modelChoices"], ["gpt-6.2-sol", "gpt-6-astra"])
        self.assertNotIn("debate start", self.keys())

    def test_ask_reports_waiting_and_leaves_the_running_turn_alone(self):
        self.script["status"] = [{"out": snapshot(mode="debate", role="debater")}]
        code, reply = self.ask("--model", "gpt-6.2-sol", "--wait", "3")
        self.assertEqual((code, reply["status"]), (2, "waiting"))
        self.assertNotIn("debate end", self.keys())
        self.assertIn("result " + RUN, reply["next"])

    def test_ask_stops_on_a_runtime_without_debates_or_a_refused_start(self):
        self.script["debate --help"] = [{"code": 2, "err": "error: unrecognized subcommand\n"}]
        code, reply = self.ask("--model", "gpt-6.2-sol")
        self.assertEqual((code, reply["status"], self.keys()), (1, "failed", ["debate --help"]))
        self.log.unlink()
        self.script["debate --help"] = [{"out": "Usage\n"}]
        self.script["debate start"] = [{"code": 1, "err": "acp: debate.start rejected "
                                                          "(team_invalid): model not allowed\n"}]
        code, reply = self.ask("--model", "gpt-6.2-sol")
        self.assertEqual((code, reply["status"], reply["step"]), (1, "failed", "debate start"))
        self.assertIn("rejected (team_invalid)", reply["error"])
        self.assertNotIn("await", self.keys())

    # -- finish and shared rules ------------------------------------------------------------

    def test_finish_releases_only_this_conversations_handle(self):
        self.delegate()
        self.log.unlink()
        code, reply = self.flow("finish")
        self.assertEqual((code, reply["status"], reply["stopping"]), (0, "released", True))
        self.assertEqual(self.keys(), ["session release"])
        self.assertEqual(self.calls()[0]["argv"][-3:], ["--stop-if-unneeded", INSTANCE, SESSION])
        self.assertFalse(self.state.exists())
        self.log.unlink()
        code, reply = self.flow("finish")
        self.assertEqual((code, reply["status"], self.keys()), (1, "failed", []))

    def test_finish_accepts_an_explicit_handle_without_a_state_file(self):
        code, reply = self.flow("finish", "--instance-id", INSTANCE, "--session-id", SESSION,
                                state=False)
        self.assertEqual((code, reply["status"]), (0, "released"))
        self.assertEqual(self.calls()[0]["argv"][-2:], [INSTANCE, SESSION])

    def test_state_stays_outside_the_repository_and_the_host_is_never_guessed(self):
        inside = self.repo / "flow.json"
        self.script_path.write_text(json.dumps(self.script))
        done = subprocess.run([sys.executable, "-B", str(HELPER), "finish", "--repo",
                               str(self.repo), "--state", str(inside)], env=self.env,
                              capture_output=True, text=True, timeout=30)
        self.assertEqual((done.returncode, json.loads(done.stdout)["step"]), (1, "state"))
        self.state.write_text('{"name": "another file"}')
        code, reply = self.delegate()
        self.assertEqual((code, reply["step"], self.calls()), (1, "state", []))
        self.assertEqual(self.state.read_text(), '{"name": "another file"}')
        self.state.write_text("")
        code, reply = self.delegate(host=False)
        self.assertEqual((code, reply["status"], reply["step"]), (1, "failed", "host"))
        self.assertNotIn("session acquire", self.keys())
        self.log.unlink()
        code, reply = self.delegate(host=False, env={"CLAUDECODE": "1"})
        self.assertEqual(code, 0)
        self.assertIn("claude", self.calls("session acquire")[0]["argv"])

    def test_usage_errors_are_one_json_object(self):
        code, reply = self.flow("delegate", "A task without acceptance criteria.")
        self.assertEqual((code, reply["status"], reply["step"]), (1, "failed", "usage"))
        self.assertEqual(self.keys(), [])

    # -- qrspi-plan -------------------------------------------------------------------------

    def tasks(self, count=4, **overrides):
        tasks = []
        for number in range(1, count + 1):
            tasks.append({"id": number, "title": "Task %d" % number,
                          "description": "Implement part %d of the feature." % number,
                          "files": ["src/part%d.py" % number],
                          "acceptance_criteria": ["Part %d works" % number],
                          "depends_on": [number - 1] if number > 1 else [],
                          "estimated_minutes": 3, "status": "pending"})
        for number, changes in overrides.items():
            tasks[int(number[1:]) - 1].update(changes)
        path = self.scratch / "tasks.json"
        path.write_text(json.dumps({"feature": "Parser", "total_tasks": count, "tasks": tasks}))
        return path

    def test_qrspi_plan_maps_tasks_to_plan_items_without_touching_acp(self):
        path = self.tasks(t1={"status": "approved"}, t4={"depends_on": [2, 3, 3]})
        code, reply = self.flow("qrspi-plan", path)
        self.assertEqual((code, reply["status"], reply["items"]), (0, "ok", 3))
        plan = reply["plan"]
        self.assertEqual((plan["version"], plan["name"]), (1, "QRSPI: Parser"))
        self.assertEqual(plan["items"][0], {
            "id": "2", "kind": "work",
            "task": {"id": "qrspi-2", "title": "Task 2",
                     "description": "Implement part 2 of the feature.",
                     "files": ["src/part2.py"], "acceptance": ["Part 2 works"]}})
        self.assertEqual([item.get("after") for item in plan["items"]], [None, ["2"], ["2", "3"]])
        self.assertEqual(reply["skippedApproved"], ["1"])
        self.assertIn("item 4 joins 2 work items", reply["warnings"][0])
        self.assertIn("never submits", reply["next"])
        self.assertEqual(self.calls(), [])

    def test_qrspi_plan_chains_tasks_and_marks_human_checkpoints(self):
        path = self.tasks(t4={"depends_on": [1, 2, 3]})
        out = self.scratch / "plan.json"
        code, reply = self.flow("qrspi-plan", path, "--sequential", "--human-after", "2",
                                "--human-final", "--review", "on", "--out", out)
        self.assertEqual((code, reply["status"], reply["out"]), (0, "ok", str(out)))
        self.assertNotIn("plan", reply)
        self.assertNotIn("warnings", reply)
        items = {item["id"]: item for item in json.loads(out.read_text())["items"]}
        self.assertEqual([items[i].get("after") for i in "1234"],
                         [None, ["1"], ["2", "human-after-2"], ["3"]])
        self.assertEqual(items["human-after-2"]["after"], ["2"])
        self.assertEqual(items["human-final"]["after"], ["4"])
        self.assertEqual({items[i]["kind"] for i in ("human-after-2", "human-final")}, {"human"})
        self.assertNotIn("task", items["human-final"])
        self.assertTrue(all(items[i]["review"] for i in "1234"))
        self.assertEqual(reply["human"], ["human-after-2", "human-final"])
        code, reply = self.flow("qrspi-plan", path, "--out", out)
        self.assertEqual((code, reply["code"]), (1, "unwritable"))

    def test_qrspi_plan_pauses_after_each_slice(self):
        login, profile = {"slice": "login"}, {"slice": "profile"}
        path = self.tasks(t1=login, t2=login, t3=profile, t4=profile)
        code, reply = self.flow("qrspi-plan", path, "--sequential", "--human-per-slice",
                                "--human-final")
        self.assertEqual((code, reply["human"]), (0, ["human-after-2", "human-final"]))
        items = {item["id"]: item for item in reply["plan"]["items"]}
        self.assertEqual(items["3"]["after"], ["2", "human-after-2"])
        self.assertIn("slice login is integrated through task 2", items["human-after-2"]["summary"])
        self.assertEqual(reply["slices"], [
            {"slice": "login", "tasks": ["1", "2"], "checkpoint": "human-after-2"},
            {"slice": "profile", "tasks": ["3", "4"], "checkpoint": "human-final"}])
        self.assertNotIn("warnings", reply)
        # Without a final stop the last slice gets its own, and an explicit stop is kept once.
        code, reply = self.flow("qrspi-plan", path, "--sequential", "--human-per-slice",
                                "--human-after", "2", "--human-after", "1")
        self.assertEqual((code, reply["human"]),
                         (0, ["human-after-2", "human-after-1", "human-after-4"]))
        # Every selected task needs a slice, and a split slice is reported.
        code, reply = self.flow("qrspi-plan", self.tasks(t1=login, t2=login, t4=profile),
                                "--human-per-slice")
        self.assertEqual((code, reply["code"], reply["tasks"]), (1, "no_slice", ["3"]))
        code, reply = self.flow("qrspi-plan", self.tasks(t1=login, t2=profile, t3=login, t4=profile),
                                "--sequential", "--human-per-slice", "--human-final")
        self.assertEqual((code, reply["human"]), (0, ["human-after-3", "human-final"]))
        self.assertIn("slice login is interleaved", reply["warnings"][0])
        # Slices change nothing unless the flag asks for their stops.
        code, reply = self.flow("qrspi-plan", path, "--sequential", "--human-final")
        self.assertEqual((code, reply["human"], "slices" in reply), (0, ["human-final"], False))

    def test_qrspi_plan_rejects_cycles_and_unknown_dependencies(self):
        code, reply = self.flow("qrspi-plan", self.tasks(t1={"depends_on": [4]}))
        self.assertEqual((code, reply["code"]), (1, "cycle"))
        self.assertEqual(reply["tasks"], ["1", "2", "3", "4"])
        code, reply = self.flow("qrspi-plan", self.tasks(t3={"depends_on": [9]}))
        self.assertEqual((code, reply["code"], reply["tasks"]), (1, "unknown_dependency", ["3"]))
        code, reply = self.flow("qrspi-plan", self.tasks(t2={"depends_on": [2]}))
        self.assertEqual((code, reply["code"]), (1, "self_dependency"))
        code, reply = self.flow("qrspi-plan", self.tasks(), "--only", "3,4")
        self.assertEqual((code, reply["code"]), (1, "dependency_outside_selection"))

    def test_qrspi_plan_enforces_the_item_limit_including_human_checkpoints(self):
        code, reply = self.flow("qrspi-plan", self.tasks(21))
        self.assertEqual((code, reply["code"], reply["items"]), (1, "too_many_items", 21))
        self.assertIn("at most 20", reply["error"])
        self.assertEqual(self.flow("qrspi-plan", self.tasks(20))[0], 0)
        code, reply = self.flow("qrspi-plan", self.tasks(20), "--human-final")
        self.assertEqual((code, reply["code"]), (1, "too_many_items"))
        code, reply = self.flow("qrspi-plan", self.tasks(21), "--only",
                                ",".join(str(n) for n in range(1, 11)))
        self.assertEqual((code, reply["items"]), (0, 10))

    def test_qrspi_plan_rejects_tasks_the_daemon_would_refuse(self):
        path = self.tasks(t2={"acceptance_criteria": []}, t3={"files": ["../outside"]},
                          t4={"description": "short"})
        code, reply = self.flow("qrspi-plan", path)
        self.assertEqual((code, reply["code"], reply["problems"]), (1, "bad_task", 3))
        for fragment in ("task 2: needs 1-50 acceptance_criteria", "task 3: files",
                         "task 4: description"):
            self.assertIn(fragment, reply["error"])


if __name__ == "__main__":
    unittest.main()

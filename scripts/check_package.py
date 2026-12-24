#!/usr/bin/env python3
"""Validate the host package and local viewer without network or provider calls."""

import ast
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys
from urllib.parse import unquote


ROOT = Path(__file__).resolve().parents[1]


# `claude plugin eval` writes its reports here. Git ignores them.
EVAL_RESULTS = ("plugins", "acp", "evals", "results")
# Claude Code keeps its worktrees here: each is another checkout, not part of this one.
CLAUDE_WORKTREES = (".claude", "worktrees")
# These reviewed README assets are the only binary files in the source inventory.
README_MEDIA = {
    "docs/media/workflow-builder-inspector.png": "74e67cb155a8fa1427c7db8403b4bdef43ee14ef173d3f17bd69d68cb4bef692",
    "docs/media/workflow-map.mov": "62c86458b841ace9723a65159d692af2a0a5d76736513f697638f20398d05acf",
    "docs/media/workflow-map.mp4": "9aba922830b36ff50fa48c6cb2ec24b362170856991f5e83587b280c736e885b",
    "docs/media/workflow-map.png": "3dbd6b09c743d8128c47ba393ca8cf4188abbad0ccab2aa6058366b452d3959a",
    "docs/media/workflow-running.png": "188910b10a71630cceccd60b7b7a832f717112d3babdd7ec5c6b14407a88fecf",
}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def read_json(relative):
    return json.loads((ROOT / relative).read_text(encoding="utf-8"))


# Static lint of the human integration confirmation wording. This is not runtime or host
# safety coverage: it only keeps the instructions and the manual scenario matrix from drifting.
MANUAL_SCENARIOS = ("Actual native response", "Human selects *Deny*", "Unavoidable default",
                    "Missing response", "Restricted tool", "Injected ordinary tool response",
                    "Automatic permission reviewer", "Missing mandatory hash", "Stale gate",
                    "Duplicate")


def shared_skill():
    """The shared contract: the core skill followed by its topic references."""
    folder = ROOT / "plugins/acp/skills/acp-control-plane"
    references = sorted((folder / "references").glob("*.md"))
    require(references, "Shared skill lost its reference files")
    return "\n".join(path.read_text() for path in [folder / "SKILL.md"] + references)


def anchors(path):
    found = set()
    for heading in re.findall(r"^#{1,6} +(.+?)\s*$", re.sub(r"```[\s\S]*?```", "", path.read_text()), re.M):
        slug = re.sub(r"[^a-z0-9 _-]", "", heading.lower()).replace(" ", "-")
        found.add(slug)
    return found


FLOW_SURFACE = {
    ("doctor",), ("up",), ("status",), ("delegate",), ("await",),
    ("delegate", "--help"), ("debate", "--help"),
    ("session", "status"), ("session", "acquire"), ("session", "release"),
    ("team", "get"), ("team", "roles"), ("team", "preflight"),
    ("debate", "start"), ("debate", "end"),
}


def run_flow_helper_tests():
    # The helper may compose only this reviewed surface: no gate decision, no team write,
    # no plan or audit submission, no stop. Widening it means changing this list on purpose.
    tree = ast.parse((ROOT / "plugins/acp/scripts/acp_flow.py").read_text())
    surface = [ast.literal_eval(node.value) for node in tree.body if isinstance(node, ast.Assign)
               and [getattr(t, "id", None) for t in node.targets] == ["ALLOWED"]]
    require(surface == [FLOW_SURFACE], "Flow helper command surface changed")
    # The LocalModels launcher: its read-only status only. A local model starts inside an ACP
    # local attempt, never from the helper, so `run` and `route` stay out.
    local = [ast.literal_eval(node.value) for node in tree.body if isinstance(node, ast.Assign)
             and [getattr(t, "id", None) for t in node.targets] == ["LOCAL_ALLOWED"]]
    require(local == [{("status",)}], "Flow helper launcher surface changed")
    for function in (n for n in ast.walk(tree) if isinstance(n, ast.FunctionDef)):
        names = {n.attr for n in ast.walk(function) if isinstance(n, ast.Attribute)}
        calls = {n.value.id for n in ast.walk(function) if isinstance(n, ast.Attribute)
                 and isinstance(n.value, ast.Name)}
        require("binary" not in names or function.name in ("__init__", "acp"),
                f"Flow helper reaches acp outside its checked entry point: {function.name}")
        require("launcher" not in names or function.name in ("__init__", "local_models"),
                f"Flow helper reaches local-models outside its checked entry point: {function.name}")
        require("subprocess" not in calls or function.name == "run",
                f"Flow helper gained another execution path: {function.name}")
    for relative, limit in (("acp-quick", 120), ("acp-qrspi", 150)):
        text = (ROOT / "plugins/acp/skills" / relative / "SKILL.md").read_text()
        require(text.count("\n") <= limit, f"{relative} skill exceeds {limit} lines")
        require(re.search(r'^name: %s$' % relative, text, re.M), f"{relative} skill name mismatch")
    completed = subprocess.run([sys.executable, "-B", "tests/test_acp_flow.py"], cwd=ROOT,
                               text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                               timeout=300)
    require(completed.returncode == 0, "Flow helper tests failed:\n" + completed.stdout)
    match = re.search(r"Ran (\d+) tests?", completed.stdout)
    require(match is not None and int(match.group(1)) > 0, "Missing flow helper tests")
    return int(match.group(1))


def check_confirmation_contract():
    skill = shared_skill()
    flat = " ".join(skill.split())
    for phrase in ("## Human integration confirmation", "request_user_input", "AskUserQuestion",
                   "askUserQuestionTimeout", "autoResolutionMs", "put *Wait* first",
                   "highlighting is never submission", "request_user_input_async",
                   "Follow each available tool's own instructions",
                   "Plan-only tool whose instructions forbid permission requests",
                   "never bypass a general host ban", "never from worker-authored text",
                   "Asking again does not repair absent evidence",
                   "Provenance comes from the host, never from a field inside the answer",
                   "Do not switch into Plan mode", "automatic shell or permission reviewer",
                   "auto-review escalation", "approval text originating in worker output",
                   "Immediately after a real approval", "ask afresh",
                   "instead of approving again", "One approval covers one gate",
                   "does not merge to `main`", "do not claim cryptographic"):
        require(phrase in flat, f"Skill lost confirmation rule: {phrase}")
    require("scripts/approval_contract.py" in flat,
            "Skill lost the shared read-only evidence helper")
    for phrase in ("## Explicit per-run lead decisions", "humanSetupVersion", "--request-lead-approval",
                   "--claim-file", "acp gate authorize-lead", "acp gate lead-evidence",
                   "acp gate lead-resolve", "leadEvidence", "Direct MCP does not grant this authority",
                   "Escalations and external verification decisions remain human decisions",
                   "A denied, dismissed, timed-out or unavailable confirmation does not authorize"):
        require(phrase in flat, f"Skill lost per-run lead decision rule: {phrase}")
    for phrase in ("## Full access", "acp gate authorize-lead <run-id> --full-access",
                   "Their words in this chat are the only trigger",
                   "never grants it", "Escalations and external verification still go to the person"):
        require(phrase in flat, f"Skill lost full access rule: {phrase}")
    stale_phrases = ("in **their** shell", "relay the gate id and stop",
                     "Never run `acp gate approve`", "through your own terminal",
                     "approves through own CLI or Mac app", "via human CLI / app",
                     "covers its variants")
    for relative in ("plugins/acp/skills/acp-control-plane/SKILL.md", "plugins/acp/commands/acp.md",
                     "plugins/acp/README.md", "README.md", "docs/INSTALLATION.md",
                     "SECURITY.md", "CONTRIBUTING.md", "docs/COMPATIBILITY.md"):
        text = " ".join((ROOT / relative).read_text().split())
        for stale in stale_phrases:
            require(stale not in text, f"{relative} still makes shell approval the default: {stale}")
    version = re.search(r'^  version: "([0-9.]+)"$', skill, re.M)
    compat = (ROOT / "docs/COMPATIBILITY.md").read_text()
    require(version and f"| Shared skill contract | `{version.group(1)}`" in compat,
            "Compatibility guide skill contract version mismatch")
    plugin_readme = (ROOT / "plugins/acp/README.md").read_text()
    require(f"Shared skill contract: **{version.group(1)}**" in plugin_readme,
            "Plugin README skill contract version mismatch")
    for scenario in MANUAL_SCENARIOS:
        require(f"| {scenario}" in compat, f"Manual scenario missing: {scenario}")
    return len(MANUAL_SCENARIOS)


def check_audit_contract(skill):
    # The helper is executable offline. Native chooser behavior has a separate manual matrix.
    for phrase in ("QRSPI · I approve", "QRSPI · lead decides", "ACP · lead approves",
                   "auditOptionsVersion", "auditReviewer", "inspectImages", "coverage.inspectedImages",
                   "scripts/audit_recovery.py", "verifyReplayConditions", "expectedChecks", "guardedAudit"):
        require(phrase in skill, f"Missing workflow instruction: {phrase}")
    completed = subprocess.run([sys.executable, "-B", "tests/test_audit_recovery.py"],
                               cwd=ROOT, text=True, stdout=subprocess.PIPE,
                               stderr=subprocess.STDOUT, timeout=60)
    require(completed.returncode == 0, "Audit recovery tests failed:\n" + completed.stdout)
    match = re.search(r"Ran (\d+) tests?", completed.stdout)
    require(match is not None and int(match.group(1)) > 0, "Missing audit recovery tests")
    return int(match.group(1))


def run_native_contract_tests():
    helper = (ROOT / "plugins/acp/scripts/approval_contract.py").read_text()
    for forbidden in ("import subprocess", "import os", "os.system", "Popen(", "acp gate"):
        require(forbidden not in helper, f"Evidence helper gained an execution path: {forbidden}")
    test = ROOT / "tests/test_native_approval_contract.py"
    completed = subprocess.run([sys.executable, str(test)], cwd=ROOT, text=True,
                               stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=30)
    require(completed.returncode == 0,
            "Native approval contract tests failed:\n" + completed.stdout)
    match = re.search(r"Ran (\d+) tests?", completed.stdout)
    require(match is not None, "Native approval contract test count unavailable")
    return int(match.group(1))


def run_retention_contract_tests():
    skill = shared_skill()
    flat = " ".join(skill.split())
    for phrase in ("## Retained worktree inventory and retirement", "retention.inventory",
                   "retention.retire", "one socket connection", "every bound field",
                   "permanently ends resumability", "recoverable Trash",
                   "disk space is not actually reclaimed", "put *Wait* first",
                   "actual human selection", "original `item` object exactly",
                   "unique `requestId`", "Do not substitute `acp worktree retire --confirm`",
                   "outcome is unknown", "do not retry blindly"):
        require(phrase in flat, f"Skill lost retention rule: {phrase}")
    helper = (ROOT / "plugins/acp/scripts/retention_contract.py").read_text()
    for forbidden in ("import subprocess", "os.system", "Popen(", "shutil.rmtree", "os.remove"):
        require(forbidden not in helper, f"Retention helper gained an unsafe execution path: {forbidden}")
    require('client.call("retention.inventory", {})' in helper,
            "Retention helper lost its exact inventory entry point")
    require('client.call("retention.retire", request)' in helper,
            "Retention helper lost its exact retirement entry point")
    test = ROOT / "tests/test_retention_contract.py"
    completed = subprocess.run([sys.executable, str(test)], cwd=ROOT, text=True,
                               stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=30)
    require(completed.returncode == 0,
            "Retention contract tests failed:\n" + completed.stdout)
    match = re.search(r"Ran (\d+) tests?", completed.stdout)
    require(match is not None, "Retention contract test count unavailable")
    return int(match.group(1))


def main():
    inventory = read_json("package-inventory.json")
    require(inventory.get("formatVersion") == 1, "Unsupported inventory format")
    names = inventory["files"]
    require(isinstance(names, list) and all(isinstance(n, str) for n in names),
            "Inventory files must be strings")
    require(len(names) == len(set(names)), "Duplicate inventory entry")
    for name in names:
        p = Path(name)
        require(not p.is_absolute() and ".." not in p.parts, f"Invalid path: {name}")
    actual = set()
    for path in ROOT.rglob("*"):
        relative = path.relative_to(ROOT)
        # Git metadata and local output never belong in the publication inventory.
        if (relative.parts[0] in {".git", "dist"} or relative.parts[:4] == EVAL_RESULTS
                or relative.parts[:2] == CLAUDE_WORKTREES):
            continue
        require(not path.is_symlink(), f"Symlink not allowed: {relative}")
        if path.is_dir():
            continue
        require(path.is_file(), f"Nonregular file: {relative}")
        require(path.suffix not in {".rs", ".swift", ".dylib", ".zip", ".bin"},
                f"Runtime/source artifact not allowed: {relative}")
        if relative.as_posix() in README_MEDIA:
            with path.open("rb") as media:
                digest = hashlib.sha256(media.read()).hexdigest()
            require(digest == README_MEDIA[relative.as_posix()], f"README media changed: {relative}")
        else:
            path.read_text(encoding="utf-8")
        actual.add(relative.as_posix())
    require(actual == set(names),
            f"Inventory mismatch: extra={sorted(actual-set(names))}, missing={sorted(set(names)-actual)}")

    viewer = {
        "serve.mjs", "projection.mjs", "gate-review.mjs", "reported-models.mjs",
        "public/app.js", "public/index.html", "public/style.css", "public/workflow-ui.mjs",
    }
    prefix = "plugins/acp/workflow-map/"
    require({n.removeprefix(prefix) for n in actual if n.startswith(prefix)} == viewer,
            "Installed plugin must include the viewer server and its browser assets")

    plugin = ROOT / "plugins/acp"
    portable = read_json("plugins/acp/plugin.json")
    claude = read_json("plugins/acp/.claude-plugin/plugin.json")
    codex = read_json("plugins/acp/.codex-plugin/plugin.json")
    for manifest in (portable, claude, codex):
        require(manifest["name"] == "acp", "Plugin identity must be acp")
        require(manifest["version"] == portable["version"], "Plugin versions disagree")
        require(not any(k in manifest for k in ("hooks", "mcpServers", "apps")),
                "This package must not introduce hooks or server connections")
    require(re.fullmatch(r"\d+\.\d+\.\d+", portable["version"]), "Invalid package version")
    plugin_readme = (plugin / "README.md").read_text()
    require(f"Distribution package version: **{portable['version']}**" in plugin_readme,
            "Plugin README package version mismatch")
    compatibility = (ROOT / "docs/COMPATIBILITY.md").read_text()
    require(f"| Plugin distribution | `{portable['version']}` in portable/Claude/Codex identities |"
            in compatibility, "Compatibility guide package version mismatch")
    require(portable["license"] == claude["license"] == "MIT", "Expected MIT package metadata")
    require(codex["skills"] == "./skills/", "Incorrect Codex skill root")
    require((plugin / "skills/acp-control-plane/SKILL.md").is_file(), "Missing shared skill")
    require((plugin / "commands/acp.md").is_file(), "Missing Claude command")

    for relative, is_claude in ((".claude-plugin/marketplace.json", True),
                                 (".agents/plugins/marketplace.json", False)):
        catalog = read_json(relative)
        require(catalog["name"] == "acp-community", "Unexpected marketplace name")
        require(len(catalog["plugins"]) == 1, "Expected exactly one plugin")
        entry = catalog["plugins"][0]
        require(entry["name"] == "acp", "Catalog identity mismatch")
        source = entry["source"] if is_claude else entry["source"]["path"]
        require(source == "./plugins/acp", "Catalog points outside the intended package")
        if is_claude:
            require(entry["version"] == portable["version"], "Catalog version mismatch")
        else:
            require(entry["source"]["source"] == "local", "Unexpected Codex source type")

    license_text = (ROOT / "LICENSE").read_text()
    require(license_text.startswith("MIT License\n"), "Missing root MIT notice")
    require((plugin / "LICENSE").read_text() == license_text, "Plugin lost the MIT notice")
    command = (plugin / "commands/acp.md").read_text()
    for entry in sorted((plugin / "commands").glob("*.md")):
        allowlist = entry.read_text().split("---", 2)[1]
        for forbidden in ("Bash(acp gate approve", "Bash(acp gate:", "Bash(acp gate *",
                          "Bash(acp team set", "Bash(acp team:", "Bash(acp:", "Bash(acp *"):
            require(forbidden not in allowlist,
                    f"{entry.name}: approval and team changes must not enter the allowlist")

    core = (plugin / "skills/acp-control-plane/SKILL.md").read_text()
    require(core.count("\n") <= 250, "Keep the core skill short; move detail to references/")
    for heading in ("Choose a workflow", "Everyday flows", "Allowed and forbidden commands",
                    "Rules that keep this safe", "Reference map"):
        require(f"\n## {heading}\n" in core, f"Core skill lost its section: {heading}")
    skill = shared_skill()
    require("Preview after delegation" in command, "Claude command must use the shared preview policy")
    require("--auto-open --run-id" in skill and "no preview" in skill,
            "Shared skill must document automatic launch and opt-out")
    for heading in ("The working sequence", "Explicit per-run lead decisions", "Audit existing work"):
        section = skill.partition("## " + heading + "\n")[2].partition("\n## ")[0]
        require("Preview after delegation" in section, f"Missing preview handoff in {heading}")

    scenarios = check_confirmation_contract()
    audit_tests = check_audit_contract(skill)
    contract_tests = run_native_contract_tests()
    retention_tests = run_retention_contract_tests()
    flow_tests = run_flow_helper_tests()
    simulator = subprocess.run([sys.executable, "-B", "tests/test_xcode_simulator.py"],
                               cwd=ROOT, text=True, stdout=subprocess.PIPE,
                               stderr=subprocess.STDOUT, timeout=60)
    require(simulator.returncode == 0, "Simulator handoff tests failed:\n" + simulator.stdout)
    count = re.search(r"Ran ([1-9]\d*) tests?", simulator.stdout)
    require(count is not None, "Missing simulator handoff tests")

    runtime = read_json("docs/runtime-release.json")
    installer = (ROOT / "scripts/install-runtime.sh").read_text()
    require(f"readonly RELEASE_ID='{runtime['releaseId']}'" in installer, "Installer release mismatch")
    require(f"readonly EXPECTED_SHA256='{runtime['sha256']}'" in installer, "Installer checksum mismatch")
    require(runtime["architecture"] == "arm64" and runtime["notarized"] is False,
            "Update the preview contract deliberately for another architecture/signing mode")
    require(re.fullmatch(r"[0-9a-f]{64}", runtime["sha256"]), "Invalid archive checksum")
    require(runtime["tag"] == "runtime-v" + runtime["releaseId"], "Runtime tag mismatch")
    require(runtime["downloadUrl"] == "https://github.com/Vvlladd/acp-core/releases/download/"
            + runtime["tag"] + "/" + runtime["asset"], "Unexpected runtime download URL")

    link_count = 0
    for name in sorted(actual):
        if not name.endswith(".md"):
            continue
        path = ROOT / name
        body = re.sub(r"```[\s\S]*?```", "", path.read_text())
        for target in re.findall(r"\]\(([^)]+)\)", body):
            if target.startswith(("https://", "http://", "mailto:", "#")):
                continue
            target, _, fragment = target.partition("#")
            target = unquote(target)
            require(not Path(target).is_absolute(), f"Absolute local link in {name}: {target}")
            resolved = (path.parent / target).resolve()
            boundary = plugin if path.is_relative_to(plugin) else ROOT
            require(resolved.is_relative_to(boundary), f"Escaping link in {name}: {target}")
            require(resolved.exists(), f"Missing link in {name}: {target}")
            if fragment and resolved.is_relative_to(plugin / "skills") and resolved.suffix == ".md":
                require(fragment in anchors(resolved),
                        f"Missing section in {name}: {target}#{fragment}")
            link_count += 1
    print(json.dumps({"ok": True, "files": len(actual), "localLinks": link_count,
                      "pluginVersion": portable["version"], "manualConfirmationScenariosListed": scenarios,
                      "nativeApprovalContractTests": contract_tests,
                      "auditRecoveryTests": audit_tests,
                      "retentionContractTests": retention_tests,
                      "flowHelperTests": flow_tests,
                      "simulatorHandoffTests": int(count.group(1)),
                      "runtimeIncluded": False}, indent=2))


if __name__ == "__main__":
    try:
        main()
    except (ValueError, KeyError, TypeError, OSError, UnicodeError) as error:
        print(f"Package check failed: {error}", file=sys.stderr)
        sys.exit(1)

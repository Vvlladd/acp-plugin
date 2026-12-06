"""Read-only host checks. A match identifies a run to poll and grants no authority."""

import argparse
import json
import re
import sys
import uuid


class Hold(ValueError):
    pass


def require(condition, reason):
    if not condition:
        raise Hold(reason)


def unique_keys(pairs):
    obj = dict(pairs)
    require(len(obj) == len(pairs), "duplicate JSON key")
    return obj


def read_json(stream, limit=1024 * 1024):
    data = stream.read(limit + 1)
    require(len(data) <= limit, "input exceeds the local comparison limit")
    return json.loads(data, object_pairs_hook=unique_keys)


def preflight_workers(request, report):
    require(set(request) <= {"task", "selection", "reviewer", "inspectImages", "expectedChecks"},
            "unsupported request options")
    require(type(report["preflightVersion"]) is int and report["preflightVersion"] == 1
            and report["mode"] == "audit"
            and report["blocked"] is False, "missing or blocked audit preflight")
    workers = {}
    for worker in report["workers"]:
        role = worker["role"]
        require(role in {"verifier", "reviewer", "security"} and role not in workers,
                "unexpected or duplicate worker")
        assignment = worker["assignment"]
        require(isinstance(assignment.get("provider"), str) and assignment["provider"]
                and isinstance(assignment.get("model"), str) and assignment["model"]
                and worker.get("issue") is None, "incomplete or unavailable assignment")
        workers[role] = assignment
    require(workers, "empty worker selection")
    if "auditOptionsVersion" in report:
        require(type(report["auditOptionsVersion"]) is int and report["auditOptionsVersion"] == 1,
                "unsupported audit options")
        require(report.get("expectedChecks") == workers == request.get("expectedChecks"),
                "copy the exact preflight expectedChecks into the request")
    else:
        require(not {"reviewer", "inspectImages", "expectedChecks"}.intersection(request),
                "owner lacks audit options")
    if "reviewer" in request:
        require(report["selection"] == "auditReviewer" and "reviewer" in workers
                and workers["reviewer"] == request["reviewer"], "one-run reviewer mismatch")
    else:
        require(report["selection"] == "savedTeam", "expected saved audit team")
    require(type(request.get("inspectImages", False)) is bool, "invalid visual selection")
    if request.get("inspectImages"):
        require("reviewer" in workers, "image inspection requires a reviewer")
    return workers


def recover(request, workers, status, repo, state):
    require(status["historyIncomplete"] is False and isinstance(status["runs"], list)
            and all(type(status[k]) is int and status[k] == 0
                    for k in ("skippedEventLines", "incompatibleEventLines")), "incomplete history")
    require(status["stateDir"] == state and all(
        run["repoRoot"] == repo and run["stateDir"] == state for run in status["runs"]
    ), "repository or state directory changed")
    task_id = request["task"]["id"]
    require(task_id.startswith("audit-") and uuid.UUID(task_id[6:]).version == 4
            and str(uuid.UUID(task_id[6:])) == task_id[6:],
            "recovery needs the original fresh task UUID")
    matches = [run for run in status["runs"] if run["task"]["id"] == task_id]
    if not matches and "expectedChecks" in request:
        selection = request["selection"]
        target = selection["target"]
        full_id = r"(?:[0-9a-f]{40}|[0-9a-f]{64})"
        if (target["kind"] == "revision" and re.fullmatch(full_id, target["revision"])
                and re.fullmatch(full_id, selection["baseRef"])):
            # Only the host can check continuity of the owner, state, permissions and retry count.
            return {"action": "verifyReplayConditions"}
    require(matches, "no matching task recorded")
    require(len(matches) == 1, "ambiguous task identity")
    run = matches[0]
    execution = run["execution"]
    require(run["task"] == request["task"]
            and execution["mode"] == "audit" and execution["auditSelection"] == request["selection"]
            and execution.get("guardedAudit", False) is ("expectedChecks" in request)
            and execution.get("inspectImages", False) is request.get("inspectImages", False)
            and execution.get("leadOwnerRunId") is None and execution.get("authorizedAuditSelection") is None,
            "recorded request differs")
    steps = dict(execution["steps"])
    steps.setdefault("security", False)
    expected = {"verify": "verifier" in workers, "review": "reviewer" in workers,
                "security": "security" in workers}
    require(steps.keys() == expected.keys() and all(steps[k] is v for k, v in expected.items())
            and all(execution["assignments"][role] == choice for role, choice in workers.items()),
            "recorded checks or assignments differ")
    return {"action": "inspect", "runId": str(uuid.UUID(run["runId"]))}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="action", required=True)
    commands.add_parser("new-id")
    for action in ("check", "recover"):
        command = commands.add_parser(action)
        command.add_argument("request")
        command.add_argument("preflight")
        if action == "recover":
            command.add_argument("repo")
            command.add_argument("state")
    args = parser.parse_args()
    if args.action == "new-id":
        print("audit-" + str(uuid.uuid4()))
        return 0
    try:
        with open(args.request, "rb") as src:
            request = read_json(src)
        with open(args.preflight, "rb") as src:
            workers = preflight_workers(request, read_json(src))
        if args.action == "check":
            print(json.dumps({"action": "matchedPreflight", "workers": workers}))
        else:
            status = read_json(sys.stdin.buffer, 16 * 1024 * 1024)
            print(json.dumps(recover(request, workers, status, args.repo, args.state)))
        return 0
    except Hold as error:
        reason = str(error)
    except (OSError, ValueError, KeyError, TypeError, AttributeError, RecursionError):
        reason = "unreadable or unsupported evidence"
    print(json.dumps({"action": "hold", "reason": reason}))
    return 2


if __name__ == "__main__":
    sys.exit(main())

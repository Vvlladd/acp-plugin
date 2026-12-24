"""Request one host-run simulator test from a sandboxed ACP worktree."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import signal
import subprocess
import sys
import tempfile
import time
import uuid


def git(root, *args, **kwargs):
    return subprocess.run(
        ["/usr/bin/git", "--no-optional-locks", "-c", "core.fsmonitor=false",
         "-c", "core.hooksPath=/dev/null", *args], cwd=root,
        check=True, timeout=60, **kwargs,
    )


def snapshot(root, *, scratch=None):
    """Capture tracked edits only. Ignored build products never enter the copy."""
    head = git(root, "rev-parse", "HEAD", stdout=subprocess.PIPE).stdout.decode().strip()
    with tempfile.TemporaryFile(dir=scratch) as stream:
        git(root, "ls-files", "--others", "--exclude-standard", "--", stdout=stream)
        if stream.tell():
            raise ValueError("untracked inputs cannot be included in this check")
        git(root, "diff", "--binary", "--full-index", "--no-ext-diff", "--no-textconv",
            "--no-renames", head, "--", stdout=stream)
        if stream.tell() > 8 * 1024 * 1024:
            raise ValueError("patch exceeds 8 MiB")
        stream.seek(0)
        patch = stream.read()
    digest = hashlib.sha256(head.encode() + b"\0" + patch).hexdigest()
    return head, patch, digest


def marker(root, job):
    key = hashlib.sha256(os.fsencode(job)).hexdigest()
    return root / ".acp" / ("simulator-" + key)


def pending(root, job):
    path = marker(root, job)
    if path.parent.is_symlink() or path.is_symlink() or not path.is_file():
        raise ValueError("no valid pending worker request")
    with path.open("rb") as stream:
        match = re.fullmatch(rb"([0-9a-f]{32}) ([0-9a-f]{64})", stream.read(98))
    if not match:
        raise ValueError("invalid worker request")
    return tuple(value.decode("ascii") for value in match.groups())


def request(root, job, timeout):
    path = marker(root, job)
    if job.exists() or path.exists():
        raise ValueError("use a new job path for every request")
    path.parent.mkdir(exist_ok=True)
    if path.parent.is_symlink():
        raise ValueError("expected a private .acp directory")
    # Apple's git shim needs a writable temporary directory inside the sandbox.
    os.environ["TMPDIR"] = str(path.parent)
    git(root, "check-ignore", "-q", "--", str(path))
    _, _, digest = snapshot(root, scratch=path.parent)
    nonce = uuid.uuid4().hex
    with path.open("x") as stream:
        stream.write(nonce + " " + digest)
    try:
        deadline = time.monotonic() + timeout
        receipt = job / "result.json"
        while not receipt.is_file():
            if time.monotonic() >= deadline:
                raise TimeoutError("host simulator check timed out")
            time.sleep(0.5)
        result = json.loads(receipt.read_text())
        if (result["nonce"] != nonce or result["digest"] != digest
                or result["worktree"] != str(root)
                or snapshot(root, scratch=path.parent)[2] != digest):
            raise ValueError("stale simulator result or changed worktree")
        print(json.dumps(result))
        return 0 if result["passed"] is True else 1
    finally:
        path.unlink(missing_ok=True)


def run_test(options, source):
    if os.environ.get("XCODE_XCCONFIG_FILE"):
        raise ValueError("XCODE_XCCONFIG_FILE can override the isolated build settings")
    job = options.job
    project = (source / options.project).resolve(strict=True)
    project.relative_to(source)
    kind = {".xcodeproj": "-project", ".xcworkspace": "-workspace"}[project.suffix]
    device = str(options.device).upper()
    bundle = job / "tests.xcresult"
    args = [kind, str(project), "-scheme", options.scheme,
            "-destination", f"platform=iOS Simulator,id={device}",
            "-parallel-testing-enabled", "NO", "-resultBundlePath", str(bundle)]
    if options.only_testing:
        args.append("-only-testing:" + options.only_testing)
    args.extend(["CODE_SIGNING_ALLOWED=NO", "test"])
    if options.seed:
        helper = Path(__file__).resolve().with_name("xcode_cache.py")
        command = [sys.executable, "-I", str(helper), "--seed", str(options.seed),
                   "--output", str(job / "build"), "--", *args]
    else:
        command = ["/usr/bin/xcodebuild", "-derivedDataPath", str(job / "DerivedData"), *args]
    with (job / "xcodebuild.log").open("xb") as log, subprocess.Popen(
        command, cwd=source, stdout=log, stderr=subprocess.STDOUT, start_new_session=True,
    ) as process:
        try:
            process.wait(timeout=options.timeout)
        except (subprocess.TimeoutExpired, KeyboardInterrupt):
            # A seeded build has a Python parent and an xcodebuild child.
            os.killpg(process.pid, signal.SIGKILL)
            raise
    if not bundle.exists():
        raise ValueError("no test bundle, inspect xcodebuild.log")
    summary = json.loads(subprocess.check_output(
        ["/usr/bin/xcrun", "xcresulttool", "get", "test-results", "summary",
         "--path", str(bundle)], timeout=30))
    devices = {(item["device"]["platform"], item["device"]["deviceId"].upper())
               for item in summary["devicesAndConfigurations"]}
    if devices != {("iOS Simulator", device)}:
        raise ValueError("test bundle has a different simulator destination")
    passed = (process.returncode == 0 and summary["result"] == "Passed"
              and summary["passedTests"] > 0 and summary["failedTests"] == 0
              and summary["skippedTests"] == 0)
    return dict(passed=passed, passedTests=summary["passedTests"],
                failedTests=summary["failedTests"], skippedTests=summary["skippedTests"],
                device=device, scheme=options.scheme, onlyTesting=options.only_testing,
                exitCode=process.returncode)


def host(options):
    root, job = options.worktree, options.job
    nonce, digest = pending(root, job)
    head, patch, actual = snapshot(root)
    if digest != actual or actual != options.reviewed:
        raise ValueError("request does not match the reviewed base and patch")
    job.mkdir(mode=0o700)
    result = dict(nonce=nonce, digest=digest, base=head, worktree=str(root), passed=False)
    try:
        # Build a private copy so further edits cannot change what the host runs.
        source = job / "source"
        git(job, "clone", "--quiet", "--no-checkout", "--shared", str(root), str(source))
        git(source, "checkout", "--quiet", "--detach", head)
        if patch:
            git(source, "apply", "--binary", "-", input=patch)
        if snapshot(source)[2] != digest:
            raise ValueError("private copy differs from the reviewed patch")
        result.update(run_test(options, source))
        if (snapshot(source)[2] != digest or snapshot(root)[2] != digest
                or pending(root, job) != (nonce, digest)):
            raise ValueError("request or source changed during the test")
    except (OSError, ValueError, KeyError, subprocess.SubprocessError) as error:
        result.update(passed=False, error=str(error)[:512])
    temporary = job / "result.tmp"
    temporary.write_text(json.dumps(result))
    temporary.replace(job / "result.json")
    print(json.dumps(result))
    return 0 if result["passed"] else 1


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    actions = parser.add_subparsers(dest="action", required=True)
    worker = actions.add_parser("request", help="worker waits for a one-use receipt")
    inspect = actions.add_parser("inspect", help="lead reviews the base and patch")
    runner = actions.add_parser("run", help="lead runs one reviewed snapshot")
    for action in (worker, inspect, runner):
        action.add_argument("--job", type=Path, required=True)
        action.add_argument("--timeout", type=int, default=600 if action is worker else 300)
    for action in (inspect, runner):
        action.add_argument("--worktree", type=Path, required=True)
    runner.add_argument("--reviewed", required=True)
    runner.add_argument("--project", required=True)
    runner.add_argument("--scheme", required=True)
    runner.add_argument("--device", type=uuid.UUID, required=True)
    runner.add_argument("--only-testing")
    runner.add_argument("--seed", type=Path)
    options = parser.parse_args()
    root = Path.cwd() if options.action == "request" else options.worktree.resolve(strict=True)
    if not options.job.is_absolute() or options.job.is_symlink():
        parser.error("use an absolute, new job directory")
    options.job = options.job.parent.resolve(strict=True) / options.job.name
    if root == options.job or root in options.job.parents or not 1 <= options.timeout <= 1800:
        parser.error("use an external job directory and a timeout of 1–1800 seconds")
    if options.action == "inspect":
        deadline = time.monotonic() + options.timeout
        while not marker(root, options.job).exists():
            if time.monotonic() >= deadline:
                raise TimeoutError("no worker request received")
            time.sleep(0.5)
        head, patch, digest = snapshot(root)
        if pending(root, options.job)[1] != digest:
            raise ValueError("request does not match the current worktree")
        sys.stdout.buffer.write(patch)
        print(f"Base {head}\nReview digest {digest}")
        return 0
    if options.action == "request":
        return request(root, options.job, options.timeout)
    options.worktree = root
    if options.seed:
        options.seed = options.seed.resolve(strict=True)
    return host(options)


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (OSError, ValueError, KeyError, subprocess.SubprocessError) as error:
        sys.exit(f"ACP simulator: {error}")

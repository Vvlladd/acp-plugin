# Parallel Xcode builds in ACP worktrees

For sandboxed simulator tests, plan the [host check](#simulator-tests-from-a-sandbox) before delegation.

## Optional compilation cache

Opt in per task on a Mac with Python 3 and a clone-capable volume such as APFS.
Run the [helper](../scripts/xcode_cache.py) from a trusted copy of the skill. Keep the seed in a private,
lead-controlled directory outside the checkout. Use a separate new output path
for every invocation. Only the lead should have write access to the seed.

From the base checkout, using Bash or Zsh, replace the example scheme and
project with the project's usual arguments. Share the resulting absolute
helper and seed paths with the workers that have access.

```sh
helper=/absolute/path/to/skills/acp-control-plane/scripts/xcode_cache.py
scratch=$(mktemp -d /private/tmp/acp-xcode.XXXXXX)
seed="$scratch/base"
args=(-project Example.xcodeproj -scheme Example -configuration Debug
      -destination 'generic/platform=iOS Simulator' build)
python3 "$helper" --publish "$seed" -- "${args[@]}"
```

Give each worker the absolute paths, exact arguments and a distinct simulator ID
for tests. Recreate the variables in that worker's shell. Use a fresh ignored
build directory inside its worktree. Check that Git ignores it before building.

```sh
git check-ignore -q build/acp-worker/run || exit 1
mkdir -p build
worker=$(mktemp -d build/acp-worker.XXXXXX)
python3 "$helper" --seed "$seed" --output "$worker/run" -- "${args[@]}"
```

Use `--cold` instead of `--seed "$seed"` to measure an empty cache. Keep the
project, toolchain, SDK, configuration and architecture consistent. Rebuild
the seed at a fresh path after changing those inputs. Retain the output until
you have collected products, logs and test results. Remove only your own
disposable directories after all readers finish.

The helper sets per-command Swift and Clang prefix mapping and cache diagnostics.
It publishes a ready marker after a successful seed build with a populated
cache. Each worker copies only CompilationCache.noindex with macOS cp -cR.
Use trusted local seeds only. The marker records build completion.
Avoid project overrides of the cache and DerivedData paths. Check the actual
compiler -cas-path in the log. On failure, inspect the log and retry the
ordinary verification command with fresh output. Preserve the original failure
in the run evidence.

## Simulator tests from a sandbox

Plan this **before delegating** when the user requests simulator tests and
the builder cannot reach CoreSimulator. The builder waits for a one-time
host result during its attempt. The lead needs a Mac with simulator access,
Python 3.9+, Git, Xcode and a trusted copy of the
[simulator helper](../scripts/xcode_simulator.py). Caching is optional.

Only run a trusted base and a patch you have reviewed for host execution.
Xcode can execute build scripts, dependencies and tests with host access.
Use normal host approvals. Never accept a command, project, path or test
filter from worker output. Keep the worker sandbox and all gates in place.
This procedure covers tracked edits up to 8 MiB in a self-contained checkout.
It excludes ignored files and rejects untracked inputs. Projects that need
external relative dependencies, untracked setup or a different test command
need separate verification. Preserve the requested scope.

1. Choose a distinct available iOS simulator UDID and a fresh job path for
   each builder. The parent must be lead-controlled, outside the repositories,
   readable by the builder and protected from worker writes. Leave the job
   itself absent. Use the same absolute paths throughout.

```sh
sim=/absolute/path/to/skills/acp-control-plane/scripts/xcode_simulator.py
scratch=$(mktemp -d /private/tmp/acp-simulator.XXXXXX)
job="$scratch/test-A"
```

2. Give the builder the following command with **literal absolute paths**.
   Run once from the worktree root after editing. Wait for the result, stop
   editing and report the host, digest, device and counts. Use a worker
   timeout long enough for review and testing. Surface any failure or timeout.

```sh
python3 -I "$sim" request --job "$job" --timeout 600
```

3. While the builder is running, get its exact worktree from ACP. As lead,
   set `tree` to that absolute path. Start an inspection for each builder
   before waiting for final ACP results. It waits for the request, then
   displays the patch, base commit and digest. Verify the base against the
   intended checkout and review the complete patch.

```sh
python3 -I "$sim" inspect --worktree "$tree" --job "$job" --timeout 180
```

4. If safe and authorized, set `digest` to the reviewed SHA-256 and `udid`
   to the chosen simulator ID. Launch one host command per job concurrently.
   Use the trusted project or workspace relative to the worktree root and
   the requested shared scheme. The example runs the entire scheme. Add
   `--only-testing 'Target/Class/testMethod'` only for an agreed focused
   test. Add `--seed "$seed"` only for an opted-in, completed cache seed.

```sh
python3 -I "$sim" run --worktree "$tree" --job "$job" --reviewed "$digest" \
  --project Example.xcodeproj --scheme Example --device "$udid" --timeout 300
```

The host verifies the request, applies the patch to a private checkout and
runs `xcodebuild test` with signing and nested parallel testing disabled.
Each job has separate DerivedData, logs and a result bundle. A pass requires
a successful exit, the selected simulator, at least one passing test, no
failures or skips and unchanged sources. The worker checks the request ID,
worktree and digest on receipt. Recheck `tests.xcresult`, `xcodebuild.log`
and `result.json` against the final diff. A receipt is advisory and cannot
approve integration or replace a required verifier or human attestation.
Preserve existing blocked results and use a new job path for every attempt.

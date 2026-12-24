# Parallel Xcode builds in ACP worktrees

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
in the run evidence. If the sandbox blocks simulator access, rerun the tests on
the host against the exact worker revision using fresh output. Report who ran
each check and preserve the original worker result.

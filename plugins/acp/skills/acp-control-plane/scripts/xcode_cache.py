"""Opt-in local Xcode builds with a completed seed and private worker caches."""

import argparse
import os
from pathlib import Path
import subprocess
import sys
import time


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--publish", type=Path, help="new trusted seed directory")
    mode.add_argument("--seed", type=Path, help="completed seed to clone")
    mode.add_argument("--cold", action="store_true", help="start empty")
    parser.add_argument("--output", type=Path, help="new private worker directory")
    parser.add_argument("args", nargs=argparse.REMAINDER, help="-- followed by xcodebuild arguments")
    options = parser.parse_args()
    if bool(options.output) == bool(options.publish):
        parser.error("--output is required for workers and forbidden for --publish")
    args = options.args
    if len(args) < 2 or args[0] != "--":
        parser.error("supply -- followed by xcodebuild arguments")
    if os.environ.get("XCODE_XCCONFIG_FILE"):
        parser.error("XCODE_XCCONFIG_FILE can override private cache paths")
    for arg in args[1:]:
        if arg.startswith(("-derivedDataPath", "-xcconfig", "COMPILATION_CACHE_")):
            parser.error(f"conflicting Xcode option: {arg}")

    start = time.monotonic()
    destination = options.publish or options.output
    root = destination.parent.resolve(strict=True) / destination.name
    cache = root / "CompilationCache.noindex"
    if options.seed:
        seed = options.seed.resolve(strict=True)
        source = seed / cache.name
        if not (seed / "ready").is_file() or source.is_symlink() or not source.is_dir():
            parser.error("expected a completed ACP seed")
        if seed == root or seed in root.parents:
            parser.error("worker output must be outside the seed")
        if not any(source.iterdir()):
            parser.error("empty compilation cache")

    # Exclusive creation prevents concurrent writers and reuse after interruption.
    root.mkdir(mode=0o700)
    if options.seed:
        subprocess.run(["/bin/cp", "-cR", str(source), str(cache)], check=True)

    settings = [
        "COMPILATION_CACHE_ENABLE_CACHING=YES",
        "COMPILATION_CACHE_ENABLE_DIAGNOSTIC_REMARKS=YES",
        f"COMPILATION_CACHE_CAS_PATH={cache}",
        "SWIFT_ENABLE_PREFIX_MAPPING=YES",
        "SWIFT_ENABLE_PROJECT_PREFIX_MAPPING=YES",
        "CLANG_ENABLE_PREFIX_MAPPING=YES",
        "CLANG_ENABLE_PROJECT_PREFIX_MAPPING=YES",
    ]
    print(f"ACP cache setup {time.monotonic() - start:.3f}s", flush=True)
    result = subprocess.run([
        "/usr/bin/xcodebuild", *args[1:], "-derivedDataPath", str(root / "DerivedData"),
        *settings,
    ])
    if result.returncode:
        return result.returncode
    if options.publish:
        if not cache.is_dir() or cache.is_symlink() or not any(cache.iterdir()):
            sys.exit("Xcode produced no usable compilation cache")
        (root / "ready").touch(exist_ok=False)
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (OSError, subprocess.CalledProcessError) as error:
        sys.exit(f"ACP Xcode cache: {error}")

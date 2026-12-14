#!/usr/bin/env python3
"""Test runner helper for Makefile - handles Windows pytest cleanup issue."""

import re
import subprocess  # subprocess only with fixed argv lists, never shell=True  # nosec B404
import sys

# Real test outcomes. Any FAILED/ERROR line means at least one test really
# failed, so the Windows temp-cleanup suppression below must NOT apply.
_TEST_FAILURE_RE = re.compile(r"^(?:FAILED|ERROR)\s+\S", re.MULTILINE)
# The known benign teardown noise: pytest cannot delete its temp dir because a
# file handle is still open on Windows.
_CLEANUP_PERMISSION_RE = re.compile(
    r"PermissionError: \[WinError 5\][^\n]*(?:Access is denied|Access denied)",
    re.IGNORECASE,
)


def run_tests(args):
    """Run pytest and handle Windows cleanup issue."""
    cmd = [sys.executable, "-m", "pytest"] + args
    result = subprocess.run(
        cmd, capture_output=True, text=True
    )  # argv list without shell; executable is sys.executable or a resolved, configured tool path  # nosec B603

    # Only suppress the known temp-dir cleanup noise, never a real test
    # failure (any FAILED/ERROR test line disables the suppression).
    if result.returncode != 0:
        combined_output = result.stdout + result.stderr
        if not _TEST_FAILURE_RE.search(combined_output) and _CLEANUP_PERMISSION_RE.search(
            combined_output
        ):
            # Suppress the traceback, only print test results
            if result.stdout:
                print(result.stdout)
            print(
                "WARNING: Detected pytest Windows cleanup issue (PermissionError on temp dir cleanup) - treating as test pass",
                file=sys.stderr,
            )
            return 0

    # Normal case: print all output
    if result.stdout:
        print(result.stdout)
    if result.stderr:
        print(result.stderr, file=sys.stderr)

    return result.returncode


def run_tests_verbose(args):
    """Run pytest with verbose output."""
    return run_tests(["-vv"] + args)


def main():
    if len(sys.argv) < 2:
        print("Usage: python test_runner.py <command> [args...]")
        sys.exit(1)

    cmd = sys.argv[1]
    args = sys.argv[2:]

    if cmd == "test":
        sys.exit(run_tests(["-q", "-p", "no:faulthandler", "-p", "no:cacheprovider"] + args))
    elif cmd == "test-v":
        sys.exit(run_tests(["-vv"] + args))
    elif cmd == "test-one":
        sys.exit(run_tests(["-vv"] + args))
    else:
        print(f"Unknown command: {cmd}")
        sys.exit(1)


if __name__ == "__main__":
    main()

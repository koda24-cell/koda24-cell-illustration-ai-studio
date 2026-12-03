"""Run the existing spec harness against the exact production instruction."""
import argparse
import re
import subprocess
import sys
from pathlib import Path

def gate(base, head, job):
    actual = subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip()
    if not re.fullmatch(r"[0-9a-f]{40}", head) or actual != head:
        raise ValueError("Production commit mismatch")
    if not re.fullmatch(r"jobs/[A-Za-z0-9_./-]+\.ya?ml", job) or any(
            part in ("", ".", "..") for part in job.split("/")):
        raise ValueError("Invalid production job path")
    subprocess.run([sys.executable, "-B", str(Path(__file__).with_name("harness.py")),
                    "pr-check", "--base", base, "--strict"], check=True)
    paths = subprocess.check_output(["git", "--literal-pathspecs", "diff", "--no-renames",
                                     "--name-only", "--diff-filter=AM", "-z",
                                     base + "...HEAD", "--", job]).split(b"\0")
    if job.encode() not in paths:
        raise ValueError("Job must be added or changed in the validated spec branch")
    entry = subprocess.check_output(["git", "--literal-pathspecs", "ls-tree", "HEAD", "--", job])
    if not entry.startswith((b"100644 blob ", b"100755 blob ")):
        raise ValueError("Job must be a tracked regular file")
    path = Path(job)
    if not path.is_file() or path.is_symlink() or path.absolute() != path.resolve():
        raise ValueError("Invalid production job file")
    original = subprocess.check_output(["git", "show", "HEAD:" + job])
    if original != path.read_bytes():
        raise ValueError("Production job differs from validated commit")
    print("Spec-first production preflight PASS: " + head)

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base", required=True)
    parser.add_argument("--head", required=True)
    parser.add_argument("--job", required=True)
    args = parser.parse_args()
    try:
        gate(args.base, args.head, args.job)
    except (ValueError, OSError, subprocess.CalledProcessError) as exc:
        print("BLOCKED: " + str(exc), file=sys.stderr)
        return 1
    return 0

if __name__ == "__main__":
    sys.exit(main())

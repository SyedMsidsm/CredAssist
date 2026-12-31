"""Stops a commit that contains a key. Prints file names only, never the key."""
import re
import subprocess
import sys

PATTERNS = [
    re.compile(r"pt_(?:live|test)_[A-Za-z0-9_-]{16,}"),
    re.compile(r"ADAPTION_API_KEY[ \t]*[=:][ \t]*[\"']?[A-Za-z0-9_-]{6,}"),
    # a database address that carries a password, except a local one
    re.compile(r"postgres(?:ql)?://[^\s:/@]+:[^\s@]+@(?!localhost|127\.0\.0\.1|db[:/])[^\s\"']+"),
]


def find_keys(text: str) -> list[str]:
    return [m.group(0) for p in PATTERNS for m in p.finditer(text)]


def git(*args: str) -> bytes:
    return subprocess.run(["git", *args], check=True, capture_output=True).stdout


def main() -> int:
    bad = []
    for name in git("diff", "--cached", "--name-only", "-z", "--diff-filter=ACMR").split(b"\0"):
        if not name:
            continue
        path = name.decode("utf-8", "replace")
        if find_keys(git("show", f":{path}").decode("utf-8", "ignore")):
            bad.append(path)
    for path in bad:
        print(f"Commit blocked: {path} looks like it holds a key or password.", file=sys.stderr)
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())

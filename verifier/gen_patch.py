#!/usr/bin/env python3
"""生成 solution/fix.patch（相对项目根 a/ → b/），并用 git apply + 全树比对校验。"""
import filecmp
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

VERIFIER_DIR = Path(__file__).resolve().parent
ROOT = VERIFIER_DIR.parent
SKIP_DIRS = {".venv", "node_modules", "dist", "__pycache__", ".pytest_cache", ".git"}
IGNORE = shutil.ignore_patterns(".venv", "node_modules", "dist", "__pycache__", ".pytest_cache", "*.db", "*.db-wal", "*.db-shm")
GIT_ENV = dict(os.environ, GIT_AUTHOR_NAME="Shanfan Task Authors", GIT_AUTHOR_EMAIL="task@example.invalid", GIT_COMMITTER_NAME="Shanfan Task Authors", GIT_COMMITTER_EMAIL="task@example.invalid")


def git(args, cwd):
    return subprocess.run(["git", "-c", "core.autocrlf=false"] + args, cwd=str(cwd), env=GIT_ENV, stdout=subprocess.PIPE, stderr=subprocess.PIPE)


def files_of(base: Path):
    out = []
    for path in sorted(base.rglob("*")):
        if not path.is_file():
            continue
        if any(part in SKIP_DIRS for part in path.parts):
            continue
        if path.suffix in {".db", ".db-wal", ".db-shm"}:
            continue
        out.append(path)
    return out


def main() -> int:
    workspace = ROOT / "workspace" / "shanfan-roastery"
    solution = ROOT / "solution" / "shanfan-roastery"
    tmp = Path(tempfile.mkdtemp(prefix="shanfan-patch-"))
    try:
        repo = tmp / "repo"
        shutil.copytree(workspace, repo, ignore=IGNORE)
        git(["init", "-b", "main"], repo)
        git(["add", "-A"], repo)
        git(["commit", "-m", "base workspace"], repo)
        shutil.copytree(solution, repo, ignore=IGNORE, dirs_exist_ok=True)
        git(["add", "-A"], repo)
        diff = git(["diff", "--cached", "--no-color"], repo)
        patch = diff.stdout.decode("utf-8").replace("\r\n", "\n")
        target = ROOT / "solution" / "fix.patch"
        target.write_bytes(patch.encode("utf-8"))
        changed = [line for line in patch.splitlines() if line.startswith("diff --git ")]
        print("files in patch: %d" % len(changed))
        for line in changed:
            print("  " + line)
        check_dir = tmp / "check"
        shutil.copytree(workspace, check_dir, ignore=IGNORE)
        git(["init", "-b", "main"], check_dir)
        applied = git(["apply", "--check", str(target)], check_dir)
        print("git apply --check exit: %d %s" % (applied.returncode, applied.stderr.decode("utf-8", errors="replace").strip()))
        if applied.returncode != 0:
            return 1
        applied = git(["apply", str(target)], check_dir)
        if applied.returncode != 0:
            print("git apply failed: " + applied.stderr.decode("utf-8", errors="replace"))
            return 1
        mismatches = []
        for path in files_of(solution):
            other = check_dir / path.relative_to(solution)
            if not other.is_file() or not filecmp.cmp(path, other, shallow=False):
                mismatches.append(str(path.relative_to(solution)))
        extra = []
        for path in files_of(check_dir):
            if not (solution / path.relative_to(check_dir)).is_file():
                extra.append(str(path.relative_to(check_dir)))
        print("apply result mismatches: %d extra: %d" % (len(mismatches), len(extra)))
        for rel in (mismatches + extra)[:10]:
            print("  " + rel)
        print("RESULT: %s" % ("PASS" if not mismatches and not extra else "FAIL"))
        return 0 if not mismatches and not extra else 1
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    sys.exit(main())

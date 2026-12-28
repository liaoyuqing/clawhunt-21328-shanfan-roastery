#!/usr/bin/env python3
"""AC1 包完整性检查：题包五件套与关键引用齐全，缺项退出 1。"""
import sys
from pathlib import Path

VERIFIER_DIR = Path(__file__).resolve().parent
ROOT = VERIFIER_DIR.parent

REQUIRED = [
    "README.md",
    "task/brief.md",
    "task/contract.md",
    "task/issues/r1-double-complete.md",
    "task/issues/r2-oversell.md",
    "task/issues/r3-time-and-grams.md",
    "workspace/shanfan-roastery/api/app/main.py",
    "workspace/shanfan-roastery/api/requirements.txt",
    "workspace/shanfan-roastery/web/package.json",
    "workspace/shanfan-roastery/web/package-lock.json",
    "workspace/shanfan-roastery/web/src/App.tsx",
    "workspace/shanfan-roastery/data/legacy_import.json",
    "workspace/shanfan-roastery/tests/conftest.py",
    "solution/README.md",
    "solution/fix.patch",
    "solution/shanfan-roastery/api/app/backfill.py",
    "solution/shanfan-roastery/api/app/idempotency.py",
    "solution/shanfan-roastery/web/src/cache.ts",
    "solution/shanfan-roastery/web/src/components/CompleteRoastDialog.tsx",
    "verifier/run_all.py",
    "verifier/check_uniqueness.py",
    "verifier/ui/run_ui.mjs",
    "verifier/ui/package.json",
    "provenance/README.md",
    "provenance/files.csv",
    "provenance/THIRD_PARTY.md",
    "provenance/LICENSE-MIT.txt",
    "provenance/LICENSE-CC-BY-4.0.txt",
    "provenance/LICENSE-OFL-1.1.txt",
    "verification/README.md",
    "docs/checks/ac-states.log",
]


def main() -> int:
    missing = [rel for rel in REQUIRED if not (ROOT / rel).is_file()]
    print("[AC1] package root: " + str(ROOT.name))
    for rel in REQUIRED:
        print(("[AC1] PRESENT " if (ROOT / rel).is_file() else "[AC1] MISSING ") + rel)
    if missing:
        print("[AC1] RESULT: FAIL missing=%d" % len(missing))
        return 1
    issues = sorted(p.name for p in (ROOT / "task" / "issues").glob("*.md"))
    print("[AC1] issues: " + ", ".join(issues))
    print("[AC1] RESULT: PASS required=%d" % len(REQUIRED))
    return 0


if __name__ == "__main__":
    sys.exit(main())

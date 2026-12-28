#!/usr/bin/env python3
"""AC5 唯一性与来源授权检查：指纹零重叠、许可原文在位、files.csv 覆盖工程文件。"""
import csv
import json
import sys
from pathlib import Path

VERIFIER_DIR = Path(__file__).resolve().parent
ROOT = VERIFIER_DIR.parent

PRIOR_WORDS = ["会员", "跳岛", "冷运", "冷链", "试剂", "陶社", "排班", "转诊", "线索撞单", "pg_trgm"]
SCAN_DIRS = ["task", "workspace", "solution", "provenance"]
SKIP_PARTS = {"node_modules", ".venv", "venv", "dist", "__pycache__", ".pytest_cache", "data"}


def main() -> int:
    index = json.loads((VERIFIER_DIR / "uniqueness_index.json").read_text(encoding="utf-8"))
    own = set(t.lower() for t in index["ownTokens"])
    failures = []
    print("[AC5] own fingerprint size: %d" % len(own))
    for item in index["priorSeries"]:
        inter = own & set(t.lower() for t in item["tokens"])
        status = "ZERO-OVERLAP" if not inter else "OVERLAP " + ",".join(sorted(inter))
        print("[AC5] pid=%s %s" % (item["pid"], status))
        if inter:
            failures.append("fingerprint overlap with %s: %s" % (item["pid"], sorted(inter)))
    hits = []
    for base in SCAN_DIRS:
        for path in (ROOT / base).rglob("*"):
            if not path.is_file():
                continue
            if any(part in SKIP_PARTS for part in path.parts):
                continue
            if path.suffix.lower() in {".png", ".jpg", ".jpeg", ".woff", ".woff2", ".ico", ".db"}:
                continue
            text = path.read_text(encoding="utf-8", errors="ignore")
            for word in PRIOR_WORDS:
                if word in text:
                    hits.append((str(path.relative_to(ROOT)), word))
    print("[AC5] prior-topic keyword hits in task/workspace/solution/provenance: %d" % len(hits))
    for rel, word in hits[:20]:
        print("[AC5] HIT %s -> %s" % (rel, word))
        failures.append("prior keyword %s in %s" % (word, rel))
    license_checks = {
        "provenance/LICENSE-MIT.txt": "Permission is hereby granted, free of charge",
        "provenance/LICENSE-CC-BY-4.0.txt": "Attribution 4.0 International",
        "provenance/LICENSE-OFL-1.1.txt": "SIL Open Font License",
    }
    for rel, needle in license_checks.items():
        ok = (ROOT / rel).is_file() and needle in (ROOT / rel).read_text(encoding="utf-8")
        print(("[AC5] LICENSE-OK " if ok else "[AC5] LICENSE-MISSING ") + rel)
        if not ok:
            failures.append("license check failed: " + rel)
    listed = set()
    with (ROOT / "provenance" / "files.csv").open(encoding="utf-8", newline="") as handle:
        for row in csv.DictReader(handle):
            listed.add(row["path"])
    expected = []
    for base in ["task", "workspace/shanfan-roastery", "solution/shanfan-roastery", "verifier"]:
        for path in (ROOT / base).rglob("*"):
            if not path.is_file():
                continue
            if any(part in SKIP_PARTS for part in path.parts):
                continue
            if path.suffix in {".pyc", ".db", ".db-wal", ".db-shm"}:
                continue
            expected.append(str(path.relative_to(ROOT)).replace("\\", "/"))
    missing = [rel for rel in expected if rel not in listed]
    print("[AC5] files.csv rows=%d expected=%d missing=%d" % (len(listed), len(expected), len(missing)))
    for rel in missing[:15]:
        print("[AC5] NOT-LISTED " + rel)
    if missing:
        failures.append("files.csv missing %d files" % len(missing))
    if failures:
        print("[AC5] RESULT: FAIL")
        for item in failures:
            print("[AC5] FAIL-REASON " + item)
        return 1
    print("[AC5] RESULT: PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main())

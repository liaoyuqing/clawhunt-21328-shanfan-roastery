#!/usr/bin/env python3
"""生成 provenance/files.csv：逐文件列作者、生成方式、来源、许可证。"""
import csv
from pathlib import Path

VERIFIER_DIR = Path(__file__).resolve().parent
ROOT = VERIFIER_DIR.parent
SKIP_PARTS = {"node_modules", ".venv", "venv", "dist", "__pycache__", ".pytest_cache"}
SKIP_SUFFIX = {".pyc", ".db", ".db-wal", ".db-shm"}


def rows():
    seen = []
    for base in ["task", "workspace/shanfan-roastery", "solution/shanfan-roastery", "verifier"]:
        for path in sorted((ROOT / base).rglob("*")):
            if not path.is_file():
                continue
            if any(part in SKIP_PARTS for part in path.parts):
                continue
            if path.suffix in SKIP_SUFFIX:
                continue
            seen.append(path)
    for rel in ["README.md", ".gitignore", "provenance/README.md", "provenance/THIRD_PARTY.md",
                "provenance/LICENSE-MIT.txt", "provenance/LICENSE-CC-BY-4.0.txt", "provenance/LICENSE-OFL-1.1.txt"]:
        path = ROOT / rel
        if path.is_file():
            seen.append(path)
    out = []
    for path in seen:
        rel = str(path.relative_to(ROOT)).replace("\\", "/")
        if rel in {"provenance/LICENSE-MIT.txt", "provenance/LICENSE-CC-BY-4.0.txt", "provenance/LICENSE-OFL-1.1.txt"}:
            method = "verbatim-license"
        elif rel.endswith("package-lock.json") or rel.endswith("legacy_import.json"):
            method = "generated-fixture"
        else:
            method = "original-handwritten"
        if "LICENSE" in path.name:
            license_name = "MIT" if "MIT" in path.name else ("CC-BY-4.0" if "CC-BY" in path.name else "OFL-1.1")
        else:
            license_name = "MIT" if rel.startswith(("workspace/", "solution/", "verifier/")) or rel.endswith((".py", ".ts", ".tsx", ".mjs", ".css")) else "CC-BY-4.0"
        if rel.startswith("provenance/THIRD_PARTY.md"):
            license_name = "CC-BY-4.0"
        out.append({"path": rel, "author": "Shanfan Task Authors", "method": method, "source": "original" if method != "verbatim-license" else "SPDX license text / npm package LICENSE", "license": license_name})
    return out


def main() -> int:
    target = ROOT / "provenance" / "files.csv"
    with target.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=["path", "author", "method", "source", "license"])
        writer.writeheader()
        data = rows()
        writer.writerows(data)
    print("files.csv rows: %d" % len(data))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

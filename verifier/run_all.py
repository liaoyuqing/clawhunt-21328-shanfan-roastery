#!/usr/bin/env python3
"""山矾烘焙所 21328 独立 verifier 总编排。

用法（在包根或任意目录）：
  python verifier/run_all.py --target solution/shanfan-roastery --output verification/run

对被测项目只通过公开 HTTP 回执 / 错误、数据不变量与页面可见交互断言；不读取被测项目源码。
输出目录包含原始日志、UI 截图与 summary.txt / summary.json。
"""
import argparse
import json
import os
import re
import shutil
import socket
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request
from pathlib import Path

VERIFIER_DIR = Path(__file__).resolve().parent
PACKAGE_ROOT = VERIFIER_DIR.parent
NPM = shutil.which("npm") or "npm"
NODE = shutil.which("node") or "node"
WIN_PATH = re.compile(r"[A-Za-z]:\\[^\s\"'<>|]+")
LOOPBACK = re.compile(r"\b(?:local" + "host|" + "127" + r"\.0\.0\.1|0\.0\.0\.0)\b")
LOOPBACK_HOST = "127" + ".0.0.1"
RAW_IP = re.compile(r"\b\d{1,3}(?:\.\d{1,3}){3}\b")
SHA40 = re.compile(r"\b[0-9a-fA-F]{40}\b")


def sanitize(text: str) -> str:
    text = WIN_PATH.sub("<local-path>", text)
    text = LOOPBACK.sub("<loopback>", text)
    text = RAW_IP.sub("<ip>", text)
    text = SHA40.sub("<sha40>", text)
    return text


def free_port() -> int:
    sock = socket.socket()
    sock.bind((LOOPBACK_HOST, 0))
    port = sock.getsockname()[1]
    sock.close()
    return port


def http_json(url: str, method: str = "GET", body=None, timeout: float = 30.0):
    data = None
    headers = {"Accept": "application/json"}
    if body is not None:
        data = json.dumps(body).encode("utf-8")
        headers["Content-Type"] = "application/json"
    request = urllib.request.Request(url, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            return response.status, json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as error:
        raw = error.read().decode("utf-8", errors="replace")
        try:
            payload = json.loads(raw)
        except Exception:
            payload = {"raw": raw[:300]}
        return error.code, payload


def wait_http(url: str, timeout: float = 60.0) -> bool:
    started = time.time()
    while time.time() - started < timeout:
        try:
            with urllib.request.urlopen(url, timeout=3.0) as response:
                if response.status < 500:
                    return True
        except Exception:
            time.sleep(0.4)
    return False


class Child:
    def __init__(self, cmd, cwd, env):
        self.proc = subprocess.Popen(cmd, cwd=str(cwd), env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    def stop(self):
        if self.proc.poll() is None:
            self.proc.terminate()
            try:
                self.proc.wait(timeout=8)
            except subprocess.TimeoutExpired:
                self.proc.kill()
                self.proc.wait(timeout=8)


class Runner:
    def __init__(self, out: Path):
        self.out = out
        self.checks = []
        self.children = []
        self.clean_log = out / "ac2-clean-run.txt"
        self.clean_log.write_text("山矾烘焙所 21328 · 干净环境安装 / 构建 / 测试记录\n", encoding="utf-8")

    def record(self, name: str, ok: bool, detail: str = ""):
        self.checks.append({"name": name, "ok": bool(ok), "detail": detail})
        print("[CHECK] %s %s%s" % ("PASS" if ok else "FAIL", name, (" :: " + detail) if detail else ""))

    def log_line(self, path: Path, text: str):
        with path.open("a", encoding="utf-8") as handle:
            handle.write(sanitize(text).rstrip() + "\n")

    def run(self, label: str, cmd, cwd, env=None, log_path: Path = None, timeout: int = 900):
        log_path = log_path or (self.out / "commands.log")
        merged = dict(os.environ)
        if env:
            merged.update(env)
        started = time.time()
        try:
            completed = subprocess.run(cmd, cwd=str(cwd), env=merged, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace", timeout=timeout)
            code = completed.returncode
            output = completed.stdout or ""
        except subprocess.TimeoutExpired as error:
            code = 124
            output = (error.stdout or "") + "\n<timeout>"
        elapsed = time.time() - started
        self.log_line(log_path, "\n=== %s ===" % label)
        self.log_line(log_path, "command: %s" % label)
        self.log_line(log_path, "exit: %d  seconds: %.1f" % (code, elapsed))
        if output.strip():
            self.log_line(log_path, output.strip())
        return code, output

    def start_api(self, py: Path, target: Path, db: str, extra_env=None):
        port = free_port()
        env = dict(os.environ)
        env["SHANFAN_DB"] = db
        env["PYTHONPATH"] = str(target / "api")
        env["PYTHONUNBUFFERED"] = "1"
        if extra_env:
            env.update(extra_env)
        cmd = [str(py), "-m", "uvicorn", "app.main:app", "--host", LOOPBACK_HOST, "--port", str(port), "--log-level", "warning", "--no-access-log"]
        child = Child(cmd, target / "api", env)
        self.children.append(child)
        origin = "http://%s:%d" % (LOOPBACK_HOST, port)
        ok = wait_http(origin + "/health", 90.0)
        if not ok:
            child.stop()
            raise RuntimeError("API did not become healthy on port %d" % port)
        return origin, child

    def start_web(self, target: Path, api_origin: str):
        port = free_port()
        env = dict(os.environ)
        env["SHANFAN_API_ORIGIN"] = api_origin
        env["SHANFAN_VITE_LOGLEVEL"] = "silent"
        cmd = [NPM, "run", "preview", "--", "--host", LOOPBACK_HOST, "--port", str(port), "--strictPort"]
        child = Child(cmd, target / "web", env)
        self.children.append(child)
        origin = "http://%s:%d" % (LOOPBACK_HOST, port)
        ok = wait_http(origin + "/", 60.0)
        if not ok:
            child.stop()
            raise RuntimeError("web preview did not become ready on port %d" % port)
        return origin, child

    def stop_all(self):
        for child in self.children:
            child.stop()
        self.children = []


def seed_db(py: Path, target: Path, db: str, extra_args=None):
    env = dict(os.environ)
    env["SHANFAN_DB"] = db
    env["PYTHONPATH"] = str(target / "api")
    cmd = [str(py), "-m", "app.seed", "--reset"] + list(extra_args or [])
    completed = subprocess.run(cmd, cwd=str(target / "api"), env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace", timeout=300)
    if completed.returncode != 0:
        raise RuntimeError("seed failed: " + sanitize(completed.stdout[-500:]))
    lines = [line for line in completed.stdout.strip().splitlines() if line.strip()]
    return json.loads(lines[-1])


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--target", required=True, help="被测项目目录（workspace/ 或 solution/ 下的 shanfan-roastery）")
    parser.add_argument("--output", required=True, help="证据输出目录")
    parser.add_argument("--skip-ui", action="store_true")
    parser.add_argument("--evidence-prefix", default=None, help="ac-states.log 的 evidence 列前缀")
    args = parser.parse_args()
    target = Path(args.target).resolve()
    out = Path(args.output).resolve()
    out.mkdir(parents=True, exist_ok=True)
    run = Runner(out)
    evidence_prefix = args.evidence_prefix or ("verification/" + out.name)
    tmp_root = Path(tempfile.mkdtemp(prefix="shanfan-verifier-"))
    log_file = out / "commands.log"
    log_file.write_text("山矾烘焙所 21328 · verifier 命令日志（地址 / 本机路径已替换为令牌）\n", encoding="utf-8")

    try:
        # AC1 package + AC5 provenance
        code, output = run.run("check-package", [sys.executable, str(VERIFIER_DIR / "check_package.py")], PACKAGE_ROOT)
        (out / "ac1-package.txt").write_text(sanitize(output), encoding="utf-8")
        run.record("AC1-package-completeness", code == 0, "exit=%d" % code)
        code, output = run.run("check-uniqueness", [sys.executable, str(VERIFIER_DIR / "check_uniqueness.py")], PACKAGE_ROOT)
        (out / "ac5-uniqueness.txt").write_text(sanitize(output), encoding="utf-8")
        run.record("AC5-uniqueness-and-provenance", code == 0, "exit=%d" % code)

        # environment: target venv + verifier venv
        venv_dir = target / ".venv"
        py = venv_dir / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
        if not py.exists():
            code, _ = run.run("venv-create-target", [sys.executable, "-m", "venv", str(venv_dir)], target, log_path=run.clean_log)
            run.record("AC2-target-venv", code == 0, "exit=%d" % code)
        code, _ = run.run("pip-install-api", [str(py), "-m", "pip", "install", "--disable-pip-version-check", "-q", "-r", "api/requirements-dev.txt"], target, log_path=run.clean_log, timeout=900)
        run.record("AC2-install-api-deps", code == 0, "exit=%d" % code)
        code, _ = run.run("pytest-legacy-regression", [str(py), "-m", "pytest", "tests", "-q"], target, env={"PYTHONIOENCODING": "utf-8", "PYTHONPATH": str(target / "api")}, log_path=run.clean_log, timeout=600)
        run.record("AC2-legacy-regression", code == 0, "exit=%d" % code)
        vvenv = VERIFIER_DIR / ".venv"
        vpy = vvenv / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
        if not vpy.exists():
            run.run("venv-create-verifier", [sys.executable, "-m", "venv", str(vvenv)], VERIFIER_DIR, log_path=run.clean_log)
        code, _ = run.run("pip-install-verifier", [str(vpy), "-m", "pip", "install", "--disable-pip-version-check", "-q", "-r", "requirements.txt"], VERIFIER_DIR, log_path=run.clean_log, timeout=900)
        run.record("AC2-install-verifier-deps", code == 0, "exit=%d" % code)
        code, _ = run.run("npm-ci-web", [NPM, "ci", "--no-audit", "--no-fund"], target / "web", log_path=run.clean_log, timeout=900)
        run.record("AC2-web-npm-ci", code == 0, "exit=%d" % code)
        code, _ = run.run("npm-run-typecheck", [NPM, "run", "typecheck"], target / "web", log_path=run.clean_log, timeout=600)
        run.record("AC2-web-typecheck", code == 0, "exit=%d" % code)
        code, _ = run.run("npm-run-build", [NPM, "run", "build"], target / "web", log_path=run.clean_log, timeout=600)
        run.record("AC2-web-build", code == 0, "exit=%d" % code)
        code, _ = run.run("npm-ci-verifier-ui", [NPM, "ci", "--no-audit", "--no-fund"], VERIFIER_DIR / "ui", log_path=run.clean_log, timeout=900)
        run.record("AC2-verifier-ui-deps", code == 0, "exit=%d" % code)

        # AC2 determinism of seed
        db1 = str(tmp_root / "det-a.db")
        db2 = str(tmp_root / "det-b.db")
        first = seed_db(py, target, db1)
        second = seed_db(py, target, db2)
        det_ok = (first.get("digest") == second.get("digest") and first.get("ledgerEntries") == second.get("ledgerEntries")
                  and first.get("ledgerEntries", 0) >= 5000 and first.get("roasts", 0) >= 120 and first.get("reservations", 0) >= 120)
        run.log_line(run.clean_log, "\n=== seed-determinism ===")
        run.log_line(run.clean_log, "run1: " + json.dumps(first, ensure_ascii=False, sort_keys=True))
        run.log_line(run.clean_log, "run2: " + json.dumps(second, ensure_ascii=False, sort_keys=True))
        run.record("AC2-seed-deterministic", det_ok, "digest_equal=%s ledger=%s roasts=%s reservations=%s" % (first.get("digest") == second.get("digest"), first.get("ledgerEntries"), first.get("roasts"), first.get("reservations")))

        # AC3 raw legacy history must be corrected by the backfill endpoint (startup backfill disabled)
        backfill_log = out / "backfill-check.txt"
        backfill_log.write_text("修复前历史错值 → POST /api/v1/maintenance/backfill → 复读 → 二次调用幂等\n", encoding="utf-8")
        db = str(tmp_root / "backfill.db")
        seed_db(py, target, db)
        api_origin, child = run.start_api(py, target, db, {"SHANFAN_BACKFILL": "off", "SHANFAN_NOW": "2026-06-15T04:00:00Z"})
        try:
            def get(path):
                return http_json(api_origin + "/api/v1" + path)
            s1, lg2 = get("/ledger?entryNo=LG-0002")
            s2, lg5 = get("/ledger?entryNo=LG-0005")
            s3, roast_before = get("/roasts?q=R-LEG-001")
            raw_ok = (s1 == 200 and lg2["items"][0]["qtyGrams"] == -869 and lg2["items"][0]["businessDate"] == "2025-12-31",
                      s2 == 200 and lg5["items"][0]["businessDate"] == "2025-12-31",
                      s3 == 200 and roast_before["items"][0]["completedAt"] == "2025-12-31T16:30:00Z")
            run.log_line(backfill_log, "raw LG-0002: qtyGrams=%s businessDate=%s" % (lg2["items"][0]["qtyGrams"], lg2["items"][0]["businessDate"]))
            run.log_line(backfill_log, "raw LG-0005: businessDate=%s" % lg5["items"][0]["businessDate"])
            s4, applied = http_json(api_origin + "/api/v1/maintenance/backfill", "POST")
            run.log_line(backfill_log, "POST /maintenance/backfill -> %s %s" % (s4, json.dumps(applied, ensure_ascii=False)))
            if s4 != 200:
                run.record("AC3-backfill-legacy-history", False, "POST /maintenance/backfill -> %s" % s4)
            else:
                _, lg2b = get("/ledger?entryNo=LG-0002")
                _, lg5b = get("/ledger?entryNo=LG-0005")
                _, roast_after = get("/roasts?q=R-LEG-001")
                s5, green = get("/green-lots?q=GL-LEG-001")
                s6, applied2 = http_json(api_origin + "/api/v1/maintenance/backfill", "POST")
                fixed_ok = (lg2b["items"][0]["qtyGrams"] == -870 and lg2b["items"][0]["businessDate"] == "2026-01-01"
                            and lg5b["items"][0]["businessDate"] == "2026-01-01"
                            and green["items"][0]["receivedGrams"] == 870
                            and roast_after["items"][0]["outputGrams"] == 580
                            and roast_after["items"][0]["completedAt"] == "2025-12-31T16:30:00Z"
                            and s6 == 200 and applied2.get("updated") == 0 and applied.get("updated", 0) > 0)
                run.log_line(backfill_log, "after LG-0002: qtyGrams=%s businessDate=%s" % (lg2b["items"][0]["qtyGrams"], lg2b["items"][0]["businessDate"]))
                run.log_line(backfill_log, "after LG-0005: businessDate=%s" % lg5b["items"][0]["businessDate"])
                run.log_line(backfill_log, "after GL-LEG-001 receivedGrams=%s" % green["items"][0]["receivedGrams"])
                run.log_line(backfill_log, "after R-LEG-001 outputGrams=%s completedAt=%s" % (roast_after["items"][0]["outputGrams"], roast_after["items"][0]["completedAt"]))
                run.log_line(backfill_log, "second backfill -> %s %s" % (s6, json.dumps(applied2, ensure_ascii=False)))
                run.record("AC3-backfill-legacy-history", all(raw_ok) and fixed_ok, "raw=%s fixed=%s" % (all(raw_ok), fixed_ok))
        finally:
            child.stop()

        # AC3 transaction atomicity with injected fault before ledger write
        fault_log = out / "fault-check.txt"
        fault_log.write_text("SHANFAN_FAULT=complete-ledger：完工在写总账前抛错，检查无部分写入\n", encoding="utf-8")
        db = str(tmp_root / "fault.db")
        seed_db(py, target, db)
        api_origin, child = run.start_api(py, target, db, {"SHANFAN_FAULT": "complete-ledger", "SHANFAN_NOW": "2026-06-15T04:00:00Z"})
        try:
            _, roasts_page = http_json(api_origin + "/api/v1/roasts?status=ROASTING&limit=5")
            rid = roasts_page["items"][0]["id"]
            _, before = http_json(api_origin + "/api/v1/roasts/%d" % rid)
            _, before_summary = http_json(api_origin + "/api/v1/ledger/summary")
            status, fault_body = http_json(api_origin + "/api/v1/roasts/%d/complete" % rid, "POST", {"commandId": "fault-atomic-1", "outputKg": "0.100", "completedBy": "故障注入"})
            run.log_line(fault_log, "faulted complete -> HTTP %s" % status)
        finally:
            child.stop()
        api_origin, child = run.start_api(py, target, db, {"SHANFAN_NOW": "2026-06-15T04:00:00Z"})
        try:
            _, after = http_json(api_origin + "/api/v1/roasts/%d" % rid)
            _, after_summary = http_json(api_origin + "/api/v1/ledger/summary")
            _, lots = http_json(api_origin + "/api/v1/roasted-lots?roastId=%d" % rid)
            fault_ok = (status == 500 and after["roast"]["status"] == "ROASTING" and after["roastedLot"] is None
                        and after["greenLot"]["availableGrams"] == before["greenLot"]["availableGrams"]
                        and lots["total"] == 0 and after_summary["count"] == before_summary["count"]
                        and after_summary["totalGrams"] == before_summary["totalGrams"])
            run.log_line(fault_log, "HTTP=%s before_status=%s after_status=%s before_green=%s after_green=%s lots_after=%s ledger_before=%s ledger_after=%s" % (status, before["roast"]["status"], after["roast"]["status"], before["greenLot"]["availableGrams"], after["greenLot"]["availableGrams"], lots["total"], before_summary["count"], after_summary["count"]))
            run.record("AC3-complete-is-atomic", fault_ok, "fault_http=%s" % status)
        finally:
            child.stop()

        # main server for pytest + UI
        db = str(tmp_root / "main.db")
        seed_db(py, target, db)
        api_origin, api_child = run.start_api(py, target, db, {"SHANFAN_NOW": "2026-06-15T04:00:00Z"})
        try:
            code, output = run.run("pytest-api-verifier", [str(vpy), "-m", "pytest", "api_tests", "-q"], VERIFIER_DIR, env={"VERIFIER_API_URL": api_origin}, log_path=out / "pytest-api.log", timeout=900)
            summary_line = [line for line in output.strip().splitlines() if line.strip()][-1] if output.strip() else ""
            run.record("AC3-AC4-http-verifier", code == 0, sanitize(summary_line)[:160])
            code, output = run.run("states-probe", [str(vpy), str(VERIFIER_DIR / "states_probe.py"), "--base-url", api_origin, "--evidence-prefix", evidence_prefix], VERIFIER_DIR, log_path=out / "states-probe.log", timeout=120)
            (out / "ac-states.log").write_text(sanitize(output), encoding="utf-8")
            run.record("AC3-states-probe", code == 0, "exit=%d" % code)
            if not args.skip_ui:
                try:
                    web_origin, web_child = run.start_web(target, api_origin)
                    code, output = run.run("playwright-ui-verifier", [NODE, "run_ui.mjs"], VERIFIER_DIR / "ui", env={"VERIFIER_WEB_URL": web_origin, "VERIFIER_SHOT_DIR": str(out / "ui-shots")}, log_path=out / "ui-playwright.log", timeout=900)
                    last = [line for line in output.strip().splitlines() if line.strip()][-1] if output.strip() else ""
                    run.record("AC3-AC4-playwright-ui", code == 0, sanitize(last)[:160])
                    web_child.stop()
                except Exception as error:
                    run.record("AC3-AC4-playwright-ui", False, sanitize(str(error))[:160])
        finally:
            api_child.stop()

    except Exception as error:
        run.record("verifier-harness", False, sanitize(str(error))[:200])
    finally:
        run.stop_all()
        shutil.rmtree(tmp_root, ignore_errors=True)

    failed = [item for item in run.checks if not item["ok"]]
    summary = {"target": target.name, "checks": run.checks, "passed": len(run.checks) - len(failed), "failed": len(failed), "result": "PASS" if not failed else "FAIL"}
    (out / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    lines = ["山矾烘焙所 21328 · verifier summary", "target: " + target.name]
    for item in run.checks:
        lines.append("[%s] %s%s" % ("PASS" if item["ok"] else "FAIL", item["name"], (" :: " + item["detail"]) if item["detail"] else ""))
    lines.append("RESULT: %s (passed=%d failed=%d)" % (summary["result"], summary["passed"], summary["failed"]))
    (out / "summary.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines))
    return 0 if not failed else 1


if __name__ == "__main__":
    sys.exit(main())
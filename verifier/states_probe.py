#!/usr/bin/env python3
"""对运行中的修复版 API 取固定字段，输出 docs/checks/ac-states.log 的机器可读文本。"""
import argparse
import json
import sys
import urllib.parse
import urllib.request


def get(base, path, params=None):
    url = base.rstrip("/") + "/api/v1" + path
    if params:
        url += "?" + urllib.parse.urlencode(params)
    with urllib.request.urlopen(url, timeout=20) as resp:
        return json.loads(resp.read().decode("utf-8"))


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--base-url", required=True)
    parser.add_argument("--evidence-prefix", default="verification")
    args = parser.parse_args()
    base = args.base_url
    ev = args.evidence_prefix.rstrip("/") + "/pytest-api.log"
    rows = []

    def add(ac, item, expected, actual):
        rows.append((ac, item, str(expected), str(actual), ev))

    def ledger(entry_no):
        items = get(base, "/ledger", {"entryNo": entry_no})["items"]
        return items[0]

    add("AC3", "总账 LG-0001 千克转克", 870, ledger("LG-0001")["qtyGrams"])
    add("AC3", "总账 LG-0002 千克转克", -870, ledger("LG-0002")["qtyGrams"])
    add("AC3", "总账 LG-0003 千克转克", 580, ledger("LG-0003")["qtyGrams"])
    add("AC3", "总账 LG-0004 千克转克", 290, ledger("LG-0004")["qtyGrams"])
    add("AC3", "总账 LG-0002 营业日（上海）", "2026-01-01", ledger("LG-0002")["businessDate"])
    add("AC3", "总账 LG-0004 营业日（上海 23:59）", "2025-12-31", ledger("LG-0004")["businessDate"])
    add("AC3", "总账 LG-0005 营业日（上海 00:00）", "2026-01-01", ledger("LG-0005")["businessDate"])
    greens = {g["code"]: g for g in get(base, "/green-lots", {"limit": 100})["items"]}
    add("AC3", "生豆批 GL-LEG-001 入库克数", 870, greens["GL-LEG-001"]["receivedGrams"])
    add("AC3", "生豆批 GL-LEG-002 入库克数", 290, greens["GL-LEG-002"]["receivedGrams"])
    add("AC3", "生豆批 GL-LEG-001 可用克数", 0, greens["GL-LEG-001"]["availableGrams"])
    roast_items = get(base, "/roasts", {"q": "R-LEG-001"})["items"]
    detail = get(base, "/roasts/%d" % roast_items[0]["id"])
    add("AC3", "历史批次 R-LEG-001 产出入账克数", 580, detail["roast"]["outputGrams"])
    add("AC3", "历史批次 R-LEG-001 完成时间保留", "2025-12-31T16:30:00Z", detail["roast"]["completedAt"])
    add("AC3", "历史熟豆批 RL-LEG-001-1 入账克数", 580, detail["roastedLot"]["gramsIn"])
    for day, key, expected in [
        ("2026-02-28", "completedCount", 1),
        ("2026-03-01", "completedCount", 1),
        ("2026-02-28", "greenInputGrams", 700),
        ("2026-03-01", "greenInputGrams", 600),
        ("2026-02-28", "outputGrams", 455),
        ("2026-03-01", "outputGrams", 390),
        ("2026-01-01", "completedCount", 1),
        ("2026-01-01", "greenInputGrams", 870),
        ("2026-01-01", "outputGrams", 580),
        ("2026-01-01", "reservedGrams", 200),
        ("2025-12-31", "completedCount", 0),
    ]:
        row = get(base, "/reports/daily", {"date": day})["days"][0]
        add("AC3", "日报 %s %s" % (day, key), expected, row[key])
    summary = get(base, "/ledger/summary")
    add("AC3", "总账流水条数不低于 5400", ">=5400", summary["count"])
    order_sum = summary["byAccount"].get("ORDER", 0)
    active = get(base, "/reservations", {"status": "ACTIVE", "limit": 200})["items"]
    add("AC3", "ORDER 账面余额等于有效预留合计", sum(r["qtyGrams"] for r in active), order_sum)
    header = "AC | state_item | expected | actual | evidence"
    print(header)
    bad = 0
    for ac, item, expected, actual, evidence in rows:
        if item.startswith("总账流水条数"):
            ok = int(actual) >= 5400
        elif item.startswith("ORDER"):
            ok = str(expected) == str(actual)
        else:
            ok = str(expected) == str(actual)
        if not ok:
            bad += 1
        print("%s | %s | %s | %s | %s%s" % (ac, item, expected, actual, evidence, "" if ok else " | MISMATCH"))
    print("RESULT: %s (mismatch=%d)" % ("PASS" if bad == 0 else "FAIL", bad))
    return 0 if bad == 0 else 1


if __name__ == "__main__":
    sys.exit(main())

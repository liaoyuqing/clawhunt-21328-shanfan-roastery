from conftest import code_of
from helpers import pick_completed_without_active_reservations, pick_lot


def test_legacy_void_reopen_recomplete_keeps_ledger_and_green_consistent(api):
    detail = pick_completed_without_active_reservations(api)
    rid = detail["roast"]["id"]
    green_id = detail["greenLot"]["id"]
    green_before = detail["greenLot"]["availableGrams"]
    input_grams = detail["roast"]["greenInputGrams"]
    planned_grams = detail["roast"]["plannedGrams"]
    old_lot_id = detail["roastedLot"]["id"]
    void = api.post("/roasts/%d/void" % rid, json={"commandId": "ver-void-%d" % rid, "reason": "回归作废"})
    assert void.status_code == 200, void.text
    assert void.json()["roast"]["status"] == "VOIDED"
    assert len(void.json()["ledgerEntries"]) >= 2
    green_after = api.get("/green-lots/%d" % green_id).json()["greenLot"]["availableGrams"]
    assert green_after == green_before + input_grams
    assert api.get("/roasted-lots/%d" % old_lot_id).json()["roastedLot"]["status"] == "VOIDED"
    assert api.get("/roasted-lots/%d" % old_lot_id).json()["roastedLot"]["availableGrams"] == 0
    again = api.post("/roasts/%d/void" % rid, json={"commandId": "ver-void-2-%d" % rid})
    assert again.status_code == 409 and code_of(again) == "INVALID_STATE"
    replay = api.post("/roasts/%d/void" % rid, json={"commandId": "ver-void-%d" % rid, "reason": "回归作废"})
    assert replay.status_code == 200 and replay.json() == void.json()
    reopen = api.post("/roasts/%d/reopen" % rid, json={"commandId": "ver-reopen-%d" % rid})
    assert reopen.status_code == 200, reopen.text
    assert reopen.json()["roast"]["status"] == "ROASTING"
    assert reopen.json()["roast"]["completedAt"] is None
    reopen_again = api.post("/roasts/%d/reopen" % rid, json={"commandId": "ver-reopen-2-%d" % rid})
    assert reopen_again.status_code == 409 and code_of(reopen_again) == "INVALID_STATE"
    complete = api.post("/roasts/%d/complete" % rid, json={"commandId": "ver-recomplete-%d" % rid, "outputKg": "0.100", "completedBy": "回归员"})
    assert complete.status_code == 200, complete.text
    body = complete.json()
    assert body["roast"]["status"] == "COMPLETED"
    assert body["roast"]["outputGrams"] == 100
    assert body["roastedLot"]["id"] != old_lot_id
    assert body["roastedLot"]["availableGrams"] == 100
    green_final = api.get("/green-lots/%d" % green_id).json()["greenLot"]["availableGrams"]
    assert green_final == green_after - planned_grams


def test_legacy_void_is_blocked_by_active_reservation(api):
    lots = api.get("/roasted-lots", params={"status": "ACTIVE", "limit": 200}).json()["items"]
    target = None
    for lot in lots:
        active = api.get("/reservations", params={"roastedLotId": lot["id"], "status": "ACTIVE"}).json()
        if active["total"] > 0:
            target = lot
            break
    assert target is not None
    rid = target["roastId"]
    response = api.post("/roasts/%d/void" % rid, json={"commandId": "ver-void-blocked-%d" % rid})
    assert response.status_code == 409 and code_of(response) == "RESERVATIONS_ACTIVE"
    assert api.get("/roasts/%d" % rid).json()["roast"]["status"] == "COMPLETED"


def test_legacy_inventory_counts_green_and_roasted(api):
    green = None
    for lot in api.get("/green-lots", params={"limit": 60}).json()["items"]:
        if lot["availableGrams"] >= 300:
            green = lot
            break
    assert green is not None
    counted = green["availableGrams"] - 50
    first = api.post("/inventory/counts", json={"commandId": "ver-cnt-green-%d" % green["id"], "scope": "GREEN", "targetId": green["id"], "countedGrams": counted, "note": "盘亏", "countedBy": "验收员"})
    assert first.status_code == 200, first.text
    assert first.json()["greenLot"]["availableGrams"] == counted
    assert first.json()["count"]["deltaGrams"] == -50
    assert first.json()["ledgerEntry"]["entryType"] == "COUNT_ADJUST"
    replay = api.post("/inventory/counts", json={"commandId": "ver-cnt-green-%d" % green["id"], "scope": "GREEN", "targetId": green["id"], "countedGrams": counted, "note": "盘亏", "countedBy": "验收员"})
    assert replay.status_code == 200 and replay.json() == first.json()
    again = api.post("/inventory/counts", json={"commandId": "ver-cnt-green-2-%d" % green["id"], "scope": "GREEN", "targetId": green["id"], "countedGrams": counted})
    assert again.status_code == 200 and again.json()["count"]["deltaGrams"] == 0
    roasted = None
    for lot in api.get("/roasted-lots", params={"status": "ACTIVE", "limit": 200}).json()["items"]:
        if lot["reservedGrams"] > 0:
            roasted = lot
            break
    assert roasted is not None
    below = api.post("/inventory/counts", json={"commandId": "ver-cnt-bad-%d" % roasted["id"], "scope": "ROASTED", "targetId": roasted["id"], "countedGrams": roasted["reservedGrams"] - 1})
    assert below.status_code == 409 and code_of(below) == "COUNT_BELOW_RESERVED"
    target = roasted["reservedGrams"] + 150
    ok = api.post("/inventory/counts", json={"commandId": "ver-cnt-roast-%d" % roasted["id"], "scope": "ROASTED", "targetId": roasted["id"], "countedGrams": target})
    assert ok.status_code == 200, ok.text
    assert ok.json()["roastedLot"]["availableGrams"] == 150
    listed = api.get("/inventory/counts", params={"scope": "ROASTED", "targetId": roasted["id"]}).json()
    assert listed["total"] >= 1


def test_legacy_filters_pagination_and_detail(api):
    roasting = api.get("/roasts", params={"status": "ROASTING", "limit": 5}).json()
    assert all(r["status"] == "ROASTING" for r in roasting["items"])
    second = api.get("/roasts", params={"status": "ROASTING", "limit": 5, "offset": 5}).json()
    assert roasting["total"] == second["total"]
    assert not ({r["id"] for r in roasting["items"]} & {r["id"] for r in second["items"]})
    found = api.get("/roasts", params={"q": "R-00"}).json()
    assert found["total"] >= 1
    first = roasting["items"][0]
    detail = api.get("/roasts/%d" % first["id"]).json()
    assert set(["roast", "greenLot", "roastedLot", "ledger"]).issubset(detail.keys())
    assert api.get("/roasts/999999").status_code == 404
    lot = pick_lot(api, 0)
    lots = api.get("/roasted-lots", params={"roastId": lot["roastId"]}).json()
    assert lots["total"] >= 1 and all(item["roastId"] == lot["roastId"] for item in lots["items"])
    ledger = api.get("/ledger", params={"account": "GREEN", "limit": 5}).json()
    assert ledger["total"] >= 45 and all(entry["account"] == "GREEN" for entry in ledger["items"])
    month = api.get("/reports/daily", params={"month": "2026-04"}).json()
    assert len(month["days"]) == 30
    assert month["totals"]["completedCount"] == sum(d["completedCount"] for d in month["days"])
    assert api.get("/reports/daily").status_code == 422
    assert api.get("/reports/daily", params={"month": "2026-13"}).status_code == 422

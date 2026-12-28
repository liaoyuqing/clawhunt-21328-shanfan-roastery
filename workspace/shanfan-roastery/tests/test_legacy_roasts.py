from conftest import error_code


def _find_completed_without_active_reservations(client):
    page = client.get("/api/v1/roasts", params={"status": "COMPLETED", "limit": 200}).json()
    for roast in page["items"]:
        detail = client.get("/api/v1/roasts/%d" % roast["id"]).json()
        lot = detail.get("roastedLot")
        if not lot:
            continue
        active = client.get("/api/v1/reservations", params={"roastedLotId": lot["id"], "status": "ACTIVE"}).json()
        if active["total"] == 0:
            return detail
    raise AssertionError("没有找到无有效预留的已完成批次")


def test_roast_filters_and_pagination(client):
    page = client.get("/api/v1/roasts", params={"status": "ROASTING", "limit": 5}).json()
    assert page["total"] == 20
    assert all(item["status"] == "ROASTING" for item in page["items"])
    assert len(page["items"]) == 5
    second = client.get("/api/v1/roasts", params={"status": "ROASTING", "limit": 5, "offset": 5}).json()
    assert not ({i["id"] for i in page["items"]} & {i["id"] for i in second["items"]})
    assert second["total"] == 20
    found = client.get("/api/v1/roasts", params={"q": "R-007"}).json()
    assert found["total"] >= 1
    assert all("R-007" in item["code"] for item in found["items"])
    empty = client.get("/api/v1/roasts", params={"status": "NOPE"}).json()
    assert empty["total"] == 0 and empty["items"] == []


def test_roast_detail_shape(client):
    detail = _find_completed_without_active_reservations(client)
    assert set(["roast", "greenLot", "roastedLot", "ledger"]).issubset(detail.keys())
    assert detail["roast"]["status"] == "COMPLETED"
    assert len(detail["ledger"]) >= 2
    types = {entry["entryType"] for entry in detail["ledger"]}
    assert "ROAST_CONSUME" in types and "ROAST_OUTPUT" in types
    assert detail["greenLot"]["availableGrams"] == detail["greenLot"]["receivedGrams"] + detail["greenLot"]["adjustGrams"] - detail["greenLot"]["consumedGrams"]


def test_void_reopen_recomplete_flow(client):
    detail = _find_completed_without_active_reservations(client)
    roast_id = detail["roast"]["id"]
    green_before = detail["greenLot"]["availableGrams"]
    old_lot_id = detail["roastedLot"]["id"]
    void = client.post("/api/v1/roasts/%d/void" % roast_id, json={"commandId": "legacy-void-1", "reason": "回归作废"})
    assert void.status_code == 200, void.text
    assert void.json()["roast"]["status"] == "VOIDED"
    assert len(void.json()["ledgerEntries"]) >= 2
    assert all(entry["entryType"].startswith("VOID_") for entry in void.json()["ledgerEntries"])
    green_after = client.get("/api/v1/green-lots/%d" % detail["greenLot"]["id"]).json()["greenLot"]["availableGrams"]
    assert green_after == green_before + detail["roast"]["greenInputGrams"]
    lot_after = client.get("/api/v1/roasted-lots/%d" % old_lot_id).json()["roastedLot"]
    assert lot_after["status"] == "VOIDED"
    again = client.post("/api/v1/roasts/%d/void" % roast_id, json={"commandId": "legacy-void-2"})
    assert again.status_code == 409 and error_code(again) == "INVALID_STATE"
    reopen = client.post("/api/v1/roasts/%d/reopen" % roast_id, json={"commandId": "legacy-reopen-1"})
    assert reopen.status_code == 200, reopen.text
    assert reopen.json()["roast"]["status"] == "ROASTING"
    assert reopen.json()["roast"]["completedAt"] is None
    reopen_again = client.post("/api/v1/roasts/%d/reopen" % roast_id, json={"commandId": "legacy-reopen-2"})
    assert reopen_again.status_code == 409 and error_code(reopen_again) == "INVALID_STATE"
    complete = client.post("/api/v1/roasts/%d/complete" % roast_id, json={"commandId": "legacy-recomplete-1", "outputKg": "0.100", "completedBy": "回归员"})
    assert complete.status_code == 200, complete.text
    body = complete.json()
    assert body["roast"]["status"] == "COMPLETED"
    assert body["roast"]["outputGrams"] == 100
    assert body["roastedLot"]["id"] != old_lot_id
    assert body["roastedLot"]["gramsIn"] == 100
    assert body["roastedLot"]["availableGrams"] == 100
    green_recompleted = client.get("/api/v1/green-lots/%d" % detail["greenLot"]["id"]).json()["greenLot"]["availableGrams"]
    assert green_recompleted == green_after - detail["roast"]["plannedGrams"]


def test_void_blocked_by_active_reservation(client):
    lots = client.get("/api/v1/roasted-lots", params={"status": "ACTIVE", "limit": 200}).json()["items"]
    target = None
    for lot in lots:
        active = client.get("/api/v1/reservations", params={"roastedLotId": lot["id"], "status": "ACTIVE"}).json()
        if active["total"] > 0:
            target = lot
            break
    assert target is not None
    roast_id = target["roastId"]
    before = client.get("/api/v1/roasts/%d" % roast_id).json()["roast"]["status"]
    response = client.post("/api/v1/roasts/%d/void" % roast_id, json={"commandId": "legacy-void-blocked"})
    assert response.status_code == 409 and error_code(response) == "RESERVATIONS_ACTIVE"
    after = client.get("/api/v1/roasts/%d" % roast_id).json()["roast"]["status"]
    assert before == after == "COMPLETED"


def test_reopen_invalid_on_roasting(client):
    roast = client.get("/api/v1/roasts", params={"status": "ROASTING", "limit": 1}).json()["items"][0]
    response = client.post("/api/v1/roasts/%d/reopen" % roast["id"], json={"commandId": "legacy-reopen-bad"})
    assert response.status_code == 409 and error_code(response) == "INVALID_STATE"
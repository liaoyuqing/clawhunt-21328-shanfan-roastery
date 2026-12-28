from conftest import error_code


def test_green_list_and_detail(client):
    page = client.get("/api/v1/green-lots", params={"limit": 10}).json()
    assert page["total"] >= 40
    assert len(page["items"]) == 10
    for lot in page["items"]:
        assert lot["availableGrams"] == lot["receivedGrams"] + lot["adjustGrams"] - lot["consumedGrams"]
    detail = client.get("/api/v1/green-lots/%d" % page["items"][0]["id"]).json()
    assert detail["greenLot"]["id"] == page["items"][0]["id"]
    assert len(detail["ledger"]) >= 1
    missing = client.get("/api/v1/green-lots/999999")
    assert missing.status_code == 404


def test_roasted_list_filters_and_detail(client):
    active = client.get("/api/v1/roasted-lots", params={"status": "ACTIVE", "limit": 50}).json()
    assert active["total"] >= 70
    assert all(lot["status"] == "ACTIVE" for lot in active["items"])
    lot = active["items"][0]
    by_roast = client.get("/api/v1/roasted-lots", params={"roastId": lot["roastId"]}).json()
    assert by_roast["total"] >= 1
    assert all(item["roastId"] == lot["roastId"] for item in by_roast["items"])
    detail = client.get("/api/v1/roasted-lots/%d" % lot["id"]).json()
    active_res = [r for r in detail["reservations"] if r["status"] == "ACTIVE"]
    assert detail["roastedLot"]["reservedGrams"] == sum(r["qtyGrams"] for r in active_res)
    assert detail["roastedLot"]["availableGrams"] == detail["roastedLot"]["gramsIn"] + detail["roastedLot"]["adjustGrams"] - detail["roastedLot"]["shippedGrams"] - detail["roastedLot"]["reservedGrams"]


def test_inventory_count_green_and_roasted(client):
    green = None
    for lot in client.get("/api/v1/green-lots", params={"limit": 60}).json()["items"]:
        if lot["availableGrams"] >= 300:
            green = lot
            break
    assert green is not None
    counted = green["availableGrams"] - 50
    first = client.post("/api/v1/inventory/counts", json={"commandId": "legacy-cnt-green-1", "scope": "GREEN", "targetId": green["id"], "countedGrams": counted, "note": "盘亏", "countedBy": "仓管"})
    assert first.status_code == 200, first.text
    body = first.json()
    assert body["count"]["deltaGrams"] == -50
    assert body["greenLot"]["availableGrams"] == counted
    assert body["ledgerEntry"]["entryType"] == "COUNT_ADJUST"
    assert body["ledgerEntry"]["qtyGrams"] == -50
    again = client.post("/api/v1/inventory/counts", json={"commandId": "legacy-cnt-green-2", "scope": "GREEN", "targetId": green["id"], "countedGrams": counted})
    assert again.status_code == 200 and again.json()["count"]["deltaGrams"] == 0
    listed = client.get("/api/v1/inventory/counts", params={"scope": "GREEN", "targetId": green["id"]}).json()
    assert listed["total"] >= 2

    roasted = None
    for lot in client.get("/api/v1/roasted-lots", params={"status": "ACTIVE", "limit": 200}).json()["items"]:
        if lot["reservedGrams"] > 0:
            roasted = lot
            break
    assert roasted is not None
    below = client.post("/api/v1/inventory/counts", json={"commandId": "legacy-cnt-roast-bad", "scope": "ROASTED", "targetId": roasted["id"], "countedGrams": roasted["reservedGrams"] - 1})
    assert below.status_code == 409 and error_code(below) == "COUNT_BELOW_RESERVED"
    target = roasted["reservedGrams"] + 150
    ok = client.post("/api/v1/inventory/counts", json={"commandId": "legacy-cnt-roast-1", "scope": "ROASTED", "targetId": roasted["id"], "countedGrams": target})
    assert ok.status_code == 200, ok.text
    assert ok.json()["roastedLot"]["availableGrams"] == 150
    assert ok.json()["count"]["deltaGrams"] == target - (roasted["availableGrams"] + roasted["reservedGrams"])


def test_reservation_create_cancel_flow(client):
    lot = None
    for candidate in client.get("/api/v1/roasted-lots", params={"status": "ACTIVE", "limit": 200}).json()["items"]:
        if candidate["availableGrams"] >= 400:
            lot = candidate
            break
    assert lot is not None
    before = lot["availableGrams"]
    created = client.post("/api/v1/reservations", json={"commandId": "legacy-res-1", "roastedLotId": lot["id"], "qtyGrams": 250, "orderNo": "LEG-ORDER-1"})
    assert created.status_code == 200, created.text
    body = created.json()
    assert body["reservation"]["status"] == "ACTIVE"
    assert body["reservation"]["qtyGrams"] == 250
    assert body["roastedLot"]["availableGrams"] == before - 250
    rid = body["reservation"]["id"]
    too_much = client.post("/api/v1/reservations", json={"commandId": "legacy-res-2", "roastedLotId": lot["id"], "qtyGrams": before + 1000, "orderNo": "LEG-ORDER-2"})
    assert too_much.status_code == 409 and error_code(too_much) == "INSUFFICIENT_STOCK"
    cancelled = client.post("/api/v1/reservations/%d/cancel" % rid, json={"commandId": "legacy-res-cancel-1"})
    assert cancelled.status_code == 200, cancelled.text
    assert cancelled.json()["reservation"]["status"] == "CANCELLED"
    assert cancelled.json()["roastedLot"]["availableGrams"] == before
    cancel_again = client.post("/api/v1/reservations/%d/cancel" % rid, json={"commandId": "legacy-res-cancel-2"})
    assert cancel_again.status_code == 409 and error_code(cancel_again) == "INVALID_STATE"
    active = client.get("/api/v1/reservations", params={"orderNo": "LEG-ORDER-1", "status": "ACTIVE"}).json()
    assert active["total"] == 0
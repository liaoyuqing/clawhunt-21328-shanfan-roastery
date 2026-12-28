from helpers import pick_lot, pick_roasting


def test_void_reopen_cancel_count_require_command_id(api):
    roasting = pick_roasting(api)
    void_missing = api.post("/roasts/%d/void" % roasting["id"], json={"reason": "缺命令号"})
    assert void_missing.status_code == 422, void_missing.text
    voided = api.get("/roasts", params={"status": "VOIDED", "limit": 200}).json()["items"]
    assert voided
    reopen_missing = api.post("/roasts/%d/reopen" % voided[0]["id"], json={})
    assert reopen_missing.status_code == 422, reopen_missing.text
    lot = pick_lot(api, 500)
    created = api.post("/reservations", json={"commandId": "ver-cmd-create-%d" % lot["id"], "roastedLotId": lot["id"], "qtyGrams": 100, "orderNo": "VER-CMD-%d" % lot["id"]})
    assert created.status_code == 200
    rid = created.json()["reservation"]["id"]
    cancel_missing = api.post("/reservations/%d/cancel" % rid, json={})
    assert cancel_missing.status_code == 422, cancel_missing.text
    assert api.get("/roasted-lots/%d" % lot["id"]).json()["roastedLot"]["availableGrams"] == lot["availableGrams"] - 100
    green = api.get("/green-lots", params={"limit": 60}).json()["items"][0]
    count_missing = api.post("/inventory/counts", json={"scope": "GREEN", "targetId": green["id"], "countedGrams": green["availableGrams"]})
    assert count_missing.status_code == 422, count_missing.text

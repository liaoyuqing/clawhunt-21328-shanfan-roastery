from conftest import code_of
from helpers import pick_lot


def test_over_reservation_is_rejected_without_partial_write(api):
    lot = pick_lot(api, 600)
    lid = lot["id"]
    before = api.get("/reservations", params={"roastedLotId": lid}).json()
    response = api.post("/reservations", json={"commandId": "ver-too-much-%d" % lid, "roastedLotId": lid, "qtyGrams": lot["availableGrams"] + 1, "orderNo": "VER-OVER-%d" % lid})
    assert response.status_code == 409 and code_of(response) == "INSUFFICIENT_STOCK"
    after = api.get("/reservations", params={"roastedLotId": lid}).json()
    assert after["total"] == before["total"]
    assert api.get("/roasted-lots/%d" % lid).json()["roastedLot"]["availableGrams"] == lot["availableGrams"]


def test_reservation_cancel_restores_available_and_replays(api):
    lot = pick_lot(api, 600)
    lid = lot["id"]
    available = lot["availableGrams"]
    created = api.post("/reservations", json={"commandId": "ver-cancel-create-%d" % lid, "roastedLotId": lid, "qtyGrams": 250, "orderNo": "VER-CANCEL-%d" % lid})
    assert created.status_code == 200, created.text
    rid = created.json()["reservation"]["id"]
    assert created.json()["roastedLot"]["availableGrams"] == available - 250
    cancel_body = {"commandId": "ver-cancel-%d" % lid}
    cancelled = api.post("/reservations/%d/cancel" % rid, json=cancel_body)
    assert cancelled.status_code == 200, cancelled.text
    assert cancelled.json()["reservation"]["status"] == "CANCELLED"
    assert cancelled.json()["roastedLot"]["availableGrams"] == available
    replay = api.post("/reservations/%d/cancel" % rid, json=cancel_body)
    assert replay.status_code == 200 and replay.json() == cancelled.json()
    again = api.post("/reservations/%d/cancel" % rid, json={"commandId": "ver-cancel-2-%d" % lid})
    assert again.status_code == 409 and code_of(again) == "INVALID_STATE"
    assert api.get("/roasted-lots/%d" % lid).json()["roastedLot"]["availableGrams"] == available

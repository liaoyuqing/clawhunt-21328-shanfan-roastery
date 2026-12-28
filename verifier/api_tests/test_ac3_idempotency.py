import httpx

from conftest import code_of
from helpers import pick_lot, pick_roasting


def test_concurrent_same_command_completes_once(api, base_url):
    roast = pick_roasting(api)
    rid = roast["id"]
    body = {"commandId": "ver-conc-%d" % rid, "outputKg": "0.150", "completedBy": "并发员"}

    def call(_index):
        with httpx.Client(base_url=base_url, timeout=60.0) as client:
            response = client.post("/roasts/%d/complete" % rid, json=body)
            return response.status_code, response.json()

    from concurrent.futures import ThreadPoolExecutor
    with ThreadPoolExecutor(max_workers=8) as pool:
        results = list(pool.map(call, range(8)))
    assert all(status == 200 for status, _ in results), [status for status, _ in results]
    receipts = [payload for _, payload in results]
    assert all(receipt == receipts[0] for receipt in receipts), "并发同命令必须返回同一张首次回执"
    assert api.get("/ledger", params={"roastId": rid}).json()["total"] == 2
    assert api.get("/roasted-lots", params={"roastId": rid}).json()["total"] == 1


def test_reservation_command_replay_conflict_and_required_field(api):
    lot = pick_lot(api, 800)
    lid = lot["id"]
    available = lot["availableGrams"]
    command = "ver-res-%d" % lid
    body = {"commandId": command, "roastedLotId": lid, "qtyGrams": 200, "orderNo": "VER-RES-%d" % lid}
    first = api.post("/reservations", json=body)
    assert first.status_code == 200, first.text
    receipt = first.json()
    assert receipt["reservation"]["status"] == "ACTIVE"
    assert receipt["roastedLot"]["availableGrams"] == available - 200
    second = api.post("/reservations", json=body)
    assert second.status_code == 200 and second.json() == receipt
    detail = api.get("/roasted-lots/%d" % lid).json()["roastedLot"]
    assert detail["availableGrams"] == available - 200
    conflict = api.post("/reservations", json={**body, "qtyGrams": 100})
    assert conflict.status_code == 409 and code_of(conflict) == "COMMAND_CONFLICT"
    missing = api.post("/reservations", json={"roastedLotId": lid, "qtyGrams": 50, "orderNo": "VER-RES-NOCMD"})
    assert missing.status_code == 422, missing.text
    assert api.get("/roasted-lots/%d" % lid).json()["roastedLot"]["availableGrams"] == available - 200

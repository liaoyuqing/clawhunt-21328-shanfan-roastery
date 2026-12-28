from concurrent.futures import ThreadPoolExecutor

import httpx

from conftest import code_of
from helpers import pick_lot


def test_twelve_concurrent_reservations_300g_against_1000g(api, base_url):
    lot = pick_lot(api, 1300)
    lid = lot["id"]
    reserved_before = api.get("/reservations", params={"roastedLotId": lid, "status": "ACTIVE", "limit": 200}).json()
    active_before = reserved_before["total"]
    grams_before = sum(r["qtyGrams"] for r in reserved_before["items"])
    baseline = api.post("/inventory/counts", json={"commandId": "ver-base-%d" % lid, "scope": "ROASTED", "targetId": lid, "countedGrams": grams_before + 1000, "note": "并发基线：可售 1000g"})
    assert baseline.status_code == 200, baseline.text
    assert baseline.json()["roastedLot"]["availableGrams"] == 1000

    def reserve(index):
        with httpx.Client(base_url=base_url, timeout=90.0) as client:
            response = client.post("/reservations", json={
                "commandId": "ver-race-%d-%d" % (lid, index),
                "roastedLotId": lid,
                "qtyGrams": 300,
                "orderNo": "VER-RACE-%d-%02d" % (lid, index),
            })
            return response.status_code, code_of(response)

    with ThreadPoolExecutor(max_workers=12) as pool:
        results = list(pool.map(reserve, range(12)))
    successes = [item for item in results if item[0] == 200]
    conflicts = [item for item in results if item[0] == 409 and item[1] == "INSUFFICIENT_STOCK"]
    assert len(successes) == 3, results
    assert len(conflicts) == 9, results
    final = api.get("/roasted-lots/%d" % lid).json()["roastedLot"]
    assert final["availableGrams"] == 100
    active = api.get("/reservations", params={"roastedLotId": lid, "status": "ACTIVE", "limit": 200}).json()
    assert active["total"] == active_before + 3
    assert sum(r["qtyGrams"] for r in active["items"]) == grams_before + 900

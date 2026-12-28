def pick_roasting(api):
    items = api.get("/roasts", params={"status": "ROASTING", "limit": 200}).json()["items"]
    assert items, "no ROASTING roast left for verifier"
    return items[0]


def pick_lot(api, min_available=0):
    offset = 0
    while True:
        page = api.get("/roasted-lots", params={"status": "ACTIVE", "limit": 200, "offset": offset}).json()
        for lot in page["items"]:
            if lot["availableGrams"] >= min_available:
                return lot
        offset += 200
        if offset >= page["total"] or not page["items"]:
            break
    raise AssertionError("no ACTIVE roasted lot with available >= %d" % min_available)


def pick_completed_without_active_reservations(api):
    page = api.get("/roasts", params={"status": "COMPLETED", "limit": 200}).json()
    for roast in page["items"]:
        detail = api.get("/roasts/%d" % roast["id"]).json()
        lot = detail.get("roastedLot")
        if not lot or lot["status"] != "ACTIVE":
            continue
        active = api.get("/reservations", params={"roastedLotId": lot["id"], "status": "ACTIVE"}).json()
        if active["total"] == 0:
            return detail
    raise AssertionError("no COMPLETED roast without active reservations")

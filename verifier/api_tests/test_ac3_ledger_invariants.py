import time


def _all_pages(api, path, params=None, page_size=200):
    items = []
    offset = 0
    params = dict(params or {})
    while True:
        query = dict(params)
        query["limit"] = page_size
        query["offset"] = offset
        page = api.get(path, params=query).json()
        items.extend(page["items"])
        offset += page_size
        if offset >= page["total"] or not page["items"]:
            break
    return items


def test_summary_matches_paged_integer_sum_and_all_invariants(api):
    started = time.perf_counter()
    summary = api.get("/ledger/summary").json()
    elapsed = time.perf_counter() - started
    assert elapsed < 5.0, "5000+ 流水汇总耗时过长: %.3fs" % elapsed
    entries = _all_pages(api, "/ledger", {})
    assert len(entries) >= 5400
    assert summary["count"] == len(entries)
    assert summary["totalGrams"] == sum(e["qtyGrams"] for e in entries)
    for account in ("GREEN", "ROASTED", "ORDER"):
        assert summary["byAccount"].get(account, 0) == sum(e["qtyGrams"] for e in entries if e["account"] == account)

    green_by_lot = {}
    roasted_by_lot = {}
    for entry in entries:
        if entry["account"] == "GREEN" and entry["greenLotId"] is not None:
            green_by_lot[entry["greenLotId"]] = green_by_lot.get(entry["greenLotId"], 0) + entry["qtyGrams"]
        if entry["account"] == "ROASTED" and entry["roastedLotId"] is not None:
            roasted_by_lot[entry["roastedLotId"]] = roasted_by_lot.get(entry["roastedLotId"], 0) + entry["qtyGrams"]
    for lot in _all_pages(api, "/green-lots", {}):
        assert lot["availableGrams"] == lot["receivedGrams"] + lot["adjustGrams"] - lot["consumedGrams"]
        assert lot["availableGrams"] == green_by_lot.get(lot["id"], 0)
        assert lot["availableGrams"] >= 0
    for lot in _all_pages(api, "/roasted-lots", {}):
        if lot["status"] == "VOIDED":
            assert lot["availableGrams"] == 0
            continue
        on_hand = lot["gramsIn"] + lot["adjustGrams"] - lot["shippedGrams"]
        assert lot["availableGrams"] == on_hand - lot["reservedGrams"]
        assert roasted_by_lot.get(lot["id"], 0) == on_hand
        assert lot["availableGrams"] >= 0
        active = api.get("/reservations", params={"roastedLotId": lot["id"], "status": "ACTIVE", "limit": 200}).json()
        assert lot["reservedGrams"] == sum(r["qtyGrams"] for r in active["items"])
    active_reservations = _all_pages(api, "/reservations", {"status": "ACTIVE"})
    assert summary["byAccount"].get("ORDER", 0) == sum(r["qtyGrams"] for r in active_reservations)

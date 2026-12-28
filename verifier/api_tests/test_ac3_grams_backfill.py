def _ledger(api, entry_no):
    items = api.get("/ledger", params={"entryNo": entry_no}).json()["items"]
    assert len(items) == 1, entry_no
    return items[0]


def test_legacy_kg_history_has_exact_integer_grams(api):
    assert _ledger(api, "LG-0001")["qtyGrams"] == 870
    assert _ledger(api, "LG-0002")["qtyGrams"] == -870
    assert _ledger(api, "LG-0003")["qtyGrams"] == 580
    assert _ledger(api, "LG-0004")["qtyGrams"] == 290
    assert _ledger(api, "LG-0005")["qtyGrams"] == 290
    roast = api.get("/roasts", params={"q": "R-LEG-001"}).json()["items"][0]
    detail = api.get("/roasts/%d" % roast["id"]).json()
    assert detail["roast"]["plannedGrams"] == 870
    assert detail["roast"]["greenInputGrams"] == 870
    assert detail["roast"]["outputGrams"] == 580
    assert detail["roast"]["completedAt"] == "2025-12-31T16:30:00Z"
    assert detail["roastedLot"]["gramsIn"] == 580
    green = api.get("/green-lots", params={"q": "GL-LEG-001"}).json()["items"][0]
    assert green["receivedGrams"] == 870
    assert green["consumedGrams"] == 870
    assert green["availableGrams"] == 0


def test_backfill_endpoint_is_idempotent_and_keeps_completion_time(api):
    first = api.post("/maintenance/backfill")
    assert first.status_code == 200, first.text
    assert first.json()["updated"] == 0
    second = api.post("/maintenance/backfill")
    assert second.status_code == 200
    assert second.json()["updated"] == 0
    roast = api.get("/roasts", params={"q": "R-LEG-001"}).json()["items"][0]
    assert roast["completedAt"] == "2025-12-31T16:30:00Z"

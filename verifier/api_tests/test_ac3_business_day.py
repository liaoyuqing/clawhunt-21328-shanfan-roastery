def _day(api, day):
    response = api.get("/reports/daily", params={"date": day})
    assert response.status_code == 200, response.text
    return response.json()["days"][0]


def test_shanghai_midnight_boundary_on_month_end(api):
    feb28 = _day(api, "2026-02-28")
    mar01 = _day(api, "2026-03-01")
    assert (feb28["completedCount"], feb28["greenInputGrams"], feb28["outputGrams"]) == (1, 700, 455)
    assert (mar01["completedCount"], mar01["greenInputGrams"], mar01["outputGrams"]) == (1, 600, 390)


def test_legacy_0030_and_previous_2359_attribution(api):
    jan01 = _day(api, "2026-01-01")
    dec31 = _day(api, "2025-12-31")
    assert (jan01["completedCount"], jan01["greenInputGrams"], jan01["outputGrams"]) == (1, 870, 580)
    assert (jan01["reservedCount"], jan01["reservedGrams"]) == (1, 200)
    assert dec31["completedCount"] == 0


def test_ledger_business_dates_are_shanghai_days(api):
    assert api.get("/ledger", params={"entryNo": "LG-0005"}).json()["items"][0]["businessDate"] == "2026-01-01"
    assert api.get("/ledger", params={"entryNo": "LG-0004"}).json()["items"][0]["businessDate"] == "2025-12-31"
    assert api.get("/ledger", params={"entryNo": "LG-0002"}).json()["items"][0]["businessDate"] == "2026-01-01"
    assert api.get("/ledger", params={"entryNo": "LG-0003"}).json()["items"][0]["businessDate"] == "2026-01-01"

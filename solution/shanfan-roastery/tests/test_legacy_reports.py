import calendar


def test_month_report_shape(client):
    response = client.get("/api/v1/reports/daily", params={"month": "2026-04"})
    assert response.status_code == 200
    body = response.json()
    assert body["month"] == "2026-04"
    assert body["date"] is None
    assert len(body["days"]) == calendar.monthrange(2026, 4)[1]
    assert body["days"][0]["date"] == "2026-04-01"
    assert body["days"][-1]["date"] == "2026-04-30"
    assert body["totals"]["completedCount"] == sum(d["completedCount"] for d in body["days"])
    assert body["totals"]["greenInputGrams"] == sum(d["greenInputGrams"] for d in body["days"])
    assert body["totals"]["outputGrams"] == sum(d["outputGrams"] for d in body["days"])
    assert body["totals"]["reservedCount"] == sum(d["reservedCount"] for d in body["days"])
    for day in body["days"]:
        assert isinstance(day["yieldPercent"], str)
        assert day["completedCount"] == 0 or day["greenInputGrams"] > 0


def test_date_report(client):
    body = client.get("/api/v1/reports/daily", params={"date": "2026-04-15"}).json()
    assert body["date"] == "2026-04-15" and body["month"] is None
    assert len(body["days"]) == 1 and body["days"][0]["date"] == "2026-04-15"
    day = body["days"][0]
    assert body["totals"]["completedCount"] == day["completedCount"]
    assert body["totals"]["greenInputGrams"] == day["greenInputGrams"]


def test_invalid_report_params(client):
    assert client.get("/api/v1/reports/daily").status_code == 422
    assert client.get("/api/v1/reports/daily", params={"month": "2026-13"}).status_code == 422
    assert client.get("/api/v1/reports/daily", params={"date": "not-a-date"}).status_code == 422


def test_ledger_filters_and_summary(client):
    page = client.get("/api/v1/ledger", params={"account": "GREEN", "limit": 5}).json()
    assert page["total"] >= 50
    assert all(entry["account"] == "GREEN" for entry in page["items"])
    everything = client.get("/api/v1/ledger", params={"limit": 1000, "offset": 0}).json()
    summary = client.get("/api/v1/ledger/summary").json()
    assert summary["count"] == everything["total"]
    assert summary["totalGrams"] == sum(entry["qtyGrams"] for entry in everything["items"])
    assert "GREEN" in summary["byAccount"] and "ROASTED" in summary["byAccount"] and "ORDER" in summary["byAccount"]
    green_summary = client.get("/api/v1/ledger/summary", params={"account": "GREEN"}).json()
    green_items = client.get("/api/v1/ledger", params={"account": "GREEN", "limit": 1000}).json()["items"]
    assert green_summary["count"] == len(green_items)
    assert green_summary["totalGrams"] == sum(entry["qtyGrams"] for entry in green_items)
    assert all(isinstance(entry["qtyGrams"], int) for entry in everything["items"])

from conftest import code_of
from helpers import pick_roasting


def test_missing_command_id_is_422_and_leaves_roast_untouched(api):
    roast = pick_roasting(api)
    before = api.get("/roasts/%d" % roast["id"]).json()["roast"]["status"]
    response = api.post("/roasts/%d/complete" % roast["id"], json={"outputKg": "0.100", "completedBy": "校验员"})
    assert response.status_code == 422, response.text
    after = api.get("/roasts/%d" % roast["id"]).json()["roast"]["status"]
    assert after == before == "ROASTING"


def test_output_must_be_positive_and_not_exceed_input(api):
    roast = pick_roasting(api)
    zero = api.post("/roasts/%d/complete" % roast["id"], json={"commandId": "ver-zero-%d" % roast["id"], "outputKg": "0.000"})
    assert zero.status_code == 422, zero.text
    over = api.post("/roasts/%d/complete" % roast["id"], json={"commandId": "ver-over-%d" % roast["id"], "outputKg": "9.000"})
    assert over.status_code == 422, over.text
    assert code_of(over) == "OUTPUT_EXCEEDS_INPUT"
    detail = api.get("/roasts/%d" % roast["id"]).json()
    assert detail["roast"]["status"] == "ROASTING"
    assert detail["roastedLot"] is None
    assert detail["ledger"] == []


def test_green_stock_cannot_go_negative(api):
    roast = pick_roasting(api)
    detail = api.get("/roasts/%d" % roast["id"]).json()
    available = detail["greenLot"]["availableGrams"]
    input_kg = "%.3f" % ((available + 5000) / 1000.0)
    response = api.post("/roasts/%d/complete" % roast["id"], json={"commandId": "ver-green-%d" % roast["id"], "greenInputKg": input_kg, "outputKg": "0.100"})
    assert response.status_code == 409, response.text
    assert code_of(response) == "INSUFFICIENT_GREEN"
    after = api.get("/roasts/%d" % roast["id"]).json()
    assert after["roast"]["status"] == "ROASTING"
    assert after["greenLot"]["availableGrams"] == available
    assert after["roastedLot"] is None


def test_complete_receipt_replay_conflict_and_new_command(api):
    roast = pick_roasting(api)
    rid = roast["id"]
    command = "ver-complete-%d" % rid
    body = {"commandId": command, "outputKg": "0.150", "completedBy": "验收员"}
    first = api.post("/roasts/%d/complete" % rid, json=body)
    assert first.status_code == 200, first.text
    receipt = first.json()
    assert receipt["roast"]["status"] == "COMPLETED"
    assert receipt["roastedLot"]["gramsIn"] == 150
    assert receipt["roast"]["outputGrams"] == 150
    entries = api.get("/ledger", params={"roastId": rid}).json()
    assert entries["total"] == 2
    mapping = {e["entryType"]: e["qtyGrams"] for e in entries["items"]}
    assert mapping == {"ROAST_CONSUME": -receipt["roast"]["greenInputGrams"], "ROAST_OUTPUT": 150}
    second = api.post("/roasts/%d/complete" % rid, json=body)
    assert second.status_code == 200
    assert second.json() == receipt, "同命令同体重放必须返回首次回执"
    assert api.get("/ledger", params={"roastId": rid}).json()["total"] == 2
    conflict = api.post("/roasts/%d/complete" % rid, json={**body, "outputKg": "0.140"})
    assert conflict.status_code == 409 and code_of(conflict) == "COMMAND_CONFLICT"
    new_command = api.post("/roasts/%d/complete" % rid, json={"commandId": command + "-other", "outputKg": "0.150", "completedBy": "验收员"})
    assert new_command.status_code == 409 and code_of(new_command) == "INVALID_STATE"
    lots = api.get("/roasted-lots", params={"roastId": rid}).json()
    assert lots["total"] == 1
    assert api.get("/ledger", params={"roastId": rid}).json()["total"] == 2

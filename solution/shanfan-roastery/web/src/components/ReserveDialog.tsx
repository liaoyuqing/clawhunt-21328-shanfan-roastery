import { useRef, useState } from "react";
import { apiPost, ApiError } from "../api";
import { invalidate } from "../cache";
import { newCommandId } from "../ids";
import type { RoastedLot } from "../types";

export function ReserveDialog(props: { lot: RoastedLot; onClose: () => void }) {
  const [orderNo, setOrderNo] = useState("");
  const [qty, setQty] = useState("300");
  const [error, setError] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const inflight = useRef(false);
  const commandRef = useRef("");
  const bodyRef = useRef("");

  function submit() {
    if (inflight.current) return;
    const qtyNumber = Number(qty);
    const bodyKey = JSON.stringify({ roastedLotId: props.lot.id, qtyGrams: qtyNumber, orderNo: orderNo });
    if (!commandRef.current || bodyRef.current !== bodyKey) {
      commandRef.current = newCommandId();
      bodyRef.current = bodyKey;
    }
    inflight.current = true;
    setSubmitting(true);
    setError("");
    apiPost("/reservations", {
      commandId: commandRef.current,
      roastedLotId: props.lot.id,
      qtyGrams: qtyNumber,
      orderNo: orderNo,
    })
      .then(function () {
        invalidate(["roasts", "roast", "roasted", "roasted-lot", "reports", "green-lots", "ledger", "reservations"]);
        props.onClose();
      })
      .catch(function (err) {
        setError(err instanceof ApiError ? err.code + ": " + err.message : "网络异常，可重试");
        if (err instanceof ApiError && err.status === 409) {
          invalidate(["roasted", "roasted-lot", "reservations"]);
        }
      })
      .finally(function () {
        inflight.current = false;
        setSubmitting(false);
      });
  }

  return (
    <div className="modal-backdrop">
      <div className="modal" data-testid="reserve-dialog">
        <h3>预留 {props.lot.code}</h3>
        <p className="muted">当前可售 <strong data-testid="reserve-available">{props.lot.availableGrams} g</strong></p>
        <label>订单号<input data-testid="reserve-order" value={orderNo} onChange={function (e) { setOrderNo(e.target.value); }} /></label>
        <label>预留克数<input data-testid="reserve-qty" value={qty} onChange={function (e) { setQty(e.target.value); }} /></label>
        {error ? <div className="error" data-testid="reserve-error">{error}</div> : null}
        <div className="actions">
          <button data-testid="reserve-cancel" onClick={props.onClose}>取消</button>
          <button data-testid="reserve-confirm" onClick={submit} disabled={submitting}>{submitting ? "提交中" : "确认预留"}</button>
        </div>
      </div>
    </div>
  );
}

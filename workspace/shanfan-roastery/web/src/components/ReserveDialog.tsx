import { useState } from "react";
import { apiPost, ApiError } from "../api";
import { newCommandId } from "../ids";
import type { RoastedLot } from "../types";

export function ReserveDialog(props: { lot: RoastedLot; onClose: () => void }) {
  const [orderNo, setOrderNo] = useState("");
  const [qty, setQty] = useState("300");
  const [error, setError] = useState("");
  const [submitting, setSubmitting] = useState(false);

  function submit() {
    const commandId = newCommandId();
    setError("");
    setSubmitting(true);
    apiPost("/reservations", {
      commandId: commandId,
      roastedLotId: props.lot.id,
      qtyGrams: Number(qty),
      orderNo: orderNo,
    })
      .then(function () {
        setSubmitting(false);
        props.onClose();
      })
      .catch(function (err) {
        setSubmitting(false);
        setError(err instanceof ApiError ? err.code + ": " + err.message : "网络异常，可重试");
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
          <button data-testid="reserve-confirm" onClick={submit} disabled={submitting}>确认预留</button>
        </div>
      </div>
    </div>
  );
}

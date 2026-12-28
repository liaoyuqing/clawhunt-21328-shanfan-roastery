import { useState } from "react";
import { apiPost, ApiError } from "../api";
import { newCommandId } from "../ids";
import type { Roast } from "../types";

export function CompleteRoastDialog(props: { roast: Roast; onClose: () => void }) {
  const [outputKg, setOutputKg] = useState("");
  const [completedBy, setCompletedBy] = useState("");
  const [error, setError] = useState("");
  const [submitting, setSubmitting] = useState(false);

  function submit() {
    const commandId = newCommandId();
    setError("");
    setSubmitting(true);
    apiPost("/roasts/" + props.roast.id + "/complete", {
      commandId: commandId,
      outputKg: outputKg,
      completedBy: completedBy || "值班员",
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
      <div className="modal" data-testid="complete-dialog">
        <h3>完成烘焙 {props.roast.code}</h3>
        <p className="muted">计划投豆 {props.roast.plannedKg} kg / {props.roast.plannedGrams} g</p>
        <label>产出（kg）<input data-testid="complete-output-kg" value={outputKg} onChange={function (e) { setOutputKg(e.target.value); }} /></label>
        <label>操作人<input data-testid="complete-by" value={completedBy} onChange={function (e) { setCompletedBy(e.target.value); }} /></label>
        {error ? <div className="error" data-testid="complete-error">{error}</div> : null}
        <div className="actions">
          <button data-testid="complete-cancel" onClick={props.onClose}>取消</button>
          <button data-testid="complete-confirm" onClick={submit} disabled={submitting}>确认完工</button>
        </div>
      </div>
    </div>
  );
}
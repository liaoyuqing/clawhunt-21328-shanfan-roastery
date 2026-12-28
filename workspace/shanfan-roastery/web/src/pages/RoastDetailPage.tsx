import { useParams } from "react-router-dom";
import { Link } from "react-router-dom";
import { apiGet } from "../api";
import { useResource } from "../cache";
import type { RoastDetail } from "../types";
import { CompleteRoastDialog } from "../components/CompleteRoastDialog";
import { useState } from "react";

export function RoastDetailPage() {
  const params = useParams();
  const id = params.id || "";
  const res = useResource<RoastDetail>("roast:" + id, function () { return apiGet<RoastDetail>("/roasts/" + id); });
  const [show, setShow] = useState(false);
  if (res.error) return <div className="error">加载失败：{res.error}</div>;
  if (!res.data) return <div className="muted">加载中…</div>;
  const d = res.data;
  return (
    <section>
      <div className="page-head">
        <h1>{d.roast.code} <small>{d.roast.bean}</small></h1>
        <Link to="/roasts">返回列表</Link>
      </div>
      <div className="cards">
        <div className="card"><span>状态</span><strong data-testid="detail-roast-status">{d.roast.status}</strong></div>
        <div className="card"><span>计划投豆</span><strong>{d.roast.plannedKg} kg / {d.roast.plannedGrams} g</strong></div>
        <div className="card"><span>产出</span><strong>{d.roast.outputGrams === null ? "—" : d.roast.outputGrams + " g"}</strong></div>
        <div className="card"><span>生豆可用</span><strong data-testid="detail-green-available">{d.greenLot.availableGrams} g</strong></div>
      </div>
      {d.roast.status === "ROASTING" ? <button data-testid="detail-open-complete" className="primary" onClick={function () { setShow(true); }}>完成烘焙</button> : null}
      {d.roastedLot ? (
        <p>熟豆批 <Link data-testid="detail-roasted-link" to={"/roasted/" + d.roastedLot.id}>{d.roastedLot.code}</Link>，可用 {d.roastedLot.availableGrams} g，状态 {d.roastedLot.status}</p>
      ) : null}
      <h2>流水</h2>
      <table className="table">
        <thead><tr><th>流水号</th><th>类型</th><th>克数</th><th>营业日</th><th>时间</th></tr></thead>
        <tbody>
          {d.ledger.map(function (e) {
            return <tr key={e.id}><td>{e.entryNo}</td><td>{e.entryType}</td><td>{e.qtyGrams} g</td><td>{e.businessDate}</td><td>{e.occurredAt}</td></tr>;
          })}
        </tbody>
      </table>
      {show ? <CompleteRoastDialog roast={d.roast} onClose={function () { setShow(false); }} /> : null}
    </section>
  );
}

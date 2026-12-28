import { useState } from "react";
import { Link, useParams } from "react-router-dom";
import { apiGet } from "../api";
import { useResource } from "../cache";
import type { RoastedLotDetail } from "../types";
import { ReserveDialog } from "../components/ReserveDialog";

export function RoastedDetailPage() {
  const params = useParams();
  const id = params.id || "";
  const res = useResource<RoastedLotDetail>("roasted-lot:" + id, function () { return apiGet<RoastedLotDetail>("/roasted-lots/" + id); });
  const [show, setShow] = useState(false);
  if (res.error) return <div className="error">加载失败：{res.error}</div>;
  if (!res.data) return <div className="muted">加载中…</div>;
  const d = res.data;
  const lot = d.roastedLot;
  return (
    <section>
      <div className="page-head">
        <h1>{lot.code} <small>{lot.bean}</small></h1>
        <Link data-testid="roasted-back" to="/roasted">返回列表</Link>
      </div>
      <div className="cards">
        <div className="card"><span>状态</span><strong>{lot.status}</strong></div>
        <div className="card"><span>入账</span><strong>{lot.gramsIn} g</strong></div>
        <div className="card"><span>已预留</span><strong data-testid="detail-reserved">{lot.reservedGrams} g</strong></div>
        <div className="card"><span>可售</span><strong data-testid="detail-available">{lot.availableGrams} g</strong></div>
      </div>
      {lot.status === "ACTIVE" ? <button data-testid="open-reserve-detail" className="primary" onClick={function () { setShow(true); }}>预留</button> : null}
      <h2>预留记录</h2>
      <table className="table">
        <thead><tr><th>订单</th><th>克数</th><th>状态</th><th>创建时间</th></tr></thead>
        <tbody>
          {d.reservations.map(function (r) {
            return <tr key={r.id}><td>{r.orderNo}</td><td>{r.qtyGrams} g</td><td>{r.status}</td><td>{r.createdAt}</td></tr>;
          })}
        </tbody>
      </table>
      {show ? <ReserveDialog lot={lot} onClose={function () { setShow(false); }} /> : null}
    </section>
  );
}

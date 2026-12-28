import { useState } from "react";
import { Link } from "react-router-dom";
import { apiGet } from "../api";
import { useResource } from "../cache";
import type { RoastedLot, RoastedLotPage } from "../types";
import { ReserveDialog } from "../components/ReserveDialog";

export function RoastedPage() {
  const [reserveId, setReserveId] = useState<number | null>(null);
  const res = useResource<RoastedLotPage>("roasted:ACTIVE", function () { return apiGet<RoastedLotPage>("/roasted-lots?limit=200&status=ACTIVE"); });
  const items = res.data ? res.data.items : [];
  const dialogLot: RoastedLot | null = reserveId === null ? null : (items.filter(function (lot) { return lot.id === reserveId; })[0] || null);
  return (
    <section>
      <div className="page-head"><h1>熟豆库存</h1><span className="muted">有效预留会占用可售量</span></div>
      {res.error ? <div className="error">加载失败：{res.error}</div> : null}
      {res.loading && !res.data ? <div className="muted">加载中…</div> : null}
      <table className="table">
        <thead><tr><th>熟豆批</th><th>烘焙批次</th><th>入账</th><th>已预留</th><th>可售</th><th>操作</th></tr></thead>
        <tbody>
          {items.map(function (lot) {
            return (
              <tr key={lot.id} data-testid={"roasted-row-" + lot.id}>
                <td><Link data-testid={"roasted-link-" + lot.id} to={"/roasted/" + lot.id}>{lot.code}</Link></td>
                <td>{lot.roastId}</td>
                <td>{lot.gramsIn} g</td>
                <td data-testid={"roasted-reserved-" + lot.id}>{lot.reservedGrams} g</td>
                <td data-testid={"roasted-available-" + lot.id}>{lot.availableGrams} g</td>
                <td><button data-testid={"open-reserve-" + lot.id} className="primary" onClick={function () { setReserveId(lot.id); }}>预留</button></td>
              </tr>
            );
          })}
        </tbody>
      </table>
      {dialogLot ? <ReserveDialog lot={dialogLot} onClose={function () { setReserveId(null); }} /> : null}
    </section>
  );
}

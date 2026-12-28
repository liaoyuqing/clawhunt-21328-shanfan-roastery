import { useState } from "react";
import { Link } from "react-router-dom";
import { apiGet } from "../api";
import { useResource } from "../cache";
import type { Roast, RoastPage } from "../types";
import { CompleteRoastDialog } from "../components/CompleteRoastDialog";

const FILTERS = ["ALL", "ROASTING", "COMPLETED", "VOIDED"];

export function RoastsPage() {
  const [filter, setFilter] = useState("ALL");
  const [dialogRoast, setDialogRoast] = useState<Roast | null>(null);
  const query = "/roasts?limit=100" + (filter === "ALL" ? "" : "&status=" + filter);
  const res = useResource<RoastPage>("roasts:" + filter, function () { return apiGet<RoastPage>(query); });
  const items = res.data ? res.data.items : [];
  return (
    <section>
      <div className="page-head">
        <h1>烘焙批次</h1>
        <div className="filters">
          {FILTERS.map(function (name) {
            return (
              <button key={name} data-testid={"filter-" + name} className={filter === name ? "chip active" : "chip"} onClick={function () { setFilter(name); }}>
                {name === "ALL" ? "全部" : name}
              </button>
            );
          })}
        </div>
      </div>
      {res.error ? <div className="error">加载失败：{res.error}</div> : null}
      {res.loading && !res.data ? <div className="muted">加载中…</div> : null}
      <table className="table">
        <thead>
          <tr><th>批次</th><th>生豆</th><th>计划投豆</th><th>产出</th><th>状态</th><th>操作</th></tr>
        </thead>
        <tbody>
          {items.map(function (roast) {
            return (
              <tr key={roast.id} data-testid={"roast-row-" + roast.id}>
                <td><Link data-testid={"roast-link-" + roast.id} to={"/roasts/" + roast.id}>{roast.code}</Link></td>
                <td>{roast.bean}</td>
                <td>{roast.plannedKg} kg / {roast.plannedGrams} g</td>
                <td>{roast.outputGrams === null ? "—" : roast.outputGrams + " g"}</td>
                <td data-testid={"roast-status-" + roast.id}>{roast.status}</td>
                <td>
                  {roast.status === "ROASTING" ? (
                    <button data-testid={"open-complete-" + roast.id} className="primary" onClick={function () { setDialogRoast(roast); }}>完成烘焙</button>
                  ) : null}
                </td>
              </tr>
            );
          })}
        </tbody>
      </table>
      {dialogRoast ? <CompleteRoastDialog roast={dialogRoast} onClose={function () { setDialogRoast(null); }} /> : null}
    </section>
  );
}

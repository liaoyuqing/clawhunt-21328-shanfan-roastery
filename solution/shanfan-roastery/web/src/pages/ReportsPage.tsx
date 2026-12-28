import { useSearchParams } from "react-router-dom";
import { apiGet } from "../api";
import { useResource } from "../cache";
import type { DailyReport } from "../types";

export function ReportsPage() {
  const [searchParams, setSearchParams] = useSearchParams();
  const month = searchParams.get("month") || "2026-06";
  const res = useResource<DailyReport>("reports:" + month, function () { return apiGet<DailyReport>("/reports/daily?month=" + encodeURIComponent(month)); });
  const data = res.data;
  return (
    <section>
      <div className="page-head">
        <h1>营业日报</h1>
        <label className="inline">月份 <input data-testid="report-month" value={month} onChange={function (e) { setSearchParams({ month: e.target.value }); }} /></label>
      </div>
      {res.error ? <div className="error">加载失败：{res.error}</div> : null}
      {data ? (
        <div>
          <div className="cards">
            <div className="card"><span>完工批次数</span><strong data-testid="report-total-completed">{data.totals.completedCount}</strong></div>
            <div className="card"><span>投豆克数</span><strong data-testid="report-total-input">{data.totals.greenInputGrams} g</strong></div>
            <div className="card"><span>产出克数</span><strong data-testid="report-total-output">{data.totals.outputGrams} g</strong></div>
            <div className="card"><span>出成率</span><strong>{data.totals.yieldPercent}%</strong></div>
          </div>
          <table className="table">
            <thead><tr><th>营业日</th><th>完工</th><th>投豆</th><th>产出</th><th>出成率</th><th>预留单</th><th>预留给克</th></tr></thead>
            <tbody>
              {data.days.map(function (d) {
                return (
                  <tr key={d.date} data-testid={"report-row-" + d.date}>
                    <td>{d.date}</td>
                    <td data-testid={"report-count-" + d.date}>{d.completedCount}</td>
                    <td data-testid={"report-input-" + d.date}>{d.greenInputGrams} g</td>
                    <td data-testid={"report-output-" + d.date}>{d.outputGrams} g</td>
                    <td>{d.yieldPercent}%</td>
                    <td>{d.reservedCount}</td>
                    <td>{d.reservedGrams} g</td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      ) : <div className="muted">加载中…</div>}
    </section>
  );
}
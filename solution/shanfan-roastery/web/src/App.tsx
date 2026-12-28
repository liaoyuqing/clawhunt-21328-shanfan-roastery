import { Link, Navigate, Route, Routes } from "react-router-dom";
import { RoastsPage } from "./pages/RoastsPage";
import { RoastDetailPage } from "./pages/RoastDetailPage";
import { RoastedPage } from "./pages/RoastedPage";
import { RoastedDetailPage } from "./pages/RoastedDetailPage";
import { ReportsPage } from "./pages/ReportsPage";

export function App() {
  return (
    <div className="shell">
      <header className="topbar">
        <div className="brand">山矾烘焙所 <span>生产总账</span></div>
        <nav className="nav">
          <Link data-testid="nav-roasts" to="/roasts">烘焙批次</Link>
          <Link data-testid="nav-roasted" to="/roasted">熟豆库存</Link>
          <Link data-testid="nav-reports" to="/reports">日报</Link>
        </nav>
      </header>
      <main className="content">
        <Routes>
          <Route path="/" element={<Navigate to="/roasts" replace />} />
          <Route path="/roasts" element={<RoastsPage />} />
          <Route path="/roasts/:id" element={<RoastDetailPage />} />
          <Route path="/roasted" element={<RoastedPage />} />
          <Route path="/roasted/:id" element={<RoastedDetailPage />} />
          <Route path="/reports" element={<ReportsPage />} />
        </Routes>
      </main>
    </div>
  );
}

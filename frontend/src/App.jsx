import { Link, NavLink, Route, Routes } from "react-router-dom";

import Toast from "./components/Toast";
import HistoryPage from "./pages/DataPage";
import ScanPage from "./pages/ScanPage";
import EditPage from "./pages/EditPage";

import "./App.css";

function ScanIcon() {
  return (
    <svg viewBox="0 0 24 24" fill="none" aria-hidden="true">
      <path d="M4 8V6a2 2 0 0 1 2-2h2M16 4h2a2 2 0 0 1 2 2v2M20 16v2a2 2 0 0 1-2 2h-2M8 20H6a2 2 0 0 1-2-2v-2" />
      <rect x="7" y="8" width="10" height="8" rx="2" />
      <path d="M10 12h4" />
    </svg>
  );
}

function PlatesIcon() {
  return (
    <svg viewBox="0 0 24 24" fill="none" aria-hidden="true">
      <rect x="3" y="5" width="18" height="14" rx="3" />
      <path d="M7 10h10M7 14h6" />
    </svg>
  );
}

export default function App() {
  return (
    <div className="app-shell">
      <aside className="sidebar">
        <Link to="/" className="sidebar-brand" aria-label="Plate Reader home">
          <span className="brand-mark" aria-hidden="true">
            <svg viewBox="0 0 24 24" fill="none">
              <rect x="4" y="6" width="16" height="12" rx="3" />
              <path d="M8 11h8M8 14h5" />
            </svg>
          </span>

          <span className="brand-text">
            <strong>Plate Reader</strong>
            <small>Menu</small>
          </span>
        </Link>

        <div className="sidebar-divider" />

        <nav className="nav" aria-label="Main navigation">
          <NavLink to="/" end>
            <ScanIcon />
            <span>Scan</span>
          </NavLink>

          <NavLink to="/data">
            <PlatesIcon />
            <span>All plates</span>
          </NavLink>
        </nav>

        <div className="sidebar-footer">
          <span className="status-dot" aria-hidden="true" />
          <span>System ready</span>
        </div>
      </aside>

      <main className="app-content">
        <Routes>
          <Route path="/" element={<ScanPage />} />
          <Route path="/data" element={<HistoryPage />} />
          <Route path="/plates/:id/edit" element={<EditPage />} />
          <Route
            path="*"
            element={
              <section className="card center-col">
                <p>Page not found.</p>
                <Link className="btn secondary" to="/">
                  Go to scanner
                </Link>
              </section>
            }
          />
        </Routes>

        <Toast />
      </main>
    </div>
  );
}
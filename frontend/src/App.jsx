import { Link, NavLink, Route, Routes } from "react-router-dom";
import Toast from "./components/Toast";
import HistoryPage from "./pages/DataPage";
import ScanPage from "./pages/ScanPage";
import EditPage from "./pages/EditPage";
import "./App.css";

export default function App() {
  return (
    <main className="app">
      <header>
        <h1>Plate Reader</h1>
        <nav className="nav">
          <NavLink to="/" end>Scan</NavLink>
          <NavLink to="/data">All plates</NavLink>
        </nav>
      </header>

      <Routes>
        <Route path="/" element={<ScanPage />} />
        <Route path="/data" element={<HistoryPage />} />
        <Route path="/plates/:id/edit" element={<EditPage />} />
        <Route
          path="*"
          element={
            <section className="card center-col">
              <p>Page not found.</p>
              <Link className="btn secondary" to="/">Go to scanner</Link>
            </section>
          }
        />
      </Routes>

      <Toast />
    </main>
  );
}
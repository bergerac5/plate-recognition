import { useEffect, useState } from "react";
import { useDispatch, useSelector } from "react-redux";
import Pagination from "../components/Pagination";
import ScanFilters from "../components/ScanFilters";
import PencilIcon from "../components/PencilIcon";
import {
  fetchScans,
  pageChanged,
  pageSizeChanged,
  removeScan,
} from "../store/dataSlice";
import { showToast } from "../store/toastSlice";
import { Link } from "react-router-dom";
import "./css/DataPage.css";

export default function DataPage() {
  const dispatch = useDispatch();
  const { items, count, page, pageSize, totalPages, filters, status, error } =
    useSelector((s) => s.data);
  const [confirmId, setConfirmId] = useState(null);
  const loading = status === "loading";

  useEffect(() => {
    dispatch(fetchScans());
  }, [dispatch, filters, page, pageSize]);

  const copy = async (text) => {
    try {
      await navigator.clipboard.writeText(text);
      dispatch(showToast("success", "Copied to clipboard"));
    } catch {
      dispatch(showToast("error", "Could not copy"));
    }
  };

  const remove = (id) => {
    setConfirmId(null);
    dispatch(removeScan(id));
  };

  return (
    <section className="card">
      <ScanFilters />

      {error && <p className="hint error-text">{error}</p>}

      <div className="list-meta">
        <span>
          {count} plate{count === 1 ? "" : "s"} found
        </span>
        <label>
          Per page{" "}
          <select
            className="field small"
            value={pageSize}
            onChange={(e) => dispatch(pageSizeChanged(Number(e.target.value)))}
          >
            {[5, 10, 20, 50].map((n) => (
              <option key={n} value={n}>
                {n}
              </option>
            ))}
          </select>
        </label>
      </div>

      {status === "loading" && items.length === 0 && (
        <div className="center">
          <div className="spinner" />
        </div>
      )}

      <ul className={`scan-list ${loading ? "dim" : ""}`} aria-busy={loading}>
        {items.map((scan) => (
          <li key={scan.id} className="scan-item">
            <a href={scan.image} target="_blank" rel="noreferrer">
              <img
                src={scan.image}
                alt={`Plate ${scan.plate_number}`}
                loading="lazy"
              />
            </a>

            <div className="scan-info">
              <strong className="scan-plate">
                {scan.plate_number || "(empty)"}
              </strong>
              <span className="hint">
                {new Date(scan.created_at).toLocaleString()}
              </span>
              <span className="badges">                
                {scan.is_corrected && (
                  <span className="badge badge-fixed">Corrected</span>
                )}
              </span>
            </div>

            <div className="scan-actions">
              <button
                className="btn secondary"
                onClick={() => copy(scan.plate_number)}
              >
                Copy
              </button>
              <Link
                className="btn primary btn-icon"
                to={`/plates/${scan.id}/edit`}
              >
                <PencilIcon /> Edit
              </Link>
              {confirmId === scan.id ? (
                <>
                  <button
                    className="btn danger"
                    onClick={() => remove(scan.id)}
                  >
                    Confirm
                  </button>
                  <button
                    className="btn ghost"
                    onClick={() => setConfirmId(null)}
                  >
                    Cancel
                  </button>
                </>
              ) : (
                <button
                  className="btn ghost"
                  onClick={() => setConfirmId(scan.id)}
                >
                  Delete
                </button>
              )}
            </div>
          </li>
        ))}
      </ul>

      {status === "ready" && items.length === 0 && (
        <p className="empty">No plates match your filters.</p>
      )}

      <Pagination
        page={page}
        totalPages={totalPages}
        disabled={loading}
        onChange={(p) => dispatch(pageChanged(p))}
      />
    </section>
  );
}


import { useEffect, useState } from "react";
import { useDispatch, useSelector } from "react-redux";
import { Link } from "react-router-dom";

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
import "./css/DataPage.css";

export default function DataPage() {
  const dispatch = useDispatch();

  const {
    items,
    count,
    page,
    pageSize,
    totalPages,
    filters,
    status,
    error,
  } = useSelector((s) => s.data);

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
    <section className="data-page">

      {/* Page heading */}
      <div className="data-header">
        <div>
          <span className="data-eyebrow">PLATE MANAGEMENT</span>
          <h1>Scan History</h1>
          <p>View, manage and organize your recognized license plates.</p>
        </div>

        <div className="total-scans">
          <div className="total-icon">
            <svg viewBox="0 0 24 24" fill="none">
              <rect x="3" y="5" width="18" height="14" rx="3" />
              <path d="M7 10h10M7 14h6" />
            </svg>
          </div>

          <div>
            <strong>{count}</strong>
            <span>Total scans</span>
          </div>
        </div>
      </div>

      {/* Filters */}
      <div className="filter-panel">
        <div className="panel-heading">
          <div>
            <h3>Search and filters</h3>
            <p>Find specific license plate records.</p>
          </div>
          <span className="filter-indicator">
            <span /> Filters
          </span>
        </div>

        <ScanFilters />
      </div>

      {/* Error */}
      {error && (
        <div className="data-error">
          <span>!</span>
          {error}
        </div>
      )}

      {/* List heading */}
      <div className="results-heading">
        <div>
          <h2>Recognition records</h2>
          <p>
            Showing {items.length} of {count} records
          </p>
        </div>

        <label className="page-size">
          <span>Show</span>

          <select
            value={pageSize}
            onChange={(e) =>
              dispatch(pageSizeChanged(Number(e.target.value)))
            }
          >
            {[3, 5, 10, 20, 50].map((n) => (
              <option key={n} value={n}>
                {n}
              </option>
            ))}
          </select>

          <span>per page</span>
        </label>
      </div>

      {/* Loading */}
      {loading && items.length === 0 && (
        <div className="data-loading">
          <div className="spinner" />
          <span>Loading recognition records...</span>
        </div>
      )}

      {/* Records */}
      <ul
        className={`scan-list ${loading ? "is-loading" : ""}`}
        aria-busy={loading}
      >
        {items.map((scan) => (
          <li key={scan.id} className="scan-item">

            {/* Image */}
            <a
              href={scan.image}
              target="_blank"
              rel="noreferrer"
              className="scan-image"
              aria-label={`View image for ${scan.plate_number}`}
            >
              <img
                src={scan.image}
                alt={`Plate ${scan.plate_number}`}
                loading="lazy"
              />

              <span className="image-overlay">
                <svg viewBox="0 0 24 24" fill="none">
                  <path d="M15 3h6v6M10 14 21 3M19 13v6a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V7a2 2 0 0 1 2-2h6" />
                </svg>
              </span>
            </a>

            {/* Information */}
            <div className="scan-info">
              <div className="plate-heading">
                <strong className="scan-plate">
                  {scan.plate_number || "(Empty)"}
                </strong>

                <span className="record-id">
                  #{scan.id}
                </span>
              </div>

              <span className="scan-date">
                <svg viewBox="0 0 24 24" fill="none">
                  <circle cx="12" cy="12" r="9" />
                  <path d="M12 7v5l3 2" />
                </svg>

                {new Date(scan.created_at).toLocaleString()}
              </span>

              <div className="scan-badges">

                {scan.is_corrected && (
                  <span className="badge badge-corrected">
                    Corrected
                  </span>
                )}
              </div>
            </div>

            {/* Actions */}
            <div className="scan-actions">

              <button
                className="action-btn copy-btn"
                onClick={() => copy(scan.plate_number)}
                title="Copy plate number"
              >
                <svg viewBox="0 0 24 24" fill="none">
                  <rect x="8" y="8" width="12" height="12" rx="2" />
                  <path d="M16 8V5a2 2 0 0 0-2-2H5a2 2 0 0 0-2 2v9a2 2 0 0 0 2 2h3" />
                </svg>
                Copy
              </button>

              <Link
                className="action-btn edit-btn"
                to={`/plates/${scan.id}/edit`}
              >
                <PencilIcon />
                Edit
              </Link>

              {confirmId === scan.id ? (
                <div className="delete-confirm">
                  <button
                    className="action-btn delete-confirm-btn"
                    onClick={() => remove(scan.id)}
                  >
                    Confirm
                  </button>

                  <button
                    className="action-btn cancel-btn"
                    onClick={() => setConfirmId(null)}
                  >
                    Cancel
                  </button>
                </div>
              ) : (
                <button
                  className="action-btn delete-btn"
                  onClick={() => setConfirmId(scan.id)}
                >
                  <svg viewBox="0 0 24 24" fill="none">
                    <path d="M3 6h18M8 6V4h8v2m3 0-1 14H6L5 6m4 4v6m6-6v6" />
                  </svg>
                  Delete
                </button>
              )}
            </div>
          </li>
        ))}
      </ul>

      {/* Empty state */}
      {status === "ready" && items.length === 0 && (
        <div className="empty-state">
          <div className="empty-icon">
            <svg viewBox="0 0 24 24" fill="none">
              <rect x="3" y="5" width="18" height="14" rx="3" />
              <path d="M7 10h10M7 14h6" />
            </svg>
          </div>

          <h3>No recognition records found</h3>

          <p>
            There are no plates matching your current filters.
            Try adjusting your search criteria.
          </p>
        </div>
      )}

      {/* Pagination */}
      {totalPages > 0 && (
        <div className="pagination-container">
          <Pagination
            page={page}
            totalPages={totalPages}
            disabled={loading}
            onChange={(p) => dispatch(pageChanged(p))}
          />
        </div>
      )}
    </section>
  );
}

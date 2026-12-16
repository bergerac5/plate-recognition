import { useEffect, useState } from "react";
import { useDispatch, useSelector } from "react-redux";
import { Link, useNavigate, useParams } from "react-router-dom";
import { firstError, plateNumberSchema } from "../schemas/plate";
import { deleteCurrent, loadScan, saveEdit } from "../store/editSlice";
import "./css/EditPage.css";

export default function EditPage() {
  const { id } = useParams();
  const dispatch = useDispatch();
  const navigate = useNavigate();
  const { scan, status, error, saving, deleting } = useSelector((s) => s.edit);

  const scanId = Number(id);
  const validId = Number.isInteger(scanId) && scanId > 0;

  const [value, setValue] = useState("");
  const [confirmDelete, setConfirmDelete] = useState(false);

  useEffect(() => {
    if (validId) dispatch(loadScan(scanId));
  }, [dispatch, scanId, validId]);

  useEffect(() => {
    if (scan) setValue(scan.plate_number);
  }, [scan]);

  if (!validId || status === "error") {
    return (
      <section className="card center-col">
        <p className="error-text">{validId ? error : "That scan id is not valid."}</p>
        <Link className="btn secondary" to="/history">Back to all plates</Link>
      </section>
    );
  }

  if (status !== "ready" || !scan) {
    return (
      <section className="card">
        <div className="center"><div className="spinner" /></div>
      </section>
    );
  }

  const parsed = plateNumberSchema.safeParse(value);
  const validationError = parsed.success ? null : firstError(parsed);
  const changed = parsed.success && parsed.data !== scan.plate_number;

  const save = () =>
    dispatch(saveEdit(value))
      .unwrap()
      .then(() => navigate("/history"))
      .catch(() => {}); // the thunk already showed the error toast

  const remove = () =>
    dispatch(deleteCurrent())
      .unwrap()
      .then(() => navigate("/history"))
      .catch(() => setConfirmDelete(false));

  return (
    <section className="card">
      <div className="edit-head">
        <h2>Update plate</h2>
        <Link to="/history" className="back-link">← All plates</Link>
      </div>

      <div className="edit-grid">
        <div className="edit-image">
          <a href={scan.image} target="_blank" rel="noreferrer">
            <img src={scan.image} alt={`Plate ${scan.plate_number}`} />
          </a>
          <dl className="meta-list">
            <dt>Scan</dt>
            <dd>#{scan.id}</dd>
            <dt>Scanned</dt>
            <dd>{new Date(scan.created_at).toLocaleString()}</dd>
            <dt>OCR read</dt>
            <dd className="mono">{scan.raw_text || "(nothing)"}</dd>
            
            <dt>Status</dt>
            <dd>{scan.is_corrected ? "Corrected by user" : "As recognized"}</dd>
          </dl>
        </div>

        <div className="result">
          <label htmlFor="plate">Registration number</label>
          <input
            id="plate"
            className="plate-input"
            value={value}
            maxLength={20}
            onChange={(e) => setValue(e.target.value.toUpperCase())}
            spellCheck={false}
            aria-invalid={!!validationError}
          />
          {validationError ? (
            <p className="hint error-text">{validationError}</p>
          ) : (
            <p className="hint">Check the photo and fix any letter or number OCR got wrong.</p>
          )}

          <div className="row">
            <button className="btn primary" onClick={save} disabled={!changed || saving || deleting}>
              {saving ? "Saving…" : "Save changes"}
            </button>
            <button
              className="btn secondary"
              onClick={() => setValue(scan.raw_text)}
              disabled={value === scan.raw_text || saving}
            >
              Reset to OCR result
            </button>
          </div>

          <div className="row">
            {confirmDelete ? (
              <>
                <button className="btn danger" onClick={remove} disabled={deleting}>
                  {deleting ? "Deleting…" : "Yes, delete this scan"}
                </button>
                <button className="btn ghost" onClick={() => setConfirmDelete(false)} disabled={deleting}>
                  Keep it
                </button>
              </>
            ) : (
              <>
                <Link className="btn ghost" to="/history">Cancel</Link>
                <button className="btn ghost" onClick={() => setConfirmDelete(true)}>Delete scan</button>
              </>
            )}
          </div>
        </div>
      </div>
    </section>
  );
}
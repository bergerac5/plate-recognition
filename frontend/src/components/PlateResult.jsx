import { useEffect, useState } from "react";
import { firstError, plateNumberSchema } from "../schemas/plate";

export default function PlateResult({ scan, onSave, onCopy, saving }) {
  const [value, setValue] = useState(scan.plate_number);

  useEffect(() => setValue(scan.plate_number), [scan]);

  const parsed = plateNumberSchema.safeParse(value);
  const error = parsed.success ? null : firstError(parsed);
  const changed = parsed.success && parsed.data !== scan.plate_number;

  return (
    <div className="result">
      <label htmlFor="plate">Registration number</label>
      <input
        id="plate"
        className="plate-input"
        value={value}
        maxLength={20}
        onChange={(e) => setValue(e.target.value.toUpperCase())}
        spellCheck={false}
        aria-invalid={!!error}
      />
      {error ? (
        <p className="hint error-text">{error}</p>
      ) : (
        <p className="hint">
          {scan.is_corrected && " · corrected by you"}
        </p>
      )}
      <div className="row">
        <button className="btn primary" onClick={() => onSave(value)} disabled={!changed || saving}>
          {saving ? "Saving…" : "Save correction"}
        </button>
        <button
          className="btn secondary"
          onClick={() => onCopy(parsed.success ? parsed.data : value.trim())}
          disabled={!value.trim()}
        >
          Copy
        </button>
      </div>
    </div>
  );
}
import "./css/Pagination.css";

function pageWindow(page, total) {
  const wanted = new Set([1, total, page - 1, page, page + 1]);
  const pages = [...wanted].filter((p) => p >= 1 && p <= total).sort((a, b) => a - b);
  const out = [];
  pages.forEach((p, i) => {
    if (i > 0 && p - pages[i - 1] > 1) out.push(`gap-${p}`);
    out.push(p);
  });
  return out;
}

export default function Pagination({ page, totalPages, onChange, disabled }) {
  if (totalPages <= 1) return null;
  return (
    <nav className="pagination" aria-label="Pagination">
      <button className="page-btn" onClick={() => onChange(page - 1)} disabled={disabled || page === 1}>
        Prev
      </button>
      {pageWindow(page, totalPages).map((item) =>
        typeof item === "string" ? (
          <span key={item} className="gap">…</span>
        ) : (
          <button
            key={item}
            className={`page-btn ${item === page ? "active" : ""}`}
            aria-current={item === page ? "page" : undefined}
            onClick={() => onChange(item)}
            disabled={disabled}
          >
            {item}
          </button>
        )
      )}
      <button className="page-btn" onClick={() => onChange(page + 1)} disabled={disabled || page === totalPages}>
        Next
      </button>
    </nav>
  );
}
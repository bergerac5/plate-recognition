import { useEffect, useState } from "react";
import { useDispatch, useSelector } from "react-redux";
import { ORDERINGS } from "../schemas/plate";
import { defaultFilters, filtersChanged, filtersReset } from "../store/dataSlice";
import "./css/ScanFilters.css";

export default function ScanFilters() {
  const dispatch = useDispatch();
  const filters = useSelector((s) => s.data.filters);
  const [search, setSearch] = useState(filters.search);

  // keep the box in sync when filters are cleared
  useEffect(() => setSearch(filters.search), [filters.search]);

  // debounce typing so we don't hit the server on every keystroke
  useEffect(() => {
    if (search.trim() === filters.search) return;
    const timer = setTimeout(() => dispatch(filtersChanged({ search: search.trim() })), 400);
    return () => clearTimeout(timer);
  }, [search, filters.search, dispatch]);

  const set = (patch) => dispatch(filtersChanged(patch));
  const dirty = JSON.stringify(filters) !== JSON.stringify(defaultFilters);

  return (
    <div className="filters">
      <input
        className="field search"
        type="search"
        placeholder="Search plate number…"
        value={search}
        maxLength={20}
        onChange={(e) => setSearch(e.target.value.toUpperCase())}
        aria-label="Search plate number"
      />

      <select className="field" value={filters.corrected} onChange={(e) => set({ corrected: e.target.value })} aria-label="Correction status">
        <option value="">All scans</option>
        <option value="false">As recognized</option>
        <option value="true">Corrected by user</option>
      </select>

      

      <label className="date-field">
        From
        <input className="field" type="date" value={filters.dateFrom} onChange={(e) => set({ dateFrom: e.target.value })} />
      </label>
      <label className="date-field">
        To
        <input className="field" type="date" value={filters.dateTo} onChange={(e) => set({ dateTo: e.target.value })} />
      </label>

      <select className="field" value={filters.ordering} onChange={(e) => set({ ordering: e.target.value })} aria-label="Sort order">
        {ORDERINGS.map((o) => (
          <option key={o.value} value={o.value}>{o.label}</option>
        ))}
      </select>

      {dirty && (
        <button className="btn ghost" onClick={() => dispatch(filtersReset())}>
          Clear filters
        </button>
      )}
    </div>
  );
}
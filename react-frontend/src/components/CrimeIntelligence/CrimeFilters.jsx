import { Filter, RotateCcw, Sliders } from "lucide-react";

export default function CrimeFilters({
  filters,
  filterOptions,
  onChange,
  onReset,
}) {
  const update = (key, val) => onChange({ ...filters, [key]: val });

  const states = filterOptions?.states || [];
  const districts = filterOptions?.districts || [];
  const cities = filterOptions?.cities || [];
  const categories = filterOptions?.categories || [];

  return (
    <div
      className="card fade-up"
      style={{
        background: "#ffffff",
        border: "1px solid #cbd5e1",
        borderRadius: 8,
        padding: "16px 18px",
        display: "flex",
        flexDirection: "column",
        gap: 14,
      }}
    >
      <div
        style={{
          display: "flex",
          alignItems: "center",
          justifyContent: "space-between",
          flexWrap: "wrap",
          gap: 10,
          borderBottom: "1px solid #e2e8f0",
          paddingBottom: 10,
        }}
      >
        <div style={{ display: "flex", alignItems: "center", gap: 8 }}>
          <Filter size={16} color="#0b2545" />
          <span style={{ fontSize: 13, fontWeight: 800, color: "#0b2545", textTransform: "uppercase", letterSpacing: "0.04em" }}>
            Geospatial &amp; Temporal Filters
          </span>
        </div>

        <button
          type="button"
          className="btn btn-secondary-sm"
          onClick={onReset}
          style={{ height: 30, fontSize: 12 }}
        >
          <RotateCcw size={13} />
          <span>Reset Filters</span>
        </button>
      </div>

      {/* Primary Multi-Filter Grid */}
      <div
        style={{
          display: "grid",
          gridTemplateColumns: "repeat(auto-fit, minmax(170px, 1fr))",
          gap: 12,
        }}
      >
        <div>
          <label className="field-label" style={{ fontSize: 11, marginBottom: 4 }}>
            Crime Category
          </label>
          <select
            className="field-select"
            value={filters.category}
            onChange={(e) => update("category", e.target.value)}
            style={{ height: 36, fontSize: 13 }}
          >
            <option value="ALL">All Categories</option>
            {categories.map((c) => (
              <option key={c} value={c}>
                {c}
              </option>
            ))}
          </select>
        </div>

        <div>
          <label className="field-label" style={{ fontSize: 11, marginBottom: 4 }}>
            State / UT
          </label>
          <select
            className="field-select"
            value={filters.state}
            onChange={(e) =>
              onChange({ ...filters, state: e.target.value, district: "ALL", city: "ALL" })
            }
            style={{ height: 36, fontSize: 13 }}
          >
            <option value="ALL">All States</option>
            {states.map((s) => (
              <option key={s} value={s}>
                {s}
              </option>
            ))}
          </select>
        </div>

        <div>
          <label className="field-label" style={{ fontSize: 11, marginBottom: 4 }}>
            District
          </label>
          <select
            className="field-select"
            value={filters.district}
            onChange={(e) => update("district", e.target.value)}
            style={{ height: 36, fontSize: 13 }}
          >
            <option value="ALL">All Districts</option>
            {districts.map((d) => (
              <option key={d} value={d}>
                {d}
              </option>
            ))}
          </select>
        </div>

        <div>
          <label className="field-label" style={{ fontSize: 11, marginBottom: 4 }}>
            City
          </label>
          <select
            className="field-select"
            value={filters.city}
            onChange={(e) => update("city", e.target.value)}
            style={{ height: 36, fontSize: 13 }}
          >
            <option value="ALL">All Cities</option>
            {cities.map((c) => (
              <option key={c} value={c}>
                {c}
              </option>
            ))}
          </select>
        </div>

        <div>
          <label className="field-label" style={{ fontSize: 11, marginBottom: 4 }}>
            Start Date
          </label>
          <input
            type="date"
            className="field-input"
            value={filters.start_date}
            onChange={(e) => update("start_date", e.target.value)}
            style={{ height: 36, fontSize: 13 }}
          />
        </div>

        <div>
          <label className="field-label" style={{ fontSize: 11, marginBottom: 4 }}>
            End Date
          </label>
          <input
            type="date"
            className="field-input"
            value={filters.end_date}
            onChange={(e) => update("end_date", e.target.value)}
            style={{ height: 36, fontSize: 13 }}
          />
        </div>

        <div>
          <label className="field-label" style={{ fontSize: 11, marginBottom: 4 }}>
            Time of Day
          </label>
          <select
            className="field-select"
            value={filters.time_of_day}
            onChange={(e) => update("time_of_day", e.target.value)}
            style={{ height: 36, fontSize: 13 }}
          >
            <option value="all">All Hours</option>
            <option value="morning">Morning (06:00–11:59)</option>
            <option value="afternoon">Afternoon (12:00–16:59)</option>
            <option value="evening">Evening (17:00–20:59)</option>
            <option value="night">Night (21:00–05:59)</option>
          </select>
        </div>

        <div>
          <label className="field-label" style={{ fontSize: 11, marginBottom: 4 }}>
            Severity Tier
          </label>
          <select
            className="field-select"
            value={filters.severity}
            onChange={(e) => update("severity", e.target.value)}
            style={{ height: 36, fontSize: 13 }}
          >
            <option value="all">All Severities</option>
            <option value="High">High</option>
            <option value="Moderate">Moderate</option>
            <option value="Low">Low</option>
          </select>
        </div>

        <div>
          <label className="field-label" style={{ fontSize: 11, marginBottom: 4 }}>
            Dataset Source Mode
          </label>
          <select
            className="field-select"
            value={filters.data_mode}
            onChange={(e) => update("data_mode", e.target.value)}
            style={{ height: 36, fontSize: 13 }}
          >
            <option value="all">All Available Records</option>
            <option value="real_only">Verified / Imported Only</option>
            <option value="imported_only">Imported CSV Only</option>
            <option value="demo_only">Demonstration Data Only</option>
          </select>
        </div>
      </div>

      {/* DBSCAN / KDE Algorithmic Tuning Bar */}
      <div
        style={{
          background: "#f8fafc",
          border: "1px solid #e2e8f0",
          borderRadius: 6,
          padding: "10px 14px",
          display: "grid",
          gridTemplateColumns: "repeat(auto-fit, minmax(190px, 1fr))",
          gap: 14,
          alignItems: "center",
        }}
      >
        <div style={{ display: "flex", alignItems: "center", gap: 6, fontSize: 12, fontWeight: 700, color: "#0b2545" }}>
          <Sliders size={14} />
          <span>Clustering &amp; KDE Parameters</span>
        </div>

        <div>
          <label style={{ fontSize: 11, fontWeight: 600, color: "#475569", display: "block", marginBottom: 4 }}>
            Algorithm:
          </label>
          <select
            className="field-select"
            value={filters.algorithm}
            onChange={(e) => update("algorithm", e.target.value)}
            style={{ height: 32, fontSize: 12 }}
          >
            <option value="dbscan">DBSCAN (Haversine)</option>
            <option value="hdbscan">HDBSCAN (Multi-Density)</option>
          </select>
        </div>

        <div>
          <div style={{ display: "flex", justifyContent: "space-between", fontSize: 11, fontWeight: 600, color: "#475569", marginBottom: 4 }}>
            <span>DBSCAN Radius (eps)</span>
            <span className="tabular-nums">{filters.eps_km} km</span>
          </div>
          <input
            type="range"
            min="0.5"
            max="15"
            step="0.5"
            value={filters.eps_km}
            onChange={(e) => update("eps_km", parseFloat(e.target.value))}
          />
        </div>

        <div>
          <div style={{ display: "flex", justifyContent: "space-between", fontSize: 11, fontWeight: 600, color: "#475569", marginBottom: 4 }}>
            <span>Min Cluster Samples</span>
            <span className="tabular-nums">{filters.min_samples}</span>
          </div>
          <input
            type="range"
            min="2"
            max="12"
            step="1"
            value={filters.min_samples}
            onChange={(e) => update("min_samples", parseInt(e.target.value, 10))}
          />
        </div>

        <div>
          <div style={{ display: "flex", justifyContent: "space-between", fontSize: 11, fontWeight: 600, color: "#475569", marginBottom: 4 }}>
            <span>KDE Bandwidth</span>
            <span className="tabular-nums">{filters.bandwidth_km} km</span>
          </div>
          <input
            type="range"
            min="1"
            max="15"
            step="0.5"
            value={filters.bandwidth_km}
            onChange={(e) => update("bandwidth_km", parseFloat(e.target.value))}
          />
        </div>
      </div>
    </div>
  );
}

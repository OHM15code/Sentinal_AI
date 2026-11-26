import { LOCATION_OPTIONS, DAYS_OF_WEEK, PRESETS } from "../constants";
import { Loader2, ArrowRight } from "lucide-react";

export default function IncidentForm({
  incident,
  onChange,
  onAction,
  loading,
  activeAction,
}) {
  const update = (key) => (val) => onChange({ ...incident, [key]: val });

  return (
    <div
      className="card fade-up"
      style={{
        background: "#ffffff",
        border: "1px solid #e5e5e5",
        borderRadius: 0,
      }}
    >
      {/* ── Form Docket Header ───────────────────────────────────────── */}
      <div
        style={{
          padding: "16px 20px",
          background: "#ffffff",
          borderBottom: "1px solid #111111",
          display: "flex",
          alignItems: "center",
          justifyContent: "space-between",
          flexWrap: "wrap",
          gap: 12,
        }}
      >
        <div>
          <div className="mono-label" style={{ marginBottom: 4 }}>
            [ FORM NAC-1 · INCIDENT ASSESSMENT ]
          </div>
          <div
            style={{
              fontSize: 17,
              fontWeight: 700,
              color: "#111111",
              letterSpacing: "-0.02em",
            }}
          >
            First Incident Report &amp; Classification Input
          </div>
        </div>

        <div style={{ display: "flex", alignItems: "center", gap: 8 }}>
          <span className="chip chip-slate">DOCKET: GOI-2026-NCRB</span>
          <span className="chip chip-navy">SEC 173 BNSS</span>
        </div>
      </div>

      {/* ── Case Templates Ribbon ────────────────────────────────────── */}
      <div
        style={{
          padding: "12px 20px",
          background: "#f7f7f7",
          borderBottom: "1px solid #e5e5e5",
          display: "flex",
          alignItems: "center",
          gap: 10,
          flexWrap: "wrap",
        }}
      >
        <span className="mono-label" style={{ color: "#111111" }}>
          [ SAMPLE CASES ]
        </span>

        <div style={{ display: "flex", gap: 6, flexWrap: "wrap" }}>
          {Object.entries(PRESETS).map(([name, preset]) => {
            const isSelected =
              incident.description === preset.description &&
              incident.location_description === preset.location_description;
            return (
              <button
                key={name}
                type="button"
                onClick={() => onChange({ ...preset })}
                style={{
                  background: isSelected ? "#111111" : "#ffffff",
                  color: isSelected ? "#ffffff" : "#404040",
                  border: isSelected ? "1px solid #111111" : "1px solid #d4d4d4",
                  padding: "4px 10px",
                  borderRadius: 0,
                  fontFamily: "var(--font-mono)",
                  fontSize: 11,
                  fontWeight: 500,
                  cursor: "pointer",
                  transition: "all 0.15s ease",
                  whiteSpace: "nowrap",
                }}
              >
                {name}
              </button>
            );
          })}
        </div>
      </div>

      {/* Loading Bar */}
      {loading && (
        <div className="progress-bar-track">
          <div className="progress-bar-fill" />
        </div>
      )}

      {/* ── Form Inputs: 2-Column Grid ───────────────────────────────── */}
      <div
        style={{
          padding: 20,
          display: "grid",
          gridTemplateColumns: "repeat(auto-fit, minmax(280px, 1fr))",
          gap: 28,
        }}
      >
        {/* Column 1: Venue & Description */}
        <div style={{ display: "flex", flexDirection: "column", gap: 16 }}>
          <div
            className="mono-label"
            style={{
              color: "#111111",
              borderBottom: "1px solid #e5e5e5",
              paddingBottom: 6,
            }}
          >
            [ SECTION A · VENUE &amp; FACTS ]
          </div>

          <div>
            <label className="field-label">
              Location / Venue Setting <span className="required">*</span>
            </label>
            <select
              className="field-select"
              value={incident.location_description}
              onChange={(e) => update("location_description")(e.target.value)}
            >
              {LOCATION_OPTIONS.map((o) => (
                <option key={o} value={o}>
                  {o}
                </option>
              ))}
            </select>
          </div>

          <div>
            <label className="field-label">
              Incident Keyword / Description <span className="required">*</span>
            </label>
            <input
              type="text"
              className="field-input"
              value={incident.description}
              onChange={(e) => update("description")(e.target.value)}
              placeholder="e.g. STOLEN MOTORCYCLE FROM PUBLIC PARKING"
            />
            <span className="field-hint" style={{ display: "block" }}>
              Brief factual descriptor (e.g., VEHICLE THEFT, FORCIBLE ENTRY, SIMPLE ASSAULT, UPI SCAM).
            </span>
          </div>

          <div
            style={{
              padding: "12px 14px",
              background: incident.domestic ? "#f7f7f7" : "#ffffff",
              border: incident.domestic ? "1px solid #111111" : "1px solid #e5e5e5",
              borderRadius: 0,
              display: "flex",
              alignItems: "center",
              justifyContent: "space-between",
              cursor: "pointer",
            }}
            onClick={() => update("domestic")(!incident.domestic)}
          >
            <div>
              <div style={{ fontSize: 13, fontWeight: 600, color: "#111111" }}>
                Domestic / Interpersonal Dispute
              </div>
              <div style={{ fontSize: 11, color: "#737373" }}>
                Involves family member, spouse, or domestic partner under PWDVA 2005.
              </div>
            </div>
            <input
              type="checkbox"
              checked={incident.domestic}
              onChange={(e) => update("domestic")(e.target.checked)}
              style={{ width: 16, height: 16, cursor: "pointer", accentColor: "#111111" }}
            />
          </div>
        </div>

        {/* Column 2: Temporal */}
        <div style={{ display: "flex", flexDirection: "column", gap: 16 }}>
          <div
            className="mono-label"
            style={{
              color: "#111111",
              borderBottom: "1px solid #e5e5e5",
              paddingBottom: 6,
            }}
          >
            [ SECTION B · TIME OF OCCURRENCE ]
          </div>

          <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: 12 }}>
            <div>
              <label className="field-label">
                Day of Occurrence <span className="required">*</span>
              </label>
              <select
                className="field-select"
                value={incident.day_of_week}
                onChange={(e) => update("day_of_week")(e.target.value)}
              >
                {DAYS_OF_WEEK.map((d) => (
                  <option key={d} value={d}>
                    {d}
                  </option>
                ))}
              </select>
            </div>

            <div>
              <label className="field-label">
                Hour of Day (0–23) <span className="required">*</span>
              </label>
              <input
                type="number"
                min="0"
                max="23"
                className="field-input tabular-nums"
                value={incident.hour}
                onChange={(e) => update("hour")(parseInt(e.target.value) || 0)}
              />
            </div>
          </div>

          <div>
            <label className="field-label">
              Month of Occurrence (1–12) <span className="required">*</span>
            </label>
            <input
              type="number"
              min="1"
              max="12"
              className="field-input tabular-nums"
              value={incident.month}
              onChange={(e) => update("month")(parseInt(e.target.value) || 1)}
            />
          </div>
        </div>
      </div>

      {/* ── Action Bar ───────────────────────────────────────────────── */}
      <div
        style={{
          padding: "14px 20px",
          background: "#f7f7f7",
          borderTop: "1px solid #e5e5e5",
          display: "flex",
          alignItems: "center",
          justifyContent: "space-between",
          flexWrap: "wrap",
          gap: 12,
        }}
      >
        <div className="mono-label">
          ENGINE: QWEN BNS / BNSS ASSESSMENT
        </div>

        <div style={{ display: "flex", gap: 10, flexWrap: "wrap" }}>
          <button
            type="button"
            className="btn btn-secondary"
            onClick={() => onAction("predict")}
            disabled={loading}
          >
            {loading && activeAction === "predict" && (
              <Loader2 size={14} style={{ animation: "spin 1s linear infinite" }} />
            )}
            <span>CLASSIFY OFFENCE (BNS)</span>
          </button>

          <button
            type="button"
            className="btn btn-primary"
            onClick={() => onAction("full")}
            disabled={loading}
          >
            {loading && activeAction === "full" ? (
              <Loader2 size={14} style={{ animation: "spin 1s linear infinite" }} />
            ) : (
              <ArrowRight size={14} />
            )}
            <span>RUN FULL ASSESSMENT</span>
          </button>
        </div>
      </div>
    </div>
  );
}

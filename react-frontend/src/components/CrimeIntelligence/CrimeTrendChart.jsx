import { useState } from "react";
import { TrendingUp, TrendingDown, Minus, AlertOctagon, Activity } from "lucide-react";

const STATUS_BADGE = {
  Increasing: { bg: "#fef2f2", border: "#fecaca", color: "#b91c1c", icon: TrendingUp },
  Decreasing: { bg: "#f0fdf4", border: "#bbf7d0", color: "#15803d", icon: TrendingDown },
  Stable: { bg: "#f1f5f9", border: "#cbd5e1", color: "#475569", icon: Minus },
  "Unusual Activity": { bg: "#fffbeb", border: "#fde68a", color: "#b45309", icon: AlertOctagon },
};

export default function CrimeTrendChart({ trends }) {
  const [hoveredIdx, setHoveredIdx] = useState(null);

  if (!trends) return null;

  const series = trends.time_series || [];
  const width = 760;
  const height = 230;
  const padL = 38;
  const padR = 16;
  const padT = 18;
  const padB = 34;

  const maxY = Math.max(...series.map((s) => Math.max(s.count, s.moving_avg)), 4);
  const innerW = width - padL - padR;
  const innerH = height - padT - padB;

  const toX = (i) =>
    series.length > 1 ? padL + (i / (series.length - 1)) * innerW : padL + innerW / 2;
  const toY = (val) => padT + innerH - (val / maxY) * innerH;

  const countPath = series
    .map((pt, i) => `${i === 0 ? "M" : "L"}${toX(i).toFixed(1)},${toY(pt.count).toFixed(1)}`)
    .join(" ");

  const maPath = series
    .map((pt, i) => `${i === 0 ? "M" : "L"}${toX(i).toFixed(1)},${toY(pt.moving_avg).toFixed(1)}`)
    .join(" ");

  const hoveredPoint = hoveredIdx !== null ? series[hoveredIdx] : null;

  return (
    <div style={{ display: "flex", flexDirection: "column", gap: 18 }}>
      {/* Period Comparison Summary Row */}
      <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(240px, 1fr))", gap: 14 }}>
        <div className="card" style={{ padding: 16, borderRadius: 8, border: "1px solid #cbd5e1", background: "#ffffff" }}>
          <div style={{ fontSize: 11, fontWeight: 700, color: "#64748b", textTransform: "uppercase" }}>
            30-Day Rolling Comparison
          </div>
          <div style={{ display: "flex", alignItems: "baseline", gap: 10, marginTop: 6 }}>
            <span className="tabular-nums" style={{ fontSize: 24, fontWeight: 800, color: "#0b2545" }}>
              {trends.last_30_days_count}
            </span>
            <span style={{ fontSize: 12, color: "#475569" }}>
              vs {trends.prev_30_days_count} prior 30d
            </span>
          </div>
          <div style={{ fontSize: 12, fontWeight: 700, marginTop: 4, color: (trends.last_30_days_change_pct || 0) > 0 ? "#b91c1c" : "#15803d" }}>
            {trends.last_30_days_change_pct !== null
              ? `${trends.last_30_days_change_pct > 0 ? "+" : ""}${trends.last_30_days_change_pct}% change`
              : "Insufficient baseline"}
          </div>
        </div>

        <div className="card" style={{ padding: 16, borderRadius: 8, border: "1px solid #cbd5e1", background: "#ffffff" }}>
          <div style={{ fontSize: 11, fontWeight: 700, color: "#64748b", textTransform: "uppercase" }}>
            Monthly Comparison ({trends.current_month_label || "N/A"})
          </div>
          <div style={{ display: "flex", alignItems: "baseline", gap: 10, marginTop: 6 }}>
            <span className="tabular-nums" style={{ fontSize: 24, fontWeight: 800, color: "#0b2545" }}>
              {trends.current_month_count}
            </span>
            <span style={{ fontSize: 12, color: "#475569" }}>
              vs {trends.previous_month_count} in {trends.previous_month_label || "prior month"}
            </span>
          </div>
          <div style={{ fontSize: 12, fontWeight: 700, marginTop: 4, color: (trends.monthly_change_pct || 0) > 0 ? "#b91c1c" : "#15803d" }}>
            {trends.monthly_change_pct !== null
              ? `${trends.monthly_change_pct > 0 ? "+" : ""}${trends.monthly_change_pct}% month-over-month`
              : "Single month window"}
          </div>
        </div>

        <div className="card" style={{ padding: 16, borderRadius: 8, border: "1px solid #cbd5e1", background: "#ffffff" }}>
          <div style={{ fontSize: 11, fontWeight: 700, color: "#64748b", textTransform: "uppercase" }}>
            Statistical Anomalies (Isolation Forest)
          </div>
          <div style={{ display: "flex", alignItems: "baseline", gap: 10, marginTop: 6 }}>
            <span className="tabular-nums" style={{ fontSize: 24, fontWeight: 800, color: "#b45309" }}>
              {trends.anomalies?.length || 0}
            </span>
            <span style={{ fontSize: 12, color: "#475569" }}>unusual spike dates</span>
          </div>
          <div style={{ fontSize: 11.5, color: "#64748b", marginTop: 4 }}>
            Historical statistical observations, not deterministic predictions.
          </div>
        </div>
      </div>

      {/* Chart 1: Interactive SVG Line Chart */}
      <div className="card" style={{ padding: 18, borderRadius: 8, border: "1px solid #cbd5e1", background: "#ffffff" }}>
        <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between", flexWrap: "wrap", gap: 10, marginBottom: 10 }}>
          <div style={{ display: "flex", alignItems: "center", gap: 8 }}>
            <Activity size={16} color="#0b2545" />
            <span style={{ fontSize: 13, fontWeight: 800, color: "#0b2545" }}>
              Crime Trends Over Time (Daily Count &amp; 7-Day Moving Average)
            </span>
          </div>

          <div style={{ display: "flex", alignItems: "center", gap: 14, fontSize: 11.5 }}>
            <span style={{ display: "inline-flex", alignItems: "center", gap: 5 }}>
              <span style={{ width: 14, height: 2.5, background: "#0284c7", display: "inline-block" }} />
              Reported Count
            </span>
            <span style={{ display: "inline-flex", alignItems: "center", gap: 5 }}>
              <span style={{ width: 14, height: 2.5, borderTop: "2.5px dashed #0b2545", display: "inline-block" }} />
              7-Day Moving Avg
            </span>
            <span style={{ display: "inline-flex", alignItems: "center", gap: 5 }}>
              <span style={{ width: 8, height: 8, borderRadius: "50%", background: "#dc2626", display: "inline-block" }} />
              Anomaly Spike
            </span>
          </div>
        </div>

        {series.length === 0 ? (
          <div style={{ padding: "36px 0", textAlign: "center", color: "#64748b", fontSize: 13 }}>
            No time-series points available for current filters.
          </div>
        ) : (
          <div style={{ position: "relative", overflowX: "auto" }}>
            {hoveredPoint && (
              <div
                style={{
                  marginBottom: 8,
                  padding: "6px 12px",
                  background: "#f8fafc",
                  border: "1px solid #cbd5e1",
                  borderRadius: 6,
                  fontSize: 12,
                  display: "inline-flex",
                  gap: 14,
                }}
              >
                <span><strong>Date:</strong> {hoveredPoint.period}</span>
                <span><strong>Incidents:</strong> {hoveredPoint.count}</span>
                <span><strong>7d Moving Avg:</strong> {hoveredPoint.moving_avg}</span>
                {hoveredPoint.is_anomaly && (
                  <span style={{ color: "#b91c1c", fontWeight: 700 }}>Unusual Spike Detected</span>
                )}
              </div>
            )}

            <svg viewBox={`0 0 ${width} ${height}`} style={{ width: "100%", height: "auto", minWidth: 460 }}>
              {/* Horizontal grid lines */}
              {[0, 0.25, 0.5, 0.75, 1].map((frac) => {
                const yVal = Math.round(maxY * frac);
                const y = toY(yVal);
                return (
                  <g key={frac}>
                    <line x1={padL} y1={y} x2={width - padR} y2={y} stroke="#e2e8f0" strokeWidth="1" />
                    <text x={padL - 6} y={y + 4} textAnchor="end" fontSize="10" fill="#64748b">
                      {yVal}
                    </text>
                  </g>
                );
              })}

              {/* Daily line */}
              <path d={countPath} fill="none" stroke="#0284c7" strokeWidth="1.8" opacity="0.85" />

              {/* 7-day moving average line */}
              <path d={maPath} fill="none" stroke="#0b2545" strokeWidth="2.4" strokeDasharray="5,4" />

              {/* Interactive points & anomaly circles */}
              {series.map((pt, i) => (
                <g key={pt.period}>
                  {pt.is_anomaly && (
                    <circle cx={toX(i)} cy={toY(pt.count)} r="5" fill="#dc2626" stroke="#ffffff" strokeWidth="1.5" />
                  )}
                  <circle
                    cx={toX(i)}
                    cy={toY(pt.count)}
                    r="5"
                    fill="transparent"
                    style={{ cursor: "pointer" }}
                    onMouseEnter={() => setHoveredIdx(i)}
                    onMouseLeave={() => setHoveredIdx(null)}
                  />
                </g>
              ))}

              {/* X-axis boundary labels */}
              {series.length > 0 && (
                <>
                  <text x={padL} y={height - 10} fontSize="10" fill="#64748b">
                    {series[0].period}
                  </text>
                  <text x={width / 2} y={height - 10} textAnchor="middle" fontSize="10" fill="#64748b">
                    {series[Math.floor(series.length / 2)].period}
                  </text>
                  <text x={width - padR} y={height - 10} textAnchor="end" fontSize="10" fill="#64748b">
                    {series[series.length - 1].period}
                  </text>
                </>
              )}
            </svg>
          </div>
        )}
      </div>

      {/* Category & Location Emerging Trends Split */}
      <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(320px, 1fr))", gap: 16 }}>
        <div className="card" style={{ padding: 18, borderRadius: 8, border: "1px solid #cbd5e1", background: "#ffffff" }}>
          <div style={{ fontSize: 13, fontWeight: 800, color: "#0b2545", marginBottom: 12, borderBottom: "1px solid #e2e8f0", paddingBottom: 8 }}>
            Category Trend Analysis (Last 30d vs Prior 30d)
          </div>
          <div style={{ display: "flex", flexDirection: "column", gap: 8 }}>
            {(trends.category_trends || []).map((t) => {
              const badge = STATUS_BADGE[t.status] || STATUS_BADGE.Stable;
              const Icon = badge.icon;
              return (
                <div
                  key={t.category}
                  style={{
                    display: "flex",
                    alignItems: "center",
                    justifyContent: "space-between",
                    padding: "8px 10px",
                    borderRadius: 6,
                    background: "#f8fafc",
                    border: "1px solid #e2e8f0",
                    fontSize: 12,
                  }}
                >
                  <div>
                    <div style={{ fontWeight: 700, color: "#0b2545" }}>{t.category}</div>
                    <div style={{ fontSize: 11, color: "#64748b" }}>
                      {t.current_count} recent vs {t.previous_count} prior ({t.change_pct !== null ? `${t.change_pct > 0 ? "+" : ""}${t.change_pct}%` : "N/A"})
                    </div>
                  </div>
                  <span
                    style={{
                      display: "inline-flex",
                      alignItems: "center",
                      gap: 4,
                      padding: "3px 8px",
                      borderRadius: 12,
                      fontSize: 11,
                      fontWeight: 700,
                      background: badge.bg,
                      border: `1px solid ${badge.border}`,
                      color: badge.color,
                      whiteSpace: "nowrap",
                    }}
                  >
                    <Icon size={12} />
                    <span>{t.status}</span>
                  </span>
                </div>
              );
            })}
          </div>
        </div>

        <div className="card" style={{ padding: 18, borderRadius: 8, border: "1px solid #cbd5e1", background: "#ffffff" }}>
          <div style={{ fontSize: 13, fontWeight: 800, color: "#0b2545", marginBottom: 12, borderBottom: "1px solid #e2e8f0", paddingBottom: 8 }}>
            Location Frequency Shifts &amp; Anomaly Alerts
          </div>
          <div style={{ display: "flex", flexDirection: "column", gap: 8 }}>
            {(trends.location_trends || []).slice(0, 6).map((l) => {
              const badge = STATUS_BADGE[l.status] || STATUS_BADGE.Stable;
              const Icon = badge.icon;
              return (
                <div
                  key={l.location_label}
                  style={{
                    display: "flex",
                    alignItems: "center",
                    justifyContent: "space-between",
                    padding: "8px 10px",
                    borderRadius: 6,
                    background: "#f8fafc",
                    border: "1px solid #e2e8f0",
                    fontSize: 12,
                  }}
                >
                  <div>
                    <div style={{ fontWeight: 700, color: "#0b2545" }}>{l.location_label}</div>
                    <div style={{ fontSize: 11, color: "#64748b" }}>
                      {l.current_count} recent vs {l.previous_count} prior ({l.change_pct !== null ? `${l.change_pct > 0 ? "+" : ""}${l.change_pct}%` : "N/A"})
                    </div>
                  </div>
                  <span
                    style={{
                      display: "inline-flex",
                      alignItems: "center",
                      gap: 4,
                      padding: "3px 8px",
                      borderRadius: 12,
                      fontSize: 11,
                      fontWeight: 700,
                      background: badge.bg,
                      border: `1px solid ${badge.border}`,
                      color: badge.color,
                    }}
                  >
                    <Icon size={12} />
                    <span>{l.status}</span>
                  </span>
                </div>
              );
            })}

            {trends.anomalies?.length > 0 && (
              <div style={{ marginTop: 8, padding: 10, background: "#fffbeb", border: "1px solid #fde68a", borderRadius: 6 }}>
                <div style={{ fontSize: 11.5, fontWeight: 800, color: "#92400e", marginBottom: 4 }}>
                  Unusual Activity Requiring Further Review:
                </div>
                {trends.anomalies.slice(0, 3).map((a) => (
                  <div key={a.date} style={{ fontSize: 11.5, color: "#78350f", marginTop: 2 }}>
                    • <strong>{a.date}:</strong> {a.incident_count} incidents (rolling avg: {a.rolling_avg}, top: {a.predominant_category})
                  </div>
                ))}
              </div>
            )}
          </div>
        </div>
      </div>

      <div style={{ fontSize: 11.5, color: "#64748b", background: "#f8fafc", padding: "10px 14px", borderRadius: 6, border: "1px solid #e2e8f0" }}>
        <strong>Statistical Methodology Note:</strong> {trends.methodology_note}
      </div>
    </div>
  );
}

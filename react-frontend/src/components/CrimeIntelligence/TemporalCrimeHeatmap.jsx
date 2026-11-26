import { useState } from "react";
import { Clock, Sun, Calendar } from "lucide-react";

const DAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"];

export default function TemporalCrimeHeatmap({ temporal }) {
  const [hoverCell, setHoverCell] = useState(null);

  if (!temporal) return null;

  const matrix = temporal.weekday_hour_matrix || [];
  const hourly = temporal.hourly || [];
  const wvw = temporal.weekday_vs_weekend || {};
  const seasonal = temporal.seasonal || [];

  const maxCell = Math.max(...matrix.map((m) => m.count), 1);
  const maxHr = Math.max(...hourly.map((h) => h.count), 1);

  const cellMap = {};
  matrix.forEach((m) => {
    cellMap[`${m.day}-${m.hour}`] = m.count;
  });

  const getCellColor = (count) => {
    if (count === 0) return "#f1f5f9";
    const ratio = count / maxCell;
    if (ratio >= 0.75) return "#b91c1c";
    if (ratio >= 0.5) return "#d97706";
    if (ratio >= 0.25) return "#0284c7";
    return "#93c5fd";
  };

  return (
    <div style={{ display: "flex", flexDirection: "column", gap: 18 }}>
      {/* Chart 4: Day & Hour Matrix Heatmap */}
      <div className="card" style={{ padding: 18, borderRadius: 8, border: "1px solid #cbd5e1", background: "#ffffff" }}>
        <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between", flexWrap: "wrap", gap: 10, marginBottom: 12, borderBottom: "1px solid #e2e8f0", paddingBottom: 8 }}>
          <div style={{ display: "flex", alignItems: "center", gap: 8 }}>
            <Clock size={16} color="#0b2545" />
            <span style={{ fontSize: 13, fontWeight: 800, color: "#0b2545" }}>
              Day &amp; Hour Incident Concentration Matrix (00:00–23:00)
            </span>
          </div>
          {hoverCell && (
            <span style={{ fontSize: 12, fontWeight: 700, color: "#0b2545", background: "#eff6ff", padding: "3px 10px", borderRadius: 4 }}>
              {hoverCell.day} at {String(hoverCell.hour).padStart(2, "0")}:00 — {hoverCell.count} reported incident(s)
            </span>
          )}
        </div>

        <div style={{ overflowX: "auto" }}>
          <div style={{ minWidth: 640 }}>
            {/* Hour Header */}
            <div style={{ display: "grid", gridTemplateColumns: "92px repeat(24, 1fr)", gap: 2, marginBottom: 4 }}>
              <div />
              {Array.from({ length: 24 }, (_, h) => (
                <div key={h} style={{ fontSize: 10, color: "#64748b", textAlign: "center", fontWeight: 600 }}>
                  {h}
                </div>
              ))}
            </div>

            {/* Day Rows */}
            {DAYS.map((day) => (
              <div key={day} style={{ display: "grid", gridTemplateColumns: "92px repeat(24, 1fr)", gap: 2, marginBottom: 2 }}>
                <div style={{ fontSize: 11.5, fontWeight: 700, color: "#1e293b", display: "flex", alignItems: "center" }}>
                  {day.slice(0, 3)}
                </div>
                {Array.from({ length: 24 }, (_, h) => {
                  const cnt = cellMap[`${day}-${h}`] || 0;
                  return (
                    <div
                      key={h}
                      onMouseEnter={() => setHoverCell({ day, hour: h, count: cnt })}
                      onMouseLeave={() => setHoverCell(null)}
                      style={{
                        height: 22,
                        borderRadius: 3,
                        background: getCellColor(cnt),
                        color: cnt / maxCell >= 0.25 ? "#ffffff" : "#475569",
                        fontSize: 9.5,
                        fontWeight: 700,
                        display: "flex",
                        alignItems: "center",
                        justifyContent: "center",
                        cursor: "pointer",
                      }}
                    >
                      {cnt > 0 ? cnt : ""}
                    </div>
                  );
                })}
              </div>
            ))}
          </div>
        </div>
      </div>

      {/* Hourly Profile + Weekday vs Weekend + Seasonal Breakdown */}
      <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(300px, 1fr))", gap: 16 }}>
        {/* Hourly Distribution */}
        <div className="card" style={{ padding: 18, borderRadius: 8, border: "1px solid #cbd5e1", background: "#ffffff" }}>
          <div style={{ fontSize: 13, fontWeight: 800, color: "#0b2545", marginBottom: 12, borderBottom: "1px solid #e2e8f0", paddingBottom: 8 }}>
            24-Hour Incident Distribution
          </div>
          <div style={{ display: "flex", alignItems: "flex-end", gap: 3, height: 130, paddingTop: 12 }}>
            {hourly.map((h) => {
              const barH = Math.max(4, Math.round((h.count * 100) / maxHr));
              return (
                <div key={h.hour} style={{ flex: 1, display: "flex", flexDirection: "column", alignItems: "center", justifyContent: "flex-end", height: "100%" }}>
                  <div
                    title={`${h.label}: ${h.count} incidents`}
                    style={{
                      width: "100%",
                      height: barH,
                      background: h.hour >= 20 || h.hour <= 4 ? "#0b2545" : "#0284c7",
                      borderRadius: "2px 2px 0 0",
                    }}
                  />
                  {h.hour % 3 === 0 && (
                    <span style={{ fontSize: 9, color: "#64748b", marginTop: 4 }}>{h.hour}</span>
                  )}
                </div>
              );
            })}
          </div>
        </div>

        {/* Weekday vs Weekend + Seasonal */}
        <div className="card" style={{ padding: 18, borderRadius: 8, border: "1px solid #cbd5e1", background: "#ffffff", display: "flex", flexDirection: "column", gap: 16 }}>
          <div>
            <div style={{ display: "flex", alignItems: "center", gap: 6, fontSize: 13, fontWeight: 800, color: "#0b2545", marginBottom: 8 }}>
              <Calendar size={15} />
              <span>Weekday vs Weekend Share</span>
            </div>
            <div style={{ display: "flex", height: 26, borderRadius: 6, overflow: "hidden", border: "1px solid #cbd5e1" }}>
              <div
                style={{
                  width: `${wvw.weekday_pct || 0}%`,
                  background: "#0b2545",
                  color: "#ffffff",
                  fontSize: 11,
                  fontWeight: 700,
                  display: "flex",
                  alignItems: "center",
                  justifyContent: "center",
                }}
              >
                Weekdays: {wvw.weekday_pct || 0}% ({wvw.weekday_count || 0})
              </div>
              <div
                style={{
                  width: `${wvw.weekend_pct || 0}%`,
                  background: "#d97706",
                  color: "#ffffff",
                  fontSize: 11,
                  fontWeight: 700,
                  display: "flex",
                  alignItems: "center",
                  justifyContent: "center",
                }}
              >
                Weekend: {wvw.weekend_pct || 0}% ({wvw.weekend_count || 0})
              </div>
            </div>
          </div>

          <div>
            <div style={{ display: "flex", alignItems: "center", gap: 6, fontSize: 13, fontWeight: 800, color: "#0b2545", marginBottom: 8 }}>
              <Sun size={15} />
              <span>Seasonal Breakdown</span>
            </div>
            <div style={{ display: "flex", flexDirection: "column", gap: 6 }}>
              {seasonal.map((s) => (
                <div key={s.season} style={{ display: "flex", justifyContent: "space-between", fontSize: 12, padding: "5px 8px", background: "#f8fafc", borderRadius: 4, border: "1px solid #e2e8f0" }}>
                  <span style={{ fontWeight: 600, color: "#1e293b" }}>{s.season}</span>
                  <span className="tabular-nums" style={{ fontWeight: 700, color: "#0b2545" }}>
                    {s.count} ({s.percentage}%)
                  </span>
                </div>
              ))}
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}

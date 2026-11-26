import { useState } from "react";
import { PieChart, BarChart3, MapPin, Calendar } from "lucide-react";

const PALETTE = [
  "#0b2545",
  "#d97706",
  "#0284c7",
  "#15803d",
  "#b91c1c",
  "#7c3aed",
  "#0f766e",
  "#be185d",
  "#475569",
];

function polarToCartesian(cx, cy, r, angleDeg) {
  const rad = ((angleDeg - 90) * Math.PI) / 180.0;
  return { x: cx + r * Math.cos(rad), y: cy + r * Math.sin(rad) };
}

function describeArc(cx, cy, rOuter, rInner, startAngle, endAngle) {
  const startOuter = polarToCartesian(cx, cy, rOuter, endAngle);
  const endOuter = polarToCartesian(cx, cy, rOuter, startAngle);
  const startInner = polarToCartesian(cx, cy, rInner, endAngle);
  const endInner = polarToCartesian(cx, cy, rInner, startAngle);
  const largeArc = endAngle - startAngle <= 180 ? "0" : "1";
  return [
    "M", startOuter.x, startOuter.y,
    "A", rOuter, rOuter, 0, largeArc, 0, endOuter.x, endOuter.y,
    "L", endInner.x, endInner.y,
    "A", rInner, rInner, 0, largeArc, 1, startInner.x, startInner.y,
    "Z",
  ].join(" ");
}

export default function CrimeCategoryChart({
  categories = [],
  totalIncidents = 0,
  topDistricts = [],
  monthlyData = [],
  clusters = [],
  onSelectCategory,
}) {
  const [hoveredCat, setHoveredCat] = useState(null);

  const topCats = categories.slice(0, 8);
  const otherCount = categories.slice(8).reduce((acc, c) => acc + c.count, 0);
  const donutSlices =
    otherCount > 0
      ? [
          ...topCats,
          {
            category: "OTHER CATEGORIES",
            count: otherCount,
            percentage: totalIncidents ? Number(((otherCount * 100) / totalIncidents).toFixed(1)) : 0,
          },
        ]
      : topCats;

  const sliceData = donutSlices.reduce(
    (acc, item, idx) => {
      const span = totalIncidents > 0 ? (item.count / totalIncidents) * 359.99 : 0;
      const start = acc.angle;
      const end = start + span;
      acc.angle = end;
      acc.items.push({
        ...item,
        start,
        end,
        color: PALETTE[idx % PALETTE.length],
      });
      return acc;
    },
    { angle: 0, items: [] }
  ).items;

  const maxDistrictCount = Math.max(...topDistricts.map((d) => d.count), 1);
  const maxMonthCount = Math.max(...monthlyData.map((m) => m.count), 1);
  const maxDensity = Math.max(...clusters.map((c) => c.density_per_sq_km), 1);

  return (
    <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(340px, 1fr))", gap: 16 }}>
      {/* Chart 2: Donut Chart — Crime Category Distribution */}
      <div className="card" style={{ padding: 18, borderRadius: 8, border: "1px solid #cbd5e1", background: "#ffffff" }}>
        <div style={{ display: "flex", alignItems: "center", gap: 8, marginBottom: 14, borderBottom: "1px solid #e2e8f0", paddingBottom: 8 }}>
          <PieChart size={16} color="#0b2545" />
          <span style={{ fontSize: 13, fontWeight: 800, color: "#0b2545" }}>
            Crime Category Distribution (Donut Chart)
          </span>
        </div>

        {totalIncidents === 0 ? (
          <div style={{ fontSize: 13, color: "#64748b", padding: "30px 0", textAlign: "center" }}>
            No records in selected filter window.
          </div>
        ) : (
          <div style={{ display: "flex", alignItems: "center", gap: 16, flexWrap: "wrap" }}>
            <svg width="176" height="176" viewBox="0 0 180 180" style={{ flexShrink: 0, margin: "0 auto" }}>
              {sliceData.map((s) => (
                <path
                  key={s.category}
                  d={describeArc(90, 90, hoveredCat === s.category ? 82 : 76, 46, s.start, s.end)}
                  fill={s.color}
                  stroke="#ffffff"
                  strokeWidth="1.5"
                  style={{ cursor: "pointer", transition: "all 0.15s" }}
                  onMouseEnter={() => setHoveredCat(s.category)}
                  onMouseLeave={() => setHoveredCat(null)}
                  onClick={() => onSelectCategory && s.category !== "OTHER CATEGORIES" && onSelectCategory(s.category)}
                />
              ))}
              <text x="90" y="86" textAnchor="middle" fontSize="18" fontWeight="800" fill="#0b2545">
                {hoveredCat
                  ? sliceData.find((x) => x.category === hoveredCat)?.count
                  : totalIncidents}
              </text>
              <text x="90" y="103" textAnchor="middle" fontSize="10" fontWeight="600" fill="#64748b">
                {hoveredCat
                  ? `${sliceData.find((x) => x.category === hoveredCat)?.percentage}%`
                  : "Total Incidents"}
              </text>
            </svg>

            <div style={{ flex: 1, minWidth: 160, display: "flex", flexDirection: "column", gap: 6 }}>
              {sliceData.map((s) => (
                <div
                  key={s.category}
                  onMouseEnter={() => setHoveredCat(s.category)}
                  onMouseLeave={() => setHoveredCat(null)}
                  onClick={() => onSelectCategory && s.category !== "OTHER CATEGORIES" && onSelectCategory(s.category)}
                  style={{
                    display: "flex",
                    alignItems: "center",
                    justifyContent: "space-between",
                    fontSize: 11.5,
                    padding: "3px 6px",
                    borderRadius: 4,
                    background: hoveredCat === s.category ? "#f1f5f9" : "transparent",
                    cursor: s.category !== "OTHER CATEGORIES" ? "pointer" : "default",
                  }}
                >
                  <div style={{ display: "flex", alignItems: "center", gap: 6, minWidth: 0 }}>
                    <span style={{ width: 9, height: 9, borderRadius: 2, background: s.color, flexShrink: 0 }} />
                    <span style={{ fontWeight: 600, color: "#1e293b", overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap" }}>
                      {s.category}
                    </span>
                  </div>
                  <span className="tabular-nums" style={{ fontWeight: 700, color: "#0b2545", marginLeft: 8 }}>
                    {s.count} ({s.percentage}%)
                  </span>
                </div>
              ))}
            </div>
          </div>
        )}
      </div>

      {/* Chart 3: Horizontal Bar Chart — Top Crime-Affected Districts */}
      <div className="card" style={{ padding: 18, borderRadius: 8, border: "1px solid #cbd5e1", background: "#ffffff" }}>
        <div style={{ display: "flex", alignItems: "center", gap: 8, marginBottom: 14, borderBottom: "1px solid #e2e8f0", paddingBottom: 8 }}>
          <BarChart3 size={16} color="#0b2545" />
          <span style={{ fontSize: 13, fontWeight: 800, color: "#0b2545" }}>
            Top Reported Districts (Horizontal Bar Chart)
          </span>
        </div>

        {topDistricts.length === 0 ? (
          <div style={{ fontSize: 13, color: "#64748b", padding: "30px 0", textAlign: "center" }}>
            No district breakdown available.
          </div>
        ) : (
          <div style={{ display: "flex", flexDirection: "column", gap: 10 }}>
            {topDistricts.slice(0, 8).map((d) => {
              const widthPct = Math.round((d.count * 100) / maxDistrictCount);
              return (
                <div key={`${d.district}-${d.state}`}>
                  <div style={{ display: "flex", justifyContent: "space-between", fontSize: 12, marginBottom: 3 }}>
                    <span style={{ fontWeight: 700, color: "#1e293b" }}>
                      {d.district} <span style={{ fontWeight: 500, color: "#64748b" }}>({d.state})</span>
                    </span>
                    <span className="tabular-nums" style={{ fontWeight: 800, color: "#0b2545" }}>
                      {d.count}
                    </span>
                  </div>
                  <div style={{ height: 8, background: "#e2e8f0", borderRadius: 4, overflow: "hidden" }}>
                    <div
                      style={{
                        height: "100%",
                        width: `${widthPct}%`,
                        background: "linear-gradient(90deg, #0b2545, #0284c7)",
                        borderRadius: 4,
                      }}
                    />
                  </div>
                </div>
              );
            })}
          </div>
        )}
      </div>

      {/* Chart 5: Monthly Comparison */}
      <div className="card" style={{ padding: 18, borderRadius: 8, border: "1px solid #cbd5e1", background: "#ffffff" }}>
        <div style={{ display: "flex", alignItems: "center", gap: 8, marginBottom: 14, borderBottom: "1px solid #e2e8f0", paddingBottom: 8 }}>
          <Calendar size={16} color="#0b2545" />
          <span style={{ fontSize: 13, fontWeight: 800, color: "#0b2545" }}>
            Monthly Comparison (Reported Volume)
          </span>
        </div>

        {monthlyData.length === 0 ? (
          <div style={{ fontSize: 13, color: "#64748b", padding: "30px 0", textAlign: "center" }}>
            No monthly history available.
          </div>
        ) : (
          <div style={{ display: "flex", alignItems: "flex-end", gap: 10, height: 185, paddingTop: 20 }}>
            {monthlyData.map((m) => {
              const hPct = Math.max(8, Math.round((m.count * 130) / maxMonthCount));
              return (
                <div
                  key={m.month_key}
                  style={{
                    flex: 1,
                    display: "flex",
                    flexDirection: "column",
                    alignItems: "center",
                    justifyContent: "flex-end",
                    height: "100%",
                  }}
                >
                  <span className="tabular-nums" style={{ fontSize: 11, fontWeight: 700, color: "#0b2545", marginBottom: 4 }}>
                    {m.count}
                  </span>
                  <div
                    style={{
                      width: "100%",
                      maxWidth: 42,
                      height: hPct,
                      background: "linear-gradient(180deg, #0b2545 0%, #1d4ed8 100%)",
                      borderRadius: "4px 4px 0 0",
                    }}
                    title={`${m.label}: ${m.count} incidents`}
                  />
                  <span style={{ fontSize: 10, fontWeight: 600, color: "#475569", marginTop: 6, textAlign: "center" }}>
                    {m.label}
                  </span>
                </div>
              );
            })}
          </div>
        )}
      </div>

      {/* Chart 6: Hotspot Density Visualization */}
      <div className="card" style={{ padding: 18, borderRadius: 8, border: "1px solid #cbd5e1", background: "#ffffff" }}>
        <div style={{ display: "flex", alignItems: "center", gap: 8, marginBottom: 14, borderBottom: "1px solid #e2e8f0", paddingBottom: 8 }}>
          <MapPin size={16} color="#0b2545" />
          <span style={{ fontSize: 13, fontWeight: 800, color: "#0b2545" }}>
            Hotspot Spatial Density (Incidents / sq.km)
          </span>
        </div>

        {clusters.length === 0 ? (
          <div style={{ fontSize: 13, color: "#64748b", padding: "30px 0", textAlign: "center" }}>
            No statistical clusters detected under current parameters.
          </div>
        ) : (
          <div style={{ display: "flex", flexDirection: "column", gap: 10 }}>
            {clusters.slice(0, 7).map((c) => {
              const wPct = Math.max(6, Math.round((c.density_per_sq_km * 100) / maxDensity));
              const barColor =
                c.concentration_level === "High concentration"
                  ? "#b91c1c"
                  : c.concentration_level === "Moderate concentration"
                  ? "#d97706"
                  : "#0284c7";
              return (
                <div key={c.location_id}>
                  <div style={{ display: "flex", justifyContent: "space-between", fontSize: 12, marginBottom: 3 }}>
                    <span style={{ fontWeight: 700, color: "#1e293b" }}>
                      {c.location_name}
                    </span>
                    <span className="tabular-nums" style={{ fontWeight: 700, color: barColor }}>
                      {c.density_per_sq_km} / km² ({c.incident_count})
                    </span>
                  </div>
                  <div style={{ height: 8, background: "#e2e8f0", borderRadius: 4, overflow: "hidden" }}>
                    <div style={{ height: "100%", width: `${wPct}%`, background: barColor, borderRadius: 4 }} />
                  </div>
                </div>
              );
            })}
          </div>
        )}
      </div>
    </div>
  );
}

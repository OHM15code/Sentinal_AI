import { Layers, Info } from "lucide-react";

const TIER_STYLES = {
  "High concentration": { bg: "#fef2f2", border: "#fecaca", text: "#b91c1c" },
  "Moderate concentration": { bg: "#fffbeb", border: "#fde68a", text: "#b45309" },
  "Low concentration": { bg: "#eff6ff", border: "#bfdbfe", text: "#0284c7" },
};

export default function HotspotDetails({
  hotspots,
  selectedLocationId,
  onSelectCluster,
}) {
  if (!hotspots) return null;
  const clusters = hotspots.clusters || [];

  return (
    <div
      className="card fade-up"
      style={{
        background: "#ffffff",
        border: "1px solid #cbd5e1",
        borderRadius: 8,
        overflow: "hidden",
      }}
    >
      <div
        style={{
          padding: "14px 18px",
          background: "#f8fafc",
          borderBottom: "1px solid #e2e8f0",
          display: "flex",
          alignItems: "center",
          justifyContent: "space-between",
          flexWrap: "wrap",
          gap: 10,
        }}
      >
        <div style={{ display: "flex", alignItems: "center", gap: 8 }}>
          <Layers size={16} color="#0b2545" />
          <span style={{ fontSize: 13, fontWeight: 800, color: "#0b2545" }}>
            Detected Statistical Hotspots ({hotspots.algorithm})
          </span>
        </div>

        <div style={{ fontSize: 12, color: "#475569", display: "flex", gap: 12, flexWrap: "wrap" }}>
          <span><strong>Clusters:</strong> {hotspots.total_clusters}</span>
          <span><strong>Clustered Incidents:</strong> {hotspots.clustered_incidents}</span>
          <span><strong>Isolated Noise:</strong> {hotspots.isolated_noise_count}</span>
        </div>
      </div>

      {/* Statistical Thresholds Explanation */}
      <div
        style={{
          padding: "10px 18px",
          background: "#eff6ff",
          borderBottom: "1px solid #dbeafe",
          fontSize: 12,
          color: "#1e3a8a",
          display: "flex",
          gap: 8,
          alignItems: "flex-start",
        }}
      >
        <Info size={15} style={{ flexShrink: 0, marginTop: 2 }} />
        <span>{hotspots.threshold_explanation}</span>
      </div>

      {clusters.length === 0 ? (
        <div style={{ padding: 28, textAlign: "center", color: "#64748b", fontSize: 13 }}>
          No dense spatial clusters met the threshold (min_samples = {hotspots.min_samples}, eps = {hotspots.eps_km} km). Try increasing the radius or lowering min samples.
        </div>
      ) : (
        <div
          style={{
            padding: 14,
            display: "grid",
            gridTemplateColumns: "repeat(auto-fit, minmax(260px, 1fr))",
            gap: 10,
            maxHeight: 360,
            overflowY: "auto",
          }}
        >
          {clusters.map((c) => {
            const style = TIER_STYLES[c.concentration_level] || TIER_STYLES["Low concentration"];
            const active = selectedLocationId === c.location_id;
            const topCat = c.top_categories?.[0]?.category || "N/A";
            return (
              <button
                key={c.location_id}
                type="button"
                onClick={() => onSelectCluster && onSelectCluster(c.location_id)}
                style={{
                  padding: "12px 14px",
                  borderRadius: 8,
                  border: active ? "2px solid #0b2545" : "1px solid #cbd5e1",
                  background: active ? "#f1f5f9" : "#ffffff",
                  textAlign: "left",
                  cursor: "pointer",
                  display: "flex",
                  flexDirection: "column",
                  gap: 6,
                }}
              >
                <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: 6, width: "100%" }}>
                  <span style={{ fontSize: 14, fontWeight: 800, color: "#0b2545" }}>
                    {c.location_name}
                  </span>
                  <span
                    style={{
                      padding: "2px 8px",
                      borderRadius: 12,
                      fontSize: 10.5,
                      fontWeight: 700,
                      background: style.bg,
                      border: `1px solid ${style.border}`,
                      color: style.text,
                      whiteSpace: "nowrap",
                    }}
                  >
                    {c.concentration_level}
                  </span>
                </div>

                <div style={{ fontSize: 11.5, color: "#64748b" }}>
                  District {c.district}, {c.state} • Radius {c.radius_km} km
                </div>

                <div style={{ display: "flex", justifyContent: "space-between", fontSize: 12, color: "#1e293b", paddingTop: 4, borderTop: "1px solid #e2e8f0" }}>
                  <span><strong>{c.incident_count}</strong> incidents ({c.density_per_sq_km}/km²)</span>
                  <span style={{ fontWeight: 700, color: "#0b2545" }}>{topCat}</span>
                </div>
              </button>
            );
          })}
        </div>
      )}
    </div>
  );
}

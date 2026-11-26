import { useEffect, useState } from "react";
import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";
import { api } from "../../api";
import {
  MapPin,
  BrainCircuit,
  Loader2,
  GitCompare,
  AlertTriangle,
  Clock,
  ShieldAlert,
} from "lucide-react";

export default function LocationDetailsPanel({
  selectedLocationId,
  clusters = [],
  filters,
}) {
  const [detail, setDetail] = useState(null);
  const [loadingDetail, setLoadingDetail] = useState(false);
  const [compareLocationId, setCompareLocationId] = useState("");
  const [compareDetail, setCompareDetail] = useState(null);
  const [aiAnalysis, setAiAnalysis] = useState(null);
  const [analyzing, setAnalyzing] = useState(false);
  const [error, setError] = useState(null);

  const buildFilterQuery = () => ({
    category: filters.category !== "ALL" ? filters.category : undefined,
    state: filters.state !== "ALL" ? filters.state : undefined,
    district: filters.district !== "ALL" ? filters.district : undefined,
    city: filters.city !== "ALL" ? filters.city : undefined,
    start_date: filters.start_date || undefined,
    end_date: filters.end_date || undefined,
    time_of_day: filters.time_of_day !== "all" ? filters.time_of_day : undefined,
    severity: filters.severity !== "all" ? filters.severity : undefined,
    data_mode: filters.data_mode || "all",
    eps_km: filters.eps_km,
    min_samples: filters.min_samples,
  });

  useEffect(() => {
    if (!selectedLocationId) {
      setDetail(null);
      setAiAnalysis(null);
      return;
    }
    setLoadingDetail(true);
    setAiAnalysis(null);
    setError(null);

    api
      .getLocationIntelligence(selectedLocationId, buildFilterQuery())
      .then((res) => setDetail(res))
      .catch((err) => setError(err.message))
      .finally(() => setLoadingDetail(false));
  }, [selectedLocationId, filters]);

  useEffect(() => {
    if (!compareLocationId) {
      setCompareDetail(null);
      return;
    }
    api
      .getLocationIntelligence(compareLocationId, buildFilterQuery())
      .then((res) => setCompareDetail(res))
      .catch(() => setCompareDetail(null));
  }, [compareLocationId, filters]);

  const handleAnalyzeLocation = async () => {
    if (!selectedLocationId) return;
    setAnalyzing(true);
    setError(null);
    try {
      const res = await api.analyzeLocationWithAI({
        location_id: selectedLocationId,
        ...buildFilterQuery(),
      });
      setAiAnalysis(res);
    } catch (err) {
      setError(`AI analysis failed: ${err.message}`);
    } finally {
      setAnalyzing(false);
    }
  };

  if (!selectedLocationId) {
    return (
      <div className="card" style={{ padding: 28, textAlign: "center", border: "1px solid #cbd5e1", borderRadius: 8, background: "#ffffff" }}>
        <MapPin size={24} color="#64748b" style={{ margin: "0 auto 8px" }} />
        <div style={{ fontSize: 15, fontWeight: 700, color: "#0b2545" }}>
          Select any Hotspot on the Map or Cluster List
        </div>
        <div style={{ fontSize: 13, color: "#64748b", marginTop: 4 }}>
          Click a cluster circle or card to inspect local crime concentration, historical distribution, comparison metrics, and grounded AI explanation.
        </div>
      </div>
    );
  }

  if (loadingDetail) {
    return (
      <div className="card" style={{ padding: 28, textAlign: "center", border: "1px solid #cbd5e1", borderRadius: 8, background: "#ffffff" }}>
        <Loader2 size={24} color="#0b2545" style={{ animation: "spin 1s linear infinite", margin: "0 auto 8px" }} />
        <div style={{ fontSize: 13, color: "#475569" }}>Loading Location Intelligence...</div>
      </div>
    );
  }

  if (error) {
    return (
      <div className="card" style={{ padding: 18, border: "1px solid #fecaca", background: "#fef2f2", borderRadius: 8, color: "#b91c1c", fontSize: 13 }}>
        {error}
      </div>
    );
  }

  if (!detail) return null;

  return (
    <div style={{ display: "flex", flexDirection: "column", gap: 18 }}>
      {/* Primary Location Intelligence Card */}
      <div className="card fade-up" style={{ background: "#ffffff", border: "1px solid #cbd5e1", borderRadius: 8, overflow: "hidden" }}>
        <div
          style={{
            padding: "16px 20px",
            background: "#f8fafc",
            borderBottom: "2px solid #0b2545",
            display: "flex",
            alignItems: "center",
            justifyContent: "space-between",
            flexWrap: "wrap",
            gap: 12,
          }}
        >
          <div>
            <div style={{ fontSize: 11, fontWeight: 700, color: "#b45309", textTransform: "uppercase" }}>
              LOCATION INTELLIGENCE REPORT • {detail.concentration_level}
            </div>
            <div style={{ fontSize: 20, fontWeight: 800, color: "#0b2545" }}>
              {detail.location_name}
            </div>
            <div style={{ fontSize: 12.5, color: "#475569" }}>
              District {detail.district}, {detail.state} • Coordinates: {detail.centroid_lat}, {detail.centroid_lon}
            </div>
          </div>

          <button
            type="button"
            className="btn btn-primary"
            disabled={analyzing}
            onClick={handleAnalyzeLocation}
            style={{ background: "#0b2545", borderColor: "#0b2545" }}
          >
            {analyzing ? (
              <Loader2 size={16} style={{ animation: "spin 1s linear infinite" }} />
            ) : (
              <BrainCircuit size={16} color="#fbbf24" />
            )}
            <span>{analyzing ? "Analyzing Statistics..." : "Analyze This Location"}</span>
          </button>
        </div>

        {/* Verified Summary Strip */}
        <div style={{ padding: 18, display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(175px, 1fr))", gap: 12, borderBottom: "1px solid #e2e8f0" }}>
          <div style={{ padding: 12, background: "#f8fafc", borderRadius: 6, border: "1px solid #e2e8f0" }}>
            <div style={{ fontSize: 11, fontWeight: 700, color: "#64748b", textTransform: "uppercase" }}>Reported Incidents</div>
            <div className="tabular-nums" style={{ fontSize: 22, fontWeight: 800, color: "#0b2545", marginTop: 2 }}>{detail.incident_count}</div>
          </div>
          <div style={{ padding: 12, background: "#f8fafc", borderRadius: 6, border: "1px solid #e2e8f0" }}>
            <div style={{ fontSize: 11, fontWeight: 700, color: "#64748b", textTransform: "uppercase" }}>Cluster Density</div>
            <div className="tabular-nums" style={{ fontSize: 22, fontWeight: 800, color: "#0b2545", marginTop: 2 }}>{detail.density_per_sq_km} <span style={{ fontSize: 12 }}>/km²</span></div>
          </div>
          <div style={{ padding: 12, background: "#f8fafc", borderRadius: 6, border: "1px solid #e2e8f0" }}>
            <div style={{ fontSize: 11, fontWeight: 700, color: "#64748b", textTransform: "uppercase" }}>Top Category</div>
            <div style={{ fontSize: 14, fontWeight: 800, color: "#0b2545", marginTop: 6 }}>{detail.most_frequent_category}</div>
          </div>
          <div style={{ padding: 12, background: "#f8fafc", borderRadius: 6, border: "1px solid #e2e8f0" }}>
            <div style={{ fontSize: 11, fontWeight: 700, color: "#64748b", textTransform: "uppercase" }}>Recent 30d vs Prior 30d</div>
            <div style={{ fontSize: 14, fontWeight: 800, color: (detail.recent_change_pct || 0) > 0 ? "#b91c1c" : "#15803d", marginTop: 6 }}>
              {detail.recent_30d_count} vs {detail.previous_30d_count} ({detail.recent_change_pct !== null ? `${detail.recent_change_pct > 0 ? "+" : ""}${detail.recent_change_pct}%` : "N/A"})
            </div>
          </div>
        </div>

        {/* AI Explanation Panel (Grounded Only in Computed Backend Statistics) */}
        {aiAnalysis && (
          <div style={{ padding: 18, background: "#eff6ff", borderBottom: "1px solid #bfdbfe" }}>
            <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", flexWrap: "wrap", gap: 8, marginBottom: 10 }}>
              <span style={{ fontSize: 12, fontWeight: 800, color: "#1e40af", textTransform: "uppercase" }}>
                AI Statistical Hotspot Explanation (Grounded in Backend Metrics)
              </span>
              <span style={{ fontSize: 11, color: "#475569" }}>
                Model: <code>{aiAnalysis.model_used}</code>
              </span>
            </div>
            <div className="ia-prose" style={{ background: "#ffffff", padding: 16, borderRadius: 8, border: "1px solid #dbeafe" }}>
              <ReactMarkdown remarkPlugins={[remarkGfm]}>
                {aiAnalysis.explanation_markdown}
              </ReactMarkdown>
            </div>
          </div>
        )}

        {/* Breakdown: Categories, Peak Time Periods, Historical Months */}
        <div style={{ padding: 18, display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(260px, 1fr))", gap: 18 }}>
          <div>
            <div style={{ fontSize: 12, fontWeight: 800, color: "#0b2545", textTransform: "uppercase", marginBottom: 8, display: "flex", alignItems: "center", gap: 5 }}>
              <ShieldAlert size={14} />
              <span>Category Breakdown</span>
            </div>
            <div style={{ display: "flex", flexDirection: "column", gap: 6 }}>
              {(detail.category_breakdown || []).map((c) => (
                <div key={c.category} style={{ display: "flex", justifyContent: "space-between", fontSize: 12.5, padding: "6px 10px", background: "#f8fafc", borderRadius: 6, border: "1px solid #e2e8f0" }}>
                  <span style={{ fontWeight: 600 }}>{c.category}</span>
                  <span className="tabular-nums" style={{ fontWeight: 700, color: "#0b2545" }}>{c.count} ({c.share_pct}%)</span>
                </div>
              ))}
            </div>
          </div>

          <div style={{ display: "flex", flexDirection: "column", gap: 14 }}>
            <div>
              <div style={{ fontSize: 12, fontWeight: 800, color: "#0b2545", textTransform: "uppercase", marginBottom: 8, display: "flex", alignItems: "center", gap: 5 }}>
                <Clock size={14} />
                <span>Higher Activity Time Periods</span>
              </div>
              {(detail.peak_time_periods || []).map((p) => (
                <div key={p} style={{ fontSize: 12.5, padding: "6px 10px", background: "#f8fafc", borderRadius: 6, border: "1px solid #e2e8f0", marginBottom: 5 }}>
                  {p}
                </div>
              ))}
            </div>

            <div>
              <div style={{ fontSize: 12, fontWeight: 800, color: "#0b2545", textTransform: "uppercase", marginBottom: 8 }}>
                Monthly Incident History
              </div>
              <div style={{ display: "flex", gap: 6, flexWrap: "wrap" }}>
                {(detail.historical_monthly_distribution || []).map((m) => (
                  <span key={m.month} className="chip chip-slate" style={{ fontSize: 11 }}>
                    {m.month}: {m.count}
                  </span>
                ))}
              </div>
            </div>
          </div>
        </div>

        {/* Compare Two Locations */}
        {clusters.length > 1 && (
          <div style={{ padding: 18, background: "#f8fafc", borderTop: "1px solid #e2e8f0" }}>
            <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between", flexWrap: "wrap", gap: 10, marginBottom: 12 }}>
              <div style={{ display: "flex", alignItems: "center", gap: 6, fontSize: 13, fontWeight: 800, color: "#0b2545" }}>
                <GitCompare size={15} />
                <span>Compare Two Locations Side-by-Side</span>
              </div>
              <select
                className="field-select"
                value={compareLocationId}
                onChange={(e) => setCompareLocationId(e.target.value)}
                style={{ maxWidth: 280, height: 34, fontSize: 12.5 }}
              >
                <option value="">Select second hotspot to compare...</option>
                {clusters
                  .filter((c) => c.location_id !== selectedLocationId)
                  .map((c) => (
                    <option key={c.location_id} value={c.location_id}>
                      {c.location_name} ({c.incident_count} incidents)
                    </option>
                  ))}
              </select>
            </div>

            {compareDetail && (
              <div style={{ overflowX: "auto" }}>
                <table className="data-table" style={{ background: "#ffffff", borderRadius: 6, border: "1px solid #cbd5e1", fontSize: 12.5 }}>
                  <thead>
                    <tr>
                      <th>Metric</th>
                      <th>{detail.location_name}</th>
                      <th>{compareDetail.location_name}</th>
                    </tr>
                  </thead>
                  <tbody>
                    <tr>
                      <td><strong>District / State</strong></td>
                      <td>{detail.district}, {detail.state}</td>
                      <td>{compareDetail.district}, {compareDetail.state}</td>
                    </tr>
                    <tr>
                      <td><strong>Total Reported Incidents</strong></td>
                      <td className="tabular-nums">{detail.incident_count}</td>
                      <td className="tabular-nums">{compareDetail.incident_count}</td>
                    </tr>
                    <tr>
                      <td><strong>Concentration Tier</strong></td>
                      <td>{detail.concentration_level}</td>
                      <td>{compareDetail.concentration_level}</td>
                    </tr>
                    <tr>
                      <td><strong>Spatial Density (/km²)</strong></td>
                      <td className="tabular-nums">{detail.density_per_sq_km}</td>
                      <td className="tabular-nums">{compareDetail.density_per_sq_km}</td>
                    </tr>
                    <tr>
                      <td><strong>Most Frequent Category</strong></td>
                      <td>{detail.most_frequent_category}</td>
                      <td>{compareDetail.most_frequent_category}</td>
                    </tr>
                    <tr>
                      <td><strong>30-Day Trend Shift</strong></td>
                      <td>{detail.recent_change_pct !== null ? `${detail.recent_change_pct > 0 ? "+" : ""}${detail.recent_change_pct}%` : "N/A"}</td>
                      <td>{compareDetail.recent_change_pct !== null ? `${compareDetail.recent_change_pct > 0 ? "+" : ""}${compareDetail.recent_change_pct}%` : "N/A"}</td>
                    </tr>
                  </tbody>
                </table>
              </div>
            )}
          </div>
        )}

        {/* Nearby Reported Incidents (Sanitized — No PII) */}
        {detail.nearby_incidents?.length > 0 && (
          <div style={{ padding: 18, borderTop: "1px solid #e2e8f0" }}>
            <div style={{ fontSize: 12, fontWeight: 800, color: "#0b2545", textTransform: "uppercase", marginBottom: 10 }}>
              Recent Sanitized Incidents in Cluster (No PII Displayed)
            </div>
            <div style={{ overflowX: "auto" }}>
              <table className="data-table" style={{ fontSize: 12 }}>
                <thead>
                  <tr>
                    <th>Date &amp; Time</th>
                    <th>Category</th>
                    <th>Locality</th>
                    <th>Severity</th>
                    <th>Source</th>
                  </tr>
                </thead>
                <tbody>
                  {detail.nearby_incidents.slice(0, 8).map((inc) => (
                    <tr key={inc.id}>
                      <td className="tabular-nums">{inc.incident_date} {inc.incident_time}</td>
                      <td style={{ fontWeight: 700, color: "#0b2545" }}>{inc.crime_category}</td>
                      <td>{inc.locality}, {inc.city}</td>
                      <td>
                        <span className={`chip ${inc.severity === "High" ? "chip-red" : inc.severity === "Moderate" ? "chip-amber" : "chip-slate"}`} style={{ height: 20, fontSize: 10 }}>
                          {inc.severity}
                        </span>
                      </td>
                      <td>{inc.data_source}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        )}
      </div>
    </div>
  );
}

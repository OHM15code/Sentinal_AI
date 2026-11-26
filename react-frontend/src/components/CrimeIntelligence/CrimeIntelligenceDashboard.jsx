import { useState, useEffect, useCallback, useRef } from "react";
import { api } from "../../api";
import CrimeFilters from "./CrimeFilters";
import CrimeHeatmap from "./CrimeHeatmap";
import HotspotDetails from "./HotspotDetails";
import CrimeCategoryChart from "./CrimeCategoryChart";
import CrimeTrendChart from "./CrimeTrendChart";
import TemporalCrimeHeatmap from "./TemporalCrimeHeatmap";
import LocationDetailsPanel from "./LocationDetailsPanel";
import {
  MapPin,
  BarChart3,
  TrendingUp,
  Clock,
  UploadCloud,
  AlertTriangle,
  Database,
  CheckCircle2,
  Loader2,
  ShieldAlert,
  Layers,
  Trash2,
  RefreshCw,
} from "lucide-react";

const INITIAL_FILTERS = {
  category: "ALL",
  state: "ALL",
  district: "ALL",
  city: "ALL",
  start_date: "",
  end_date: "",
  time_of_day: "all",
  severity: "all",
  data_mode: "all",
  algorithm: "dbscan",
  eps_km: 3.0,
  min_samples: 3,
  bandwidth_km: 3.5,
};

export default function CrimeIntelligenceDashboard() {
  const [filters, setFilters] = useState(INITIAL_FILTERS);
  const [filterOptions, setFilterOptions] = useState(null);
  const [activeSubTab, setActiveSubTab] = useState("map");

  const [overview, setOverview] = useState(null);
  const [heatmap, setHeatmap] = useState(null);
  const [hotspots, setHotspots] = useState(null);
  const [incidentsRes, setIncidentsRes] = useState(null);
  const [categoriesRes, setCategoriesRes] = useState(null);
  const [temporalRes, setTemporalRes] = useState(null);
  const [trendsRes, setTrendsRes] = useState(null);

  const [selectedLocationId, setSelectedLocationId] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  // CSV Upload & Preview state
  const csvInputRef = useRef(null);
  const [csvPreview, setCsvPreview] = useState(null);
  const [csvLoading, setCsvLoading] = useState(false);
  const [csvMessage, setCsvMessage] = useState(null);
  const [csvError, setCsvError] = useState(null);

  const fetchFilterOptions = useCallback(async () => {
    try {
      const opts = await api.getCrimeFilterOptions();
      setFilterOptions(opts);
    } catch (_) {}
  }, []);

  const fetchAnalytics = useCallback(async () => {
    setLoading(true);
    setError(null);

    const commonParams = {
      category: filters.category !== "ALL" ? filters.category : undefined,
      state: filters.state !== "ALL" ? filters.state : undefined,
      district: filters.district !== "ALL" ? filters.district : undefined,
      city: filters.city !== "ALL" ? filters.city : undefined,
      start_date: filters.start_date || undefined,
      end_date: filters.end_date || undefined,
      time_of_day: filters.time_of_day !== "all" ? filters.time_of_day : undefined,
      severity: filters.severity !== "all" ? filters.severity : undefined,
      data_mode: filters.data_mode,
    };

    try {
      const [ov, hm, hs, inc, cats, temp, tr] = await Promise.all([
        api.getCrimeOverview({ ...commonParams, eps_km: filters.eps_km, min_samples: filters.min_samples }),
        api.getCrimeHeatmap({ ...commonParams, bandwidth_km: filters.bandwidth_km }),
        api.getCrimeHotspots({ ...commonParams, eps_km: filters.eps_km, min_samples: filters.min_samples, algorithm: filters.algorithm }),
        api.getCrimeIncidents({ ...commonParams, page: 1, page_size: 350 }),
        api.getCrimeCategories(commonParams),
        api.getCrimeTemporal(commonParams),
        api.getCrimeTrends(commonParams),
      ]);

      setOverview(ov);
      setHeatmap(hm);
      setHotspots(hs);
      setIncidentsRes(inc);
      setCategoriesRes(cats);
      setTemporalRes(temp);
      setTrendsRes(tr);

      // Select top cluster automatically if none selected or old selection disappeared
      if (hs?.clusters?.length > 0) {
        setSelectedLocationId((cur) =>
          cur && hs.clusters.some((c) => c.location_id === cur) ? cur : hs.clusters[0].location_id
        );
      } else {
        setSelectedLocationId(null);
      }
    } catch (err) {
      setError(err.message || "Failed to load Crime Intelligence analytics.");
    } finally {
      setLoading(false);
    }
  }, [filters]);

  useEffect(() => {
    fetchFilterOptions();
  }, [fetchFilterOptions]);

  useEffect(() => {
    fetchAnalytics();
  }, [fetchAnalytics]);

  const handleSelectClusterFromMap = (locationId) => {
    setSelectedLocationId(locationId);
  };

  const handleCSVPreview = async (file) => {
    if (!file) return;
    setCsvError(null);
    setCsvMessage(null);
    setCsvLoading(true);
    try {
      const preview = await api.previewCrimeCSV(file);
      setCsvPreview(preview);
    } catch (err) {
      setCsvError(err.message);
    } finally {
      setCsvLoading(false);
    }
  };

  const handleCSVCommit = async () => {
    if (!csvPreview?.import_token) return;
    setCsvLoading(true);
    setCsvError(null);
    try {
      const res = await api.commitCrimeCSV({
        import_token: csvPreview.import_token,
        dataset_label: "imported_csv",
      });
      setCsvMessage(res.message);
      setCsvPreview(null);
      await fetchFilterOptions();
      await fetchAnalytics();
    } catch (err) {
      setCsvError(err.message);
    } finally {
      setCsvLoading(false);
    }
  };

  const handleClearDemo = async () => {
    setCsvLoading(true);
    try {
      const res = await api.clearDemoCrimeData();
      setCsvMessage(`Removed ${res.removed_demo_records} demonstration records. Verified & imported records preserved.`);
      await fetchFilterOptions();
      await fetchAnalytics();
    } catch (err) {
      setCsvError(err.message);
    } finally {
      setCsvLoading(false);
    }
  };

  const handleRestoreDemo = async () => {
    setCsvLoading(true);
    try {
      const res = await api.restoreDemoCrimeData();
      setCsvMessage(`Restored ${res.inserted_demo_records} documented demonstration records.`);
      await fetchFilterOptions();
      await fetchAnalytics();
    } catch (err) {
      setCsvError(err.message);
    } finally {
      setCsvLoading(false);
    }
  };

  const hasDemoData = Boolean(overview?.has_demo_data);
  const totalIncidents = overview?.total_incidents || 0;

  const SUB_TABS = [
    { id: "map", label: "Interactive Map & Hotspots", icon: MapPin },
    { id: "location", label: "Location Intelligence & AI", icon: Layers },
    { id: "patterns", label: "Categories & Temporal Patterns", icon: Clock },
    { id: "trends", label: "Emerging Trends & Anomalies", icon: TrendingUp },
    { id: "data", label: "Dataset & CSV Import", icon: Database },
  ];

  return (
    <div style={{ display: "flex", flexDirection: "column", gap: 18 }}>
      {/* ── Module Header ───────────────────────────────────────────────── */}
      <div
        className="card fade-up"
        style={{
          background: "linear-gradient(135deg, #0b2545 0%, #0f2d59 100%)",
          color: "#ffffff",
          borderRadius: 10,
          padding: "18px 22px",
          display: "flex",
          alignItems: "center",
          justifyContent: "space-between",
          flexWrap: "wrap",
          gap: 14,
          boxShadow: "var(--shadow-float)",
        }}
      >
        <div style={{ display: "flex", alignItems: "center", gap: 12 }}>
          <div
            style={{
              width: 42,
              height: 42,
              borderRadius: 8,
              background: "rgba(255,255,255,0.12)",
              border: "1px solid rgba(255,255,255,0.22)",
              display: "flex",
              alignItems: "center",
              justifyContent: "center",
              flexShrink: 0,
            }}
          >
            <MapPin size={22} color="#fbbf24" />
          </div>
          <div>
            <div style={{ fontSize: 11, fontWeight: 700, color: "#fbbf24", textTransform: "uppercase", letterSpacing: "0.05em" }}>
              SENTINEL AI CRIME INTELLIGENCE
            </div>
            <div style={{ fontSize: 19, fontWeight: 800, color: "#ffffff" }}>
              AI Crime Pattern &amp; Hotspot Detection
            </div>
            <div style={{ fontSize: 12.5, color: "#cbd5e1", marginTop: 2 }}>
              Analyze geographical crime patterns, identify recurring hotspots, visualize crime density, and discover emerging crime trends using AI-powered geospatial analytics.
            </div>
          </div>
        </div>

        <div style={{ display: "flex", alignItems: "center", gap: 8 }}>
          {hasDemoData && (
            <span
              style={{
                padding: "4px 10px",
                borderRadius: 4,
                background: "#fbbf24",
                color: "#0b2545",
                fontSize: 11,
                fontWeight: 800,
                letterSpacing: "0.05em",
              }}
            >
              DEMO DATA ACTIVE
            </span>
          )}
          <button
            type="button"
            onClick={() => setActiveSubTab("data")}
            style={{
              background: "rgba(255,255,255,0.12)",
              border: "1px solid rgba(255,255,255,0.25)",
              color: "#ffffff",
              padding: "6px 12px",
              borderRadius: 6,
              fontSize: 12,
              fontWeight: 600,
              cursor: "pointer",
              display: "inline-flex",
              alignItems: "center",
              gap: 6,
            }}
          >
            <UploadCloud size={14} />
            <span>Import Historical CSV</span>
          </button>
        </div>
      </div>

      {/* ── Explicit DEMO DATA Indicator Banner (Requirement 12) ──────────── */}
      {hasDemoData && (
        <div
          style={{
            padding: "11px 16px",
            background: "#fffbeb",
            border: "1px solid #fde68a",
            borderLeft: "4px solid #d97706",
            borderRadius: 6,
            fontSize: 12.5,
            color: "#92400e",
            display: "flex",
            alignItems: "center",
            justifyContent: "space-between",
            flexWrap: "wrap",
            gap: 10,
          }}
        >
          <div style={{ display: "flex", alignItems: "center", gap: 8 }}>
            <AlertTriangle size={16} color="#d97706" style={{ flexShrink: 0 }} />
            <span>
              <strong>DEMO DATA INDICATOR:</strong> The active analytics view includes documented illustrative Indian sample records (<code>india_crime_demo.csv</code>) alongside real Sentinel AI records. Results are illustrative and can be replaced with verified public or NCRB CSV datasets at any time.
            </span>
          </div>
          <button
            type="button"
            onClick={() => setActiveSubTab("data")}
            style={{
              padding: "4px 10px",
              borderRadius: 4,
              border: "1px solid #d97706",
              background: "#ffffff",
              color: "#92400e",
              fontSize: 11.5,
              fontWeight: 700,
              cursor: "pointer",
            }}
          >
            Manage / Replace Data
          </button>
        </div>
      )}

      {/* ── 5 KPI Summary Cards ─────────────────────────────────────────── */}
      <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(200px, 1fr))", gap: 12 }}>
        <div className="card" style={{ padding: 16, borderRadius: 8, border: "1px solid #cbd5e1", background: "#ffffff" }}>
          <div style={{ fontSize: 11, fontWeight: 700, color: "#64748b", textTransform: "uppercase" }}>
            1. Total Reported Incidents
          </div>
          <div className="tabular-nums" style={{ fontSize: 26, fontWeight: 800, color: "#0b2545", marginTop: 4 }}>
            {loading ? "—" : totalIncidents}
          </div>
          <div style={{ fontSize: 11, color: "#64748b", marginTop: 2 }}>
            Filtered across active dataset
          </div>
        </div>

        <div className="card" style={{ padding: 16, borderRadius: 8, border: "1px solid #cbd5e1", background: "#ffffff" }}>
          <div style={{ fontSize: 11, fontWeight: 700, color: "#64748b", textTransform: "uppercase" }}>
            2. Active Statistical Hotspots
          </div>
          <div className="tabular-nums" style={{ fontSize: 26, fontWeight: 800, color: "#b91c1c", marginTop: 4 }}>
            {loading ? "—" : overview?.active_hotspots ?? 0}
          </div>
          <div style={{ fontSize: 11, color: "#64748b", marginTop: 2 }}>
            {filters.algorithm.toUpperCase()} (eps={filters.eps_km} km)
          </div>
        </div>

        <div className="card" style={{ padding: 16, borderRadius: 8, border: "1px solid #cbd5e1", background: "#ffffff" }}>
          <div style={{ fontSize: 11, fontWeight: 700, color: "#64748b", textTransform: "uppercase" }}>
            3. Most Reported Category
          </div>
          <div style={{ fontSize: 16, fontWeight: 800, color: "#0b2545", marginTop: 8 }}>
            {loading ? "—" : overview?.most_reported_category || "N/A"}
          </div>
          <div style={{ fontSize: 11, color: "#64748b", marginTop: 2 }}>
            {overview?.most_reported_category_count ?? 0} reported incidents
          </div>
        </div>

        <div className="card" style={{ padding: 16, borderRadius: 8, border: "1px solid #cbd5e1", background: "#ffffff" }}>
          <div style={{ fontSize: 11, fontWeight: 700, color: "#64748b", textTransform: "uppercase" }}>
            4. Highest Incident District
          </div>
          <div style={{ fontSize: 16, fontWeight: 800, color: "#0b2545", marginTop: 8 }}>
            {loading ? "—" : overview?.highest_incident_district || "N/A"}
          </div>
          <div style={{ fontSize: 11, color: "#64748b", marginTop: 2 }}>
            {overview?.highest_incident_district_count ?? 0} reported incidents
          </div>
        </div>

        <div className="card" style={{ padding: 16, borderRadius: 8, border: "1px solid #cbd5e1", background: "#ffffff" }}>
          <div style={{ fontSize: 11, fontWeight: 700, color: "#64748b", textTransform: "uppercase" }}>
            5. Change vs Previous Period
          </div>
          <div
            className="tabular-nums"
            style={{
              fontSize: 24,
              fontWeight: 800,
              color: (overview?.period_change_pct || 0) > 0 ? "#b91c1c" : "#15803d",
              marginTop: 4,
            }}
          >
            {loading
              ? "—"
              : overview?.period_change_pct !== null && overview?.period_change_pct !== undefined
              ? `${overview.period_change_pct > 0 ? "+" : ""}${overview.period_change_pct}%`
              : "N/A"}
          </div>
          <div style={{ fontSize: 11, color: "#64748b", marginTop: 2 }}>
            {overview?.period_change_label || ""}
          </div>
        </div>
      </div>

      {/* ── Filters Panel ───────────────────────────────────────────────── */}
      <CrimeFilters
        filters={filters}
        filterOptions={filterOptions}
        onChange={setFilters}
        onReset={() => setFilters(INITIAL_FILTERS)}
      />

      {/* ── Sub-Navigation Bar ──────────────────────────────────────────── */}
      <div
        style={{
          display: "flex",
          gap: 6,
          overflowX: "auto",
          background: "#ffffff",
          border: "1px solid #cbd5e1",
          borderRadius: 8,
          padding: "6px",
        }}
      >
        {SUB_TABS.map(({ id, label, icon: Icon }) => {
          const active = activeSubTab === id;
          return (
            <button
              key={id}
              type="button"
              onClick={() => setActiveSubTab(id)}
              style={{
                display: "inline-flex",
                alignItems: "center",
                gap: 6,
                padding: "9px 14px",
                borderRadius: 6,
                border: "none",
                background: active ? "#0b2545" : "transparent",
                color: active ? "#ffffff" : "#334155",
                fontSize: 12.5,
                fontWeight: active ? 700 : 600,
                cursor: "pointer",
                whiteSpace: "nowrap",
              }}
            >
              <Icon size={14} color={active ? "#fbbf24" : "#64748b"} />
              <span>{label}</span>
            </button>
          );
        })}
      </div>

      {/* ── Error Banner ────────────────────────────────────────────────── */}
      {error && (
        <div style={{ padding: "12px 16px", background: "#fef2f2", border: "1px solid #fecaca", borderRadius: 6, color: "#b91c1c", fontSize: 13 }}>
          {error}
        </div>
      )}

      {/* ── Loading Spinner ─────────────────────────────────────────────── */}
      {loading && (
        <div className="card" style={{ padding: 28, textAlign: "center", background: "#ffffff", borderRadius: 8, border: "1px solid #cbd5e1" }}>
          <Loader2 size={26} color="#0b2545" style={{ animation: "spin 1s linear infinite", margin: "0 auto 8px" }} />
          <div style={{ fontSize: 13, fontWeight: 600, color: "#0b2545" }}>
            Computing DBSCAN clusters, KDE density surface &amp; temporal statistics...
          </div>
        </div>
      )}

      {/* ── Empty State Handler (Requirement 12 & 14) ───────────────────── */}
      {!loading && totalIncidents === 0 && activeSubTab !== "data" && (
        <div className="card" style={{ padding: 36, textAlign: "center", background: "#ffffff", borderRadius: 8, border: "1px solid #cbd5e1" }}>
          <Database size={30} color="#64748b" style={{ margin: "0 auto 10px" }} />
          <div style={{ fontSize: 16, fontWeight: 800, color: "#0b2545" }}>
            No Historical Incident Records Match Current Criteria
          </div>
          <p style={{ fontSize: 13, color: "#64748b", maxWidth: 480, margin: "6px auto 16px" }}>
            Adjust your geographical/date filters, submit an incident via Sentinel AI, import a historical CSV dataset, or restore the documented Indian demonstration dataset.
          </p>
          <div style={{ display: "flex", justifyContent: "center", gap: 10, flexWrap: "wrap" }}>
            <button type="button" className="btn btn-primary-sm" onClick={() => setActiveSubTab("data")} style={{ background: "#0b2545" }}>
              <UploadCloud size={14} />
              <span>Import CSV Dataset</span>
            </button>
            <button type="button" className="btn btn-secondary-sm" onClick={handleRestoreDemo}>
              <RefreshCw size={14} />
              <span>Restore Demo Dataset</span>
            </button>
          </div>
        </div>
      )}

      {/* ── SUB-TAB 1: Interactive Map & Hotspots ───────────────────────── */}
      {!loading && totalIncidents > 0 && activeSubTab === "map" && (
        <div style={{ display: "flex", flexDirection: "column", gap: 18 }}>
          <CrimeHeatmap
            heatmapPoints={heatmap?.points || []}
            clusters={hotspots?.clusters || []}
            incidents={incidentsRes?.items || []}
            selectedLocationId={selectedLocationId}
            onSelectCluster={(locId) => {
              handleSelectClusterFromMap(locId);
            }}
          />

          <HotspotDetails
            hotspots={hotspots}
            selectedLocationId={selectedLocationId}
            onSelectCluster={(locId) => {
              setSelectedLocationId(locId);
            }}
          />

          {selectedLocationId && (
            <LocationDetailsPanel
              selectedLocationId={selectedLocationId}
              clusters={hotspots?.clusters || []}
              filters={filters}
            />
          )}
        </div>
      )}

      {/* ── SUB-TAB 2: Dedicated Location Intelligence & Comparison ───────── */}
      {!loading && totalIncidents > 0 && activeSubTab === "location" && (
        <div style={{ display: "flex", flexDirection: "column", gap: 18 }}>
          <HotspotDetails
            hotspots={hotspots}
            selectedLocationId={selectedLocationId}
            onSelectCluster={setSelectedLocationId}
          />
          <LocationDetailsPanel
            selectedLocationId={selectedLocationId}
            clusters={hotspots?.clusters || []}
            filters={filters}
          />
        </div>
      )}

      {/* ── SUB-TAB 3: Category & Temporal Patterns ─────────────────────── */}
      {!loading && totalIncidents > 0 && activeSubTab === "patterns" && (
        <div style={{ display: "flex", flexDirection: "column", gap: 18 }}>
          <CrimeCategoryChart
            categories={categoriesRes?.categories || []}
            totalIncidents={categoriesRes?.total_incidents || 0}
            topDistricts={overview?.top_districts || []}
            monthlyData={temporalRes?.monthly || []}
            clusters={hotspots?.clusters || []}
            onSelectCategory={(cat) => setFilters((f) => ({ ...f, category: cat }))}
          />
          <TemporalCrimeHeatmap temporal={temporalRes} />
        </div>
      )}

      {/* ── SUB-TAB 4: Emerging Trends & Isolation Forest Anomalies ─────── */}
      {!loading && totalIncidents > 0 && activeSubTab === "trends" && (
        <CrimeTrendChart trends={trendsRes} />
      )}

      {/* ── SUB-TAB 5: Dataset Management & CSV Upload ──────────────────── */}
      {activeSubTab === "data" && (
        <div style={{ display: "flex", flexDirection: "column", gap: 18 }}>
          {/* Source Breakdown & Demo Toggle */}
          <div className="card" style={{ padding: 18, borderRadius: 8, border: "1px solid #cbd5e1", background: "#ffffff" }}>
            <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", flexWrap: "wrap", gap: 12, borderBottom: "1px solid #e2e8f0", paddingBottom: 10, marginBottom: 14 }}>
              <div>
                <div style={{ fontSize: 14, fontWeight: 800, color: "#0b2545" }}>
                  Active Data Sources &amp; Demonstration Mode Controls
                </div>
                <div style={{ fontSize: 12, color: "#64748b" }}>
                  Keep verified Sentinel AI records and imported CSV records strictly separated from demonstration datasets.
                </div>
              </div>
              <div style={{ display: "flex", gap: 8, flexWrap: "wrap" }}>
                <button type="button" className="btn btn-secondary-sm" onClick={handleRestoreDemo} disabled={csvLoading}>
                  <RefreshCw size={13} />
                  <span>Restore Demo Dataset</span>
                </button>
                <button type="button" className="btn btn-secondary-sm" onClick={handleClearDemo} disabled={csvLoading} style={{ color: "#b91c1c", borderColor: "#fecaca" }}>
                  <Trash2 size={13} />
                  <span>Clear Demo Data</span>
                </button>
              </div>
            </div>

            <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(180px, 1fr))", gap: 12 }}>
              <div style={{ padding: 12, background: "#f0fdf4", border: "1px solid #bbf7d0", borderRadius: 6 }}>
                <div style={{ fontSize: 11, fontWeight: 700, color: "#166534", textTransform: "uppercase" }}>Sentinel AI Records</div>
                <div className="tabular-nums" style={{ fontSize: 22, fontWeight: 800, color: "#15803d" }}>
                  {filterOptions?.source_counts?.sentinel_record ?? 0}
                </div>
              </div>
              <div style={{ padding: 12, background: "#eff6ff", border: "1px solid #bfdbfe", borderRadius: 6 }}>
                <div style={{ fontSize: 11, fontWeight: 700, color: "#1e40af", textTransform: "uppercase" }}>Imported CSV Records</div>
                <div className="tabular-nums" style={{ fontSize: 22, fontWeight: 800, color: "#0b2545" }}>
                  {filterOptions?.source_counts?.imported_csv ?? 0}
                </div>
              </div>
              <div style={{ padding: 12, background: "#fffbeb", border: "1px solid #fde68a", borderRadius: 6 }}>
                <div style={{ fontSize: 11, fontWeight: 700, color: "#92400e", textTransform: "uppercase" }}>Demonstration Records</div>
                <div className="tabular-nums" style={{ fontSize: 22, fontWeight: 800, color: "#b45309" }}>
                  {filterOptions?.source_counts?.demonstration ?? 0}
                </div>
              </div>
            </div>
          </div>

          {/* CSV Upload & Validation Pipeline Card */}
          <div className="card" style={{ padding: 18, borderRadius: 8, border: "1px solid #cbd5e1", background: "#ffffff" }}>
            <div style={{ fontSize: 14, fontWeight: 800, color: "#0b2545", marginBottom: 4 }}>
              Import Historical Crime Dataset (CSV Validation &amp; Preview)
            </div>
            <div style={{ fontSize: 12.5, color: "#475569", marginBottom: 14 }}>
              Supports columns: <code>crime_type</code>/<code>category</code>, <code>date</code>, <code>time</code>, <code>latitude</code>, <code>longitude</code>, <code>state</code>, <code>district</code>, <code>city</code>. Existing Sentinel AI records are never overwritten.
            </div>

            <input
              ref={csvInputRef}
              type="file"
              accept=".csv"
              hidden
              onChange={(e) => {
                handleCSVPreview(e.target.files?.[0]);
                e.target.value = "";
              }}
            />

            <button
              type="button"
              className="btn btn-primary"
              disabled={csvLoading}
              onClick={() => csvInputRef.current?.click()}
              style={{ background: "#0b2545" }}
            >
              {csvLoading ? (
                <Loader2 size={16} style={{ animation: "spin 1s linear infinite" }} />
              ) : (
                <UploadCloud size={16} color="#fbbf24" />
              )}
              <span>{csvLoading ? "Validating CSV..." : "Select CSV File to Validate & Preview"}</span>
            </button>

            {csvMessage && (
              <div style={{ marginTop: 12, padding: "10px 14px", background: "#f0fdf4", border: "1px solid #bbf7d0", borderRadius: 6, color: "#166534", fontSize: 13, display: "flex", alignItems: "center", gap: 8 }}>
                <CheckCircle2 size={15} />
                <span>{csvMessage}</span>
              </div>
            )}

            {csvError && (
              <div style={{ marginTop: 12, padding: "10px 14px", background: "#fef2f2", border: "1px solid #fecaca", borderRadius: 6, color: "#b91c1c", fontSize: 13 }}>
                {csvError}
              </div>
            )}

            {/* Preview Table */}
            {csvPreview && (
              <div style={{ marginTop: 16, padding: 14, background: "#f8fafc", border: "1px solid #cbd5e1", borderRadius: 8 }}>
                <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", flexWrap: "wrap", gap: 10, marginBottom: 10 }}>
                  <div style={{ fontSize: 13, fontWeight: 800, color: "#0b2545" }}>
                    Validation Preview: {csvPreview.filename} ({csvPreview.total_rows} rows)
                  </div>
                  <div style={{ display: "flex", gap: 8, flexWrap: "wrap" }}>
                    <span className="chip chip-green">Valid: {csvPreview.valid_count}</span>
                    <span className="chip chip-amber">Duplicates: {csvPreview.duplicate_count}</span>
                    <span className="chip chip-red">Invalid: {csvPreview.invalid_count}</span>
                  </div>
                </div>

                {csvPreview.errors?.length > 0 && (
                  <div style={{ marginBottom: 10, padding: 10, background: "#fef2f2", border: "1px solid #fecaca", borderRadius: 6, fontSize: 11.5, color: "#991b1b" }}>
                    <strong>Validation Issues:</strong> {csvPreview.errors.slice(0, 5).join(" | ")}
                  </div>
                )}

                <div style={{ overflowX: "auto", maxHeight: 240 }}>
                  <table className="data-table" style={{ background: "#ffffff", fontSize: 11.5 }}>
                    <thead>
                      <tr>
                        <th>#</th>
                        <th>Normalized Category</th>
                        <th>Date &amp; Time</th>
                        <th>Coordinates</th>
                        <th>City / State</th>
                        <th>Status</th>
                      </tr>
                    </thead>
                    <tbody>
                      {csvPreview.preview_rows.slice(0, 15).map((r) => (
                        <tr key={r.row_number}>
                          <td>{r.row_number}</td>
                          <td style={{ fontWeight: 700 }}>{r.crime_category}</td>
                          <td>{r.incident_date} {r.incident_time}</td>
                          <td className="tabular-nums">{r.latitude}, {r.longitude}</td>
                          <td>{r.city}, {r.state}</td>
                          <td>
                            <span className={`chip ${r.status === "valid" ? "chip-green" : r.status === "duplicate" ? "chip-amber" : "chip-red"}`} style={{ height: 20, fontSize: 10 }}>
                              {r.status}
                            </span>
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>

                <div style={{ display: "flex", justifyContent: "flex-end", gap: 10, marginTop: 12 }}>
                  <button type="button" className="btn btn-secondary-sm" onClick={() => setCsvPreview(null)}>
                    Cancel
                  </button>
                  <button
                    type="button"
                    className="btn btn-primary-sm"
                    disabled={csvPreview.valid_count === 0 || csvLoading}
                    onClick={handleCSVCommit}
                    style={{ background: "#0b2545" }}
                  >
                    <CheckCircle2 size={14} />
                    <span>Confirm &amp; Import {csvPreview.valid_count} Valid Row(s)</span>
                  </button>
                </div>
              </div>
            )}
          </div>
        </div>
      )}
    </div>
  );
}

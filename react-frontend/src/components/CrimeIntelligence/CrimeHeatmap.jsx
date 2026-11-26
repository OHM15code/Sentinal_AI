import { useEffect, useRef, useState } from "react";
import L from "leaflet";
import "leaflet/dist/leaflet.css";
import "leaflet.heat";
import { Layers, Maximize2, MapPin } from "lucide-react";

const INDIA_ZOOM_PRESETS = [
  { label: "All India", center: [22.5, 79.0], zoom: 5 },
  { label: "Delhi NCR", center: [28.6139, 77.209], zoom: 11 },
  { label: "Mumbai", center: [19.076, 72.8777], zoom: 11 },
  { label: "Bengaluru", center: [12.9716, 77.5946], zoom: 11 },
  { label: "Chennai", center: [13.0827, 80.2707], zoom: 12 },
  { label: "Hyderabad", center: [17.4156, 78.4347], zoom: 12 },
  { label: "Kolkata", center: [22.56, 88.39], zoom: 12 },
  { label: "Pune", center: [18.5204, 73.8567], zoom: 12 },
  { label: "Jaipur", center: [26.9124, 75.7873], zoom: 12 },
  { label: "Lucknow", center: [26.8467, 80.9462], zoom: 12 },
];

const TIER_COLORS = {
  "High concentration": "#b91c1c",
  "Moderate concentration": "#d97706",
  "Low concentration": "#0284c7",
};

function escapeHtml(str) {
  return String(str || "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
}

export default function CrimeHeatmap({
  heatmapPoints = [],
  clusters = [],
  incidents = [],
  selectedLocationId,
  onSelectCluster,
}) {
  const mapContainerRef = useRef(null);
  const mapInstanceRef = useRef(null);
  const heatLayerRef = useRef(null);
  const clusterLayerRef = useRef(null);
  const markerLayerRef = useRef(null);

  const [showHeatmap, setShowHeatmap] = useState(true);
  const [showClusters, setShowClusters] = useState(true);
  const [showMarkers, setShowMarkers] = useState(true);

  // Initialize Leaflet map once
  useEffect(() => {
    if (!mapContainerRef.current || mapInstanceRef.current) return;

    const map = L.map(mapContainerRef.current, {
      center: [22.5, 79.0],
      zoom: 5,
      minZoom: 4,
      maxZoom: 18,
    });

    L.tileLayer("https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png", {
      attribution: "&copy; OpenStreetMap contributors",
      maxZoom: 18,
    }).addTo(map);

    clusterLayerRef.current = L.layerGroup().addTo(map);
    markerLayerRef.current = L.layerGroup().addTo(map);
    mapInstanceRef.current = map;

    return () => {
      map.remove();
      mapInstanceRef.current = null;
    };
  }, []);

  // Update KDE heatmap layer
  useEffect(() => {
    const map = mapInstanceRef.current;
    if (!map) return;

    if (heatLayerRef.current) {
      map.removeLayer(heatLayerRef.current);
      heatLayerRef.current = null;
    }

    if (showHeatmap && heatmapPoints.length > 0 && typeof L.heatLayer === "function") {
      const heatArr = heatmapPoints.map((pt) => [
        pt.latitude,
        pt.longitude,
        Math.max(0.2, Math.min(1.0, pt.intensity || 0.5)),
      ]);
      heatLayerRef.current = L.heatLayer(heatArr, {
        radius: 26,
        blur: 18,
        maxZoom: 14,
        gradient: {
          0.2: "#3b82f6",
          0.45: "#10b981",
          0.7: "#f59e0b",
          0.95: "#dc2626",
        },
      }).addTo(map);
    }
  }, [heatmapPoints, showHeatmap]);

  // Update DBSCAN cluster boundaries & markers
  useEffect(() => {
    const map = mapInstanceRef.current;
    const layer = clusterLayerRef.current;
    if (!map || !layer) return;

    layer.clearLayers();
    if (!showClusters) return;

    clusters.forEach((c) => {
      const color = TIER_COLORS[c.concentration_level] || "#0b2545";
      const isSelected = selectedLocationId === c.location_id;

      // Geographic boundary circle representing cluster radius
      const circle = L.circle([c.centroid_lat, c.centroid_lon], {
        radius: Math.max(400, (c.radius_km || 1.0) * 1000),
        color: isSelected ? "#0b2545" : color,
        weight: isSelected ? 3 : 2,
        dashArray: isSelected ? undefined : "5, 5",
        fillColor: color,
        fillOpacity: isSelected ? 0.25 : 0.14,
      });

      const topCat = c.top_categories?.[0]?.category || "N/A";
      circle.bindPopup(
        `<div style="font-family:Inter,sans-serif;min-width:200px">
          <div style="font-size:11px;font-weight:700;color:${color};text-transform:uppercase">${escapeHtml(c.concentration_level)}</div>
          <div style="font-size:14px;font-weight:800;color:#0b2545;margin:2px 0">${escapeHtml(c.location_name)}</div>
          <div style="font-size:12px;color:#475569">${escapeHtml(c.district)}, ${escapeHtml(c.state)}</div>
          <hr style="margin:6px 0;border:none;border-top:1px solid #e2e8f0"/>
          <div style="font-size:12px"><b>Reported Incidents:</b> ${c.incident_count}</div>
          <div style="font-size:12px"><b>Density:</b> ${c.density_per_sq_km} / sq.km</div>
          <div style="font-size:12px"><b>Top Category:</b> ${escapeHtml(topCat)}</div>
        </div>`
      );
      circle.on("click", () => {
        if (onSelectCluster) onSelectCluster(c.location_id);
      });
      circle.addTo(layer);

      // Representative cluster badge marker
      const badgeMarker = L.circleMarker([c.centroid_lat, c.centroid_lon], {
        radius: isSelected ? 12 : 9,
        color: "#ffffff",
        weight: 2,
        fillColor: color,
        fillOpacity: 0.95,
      });
      badgeMarker.bindTooltip(
        `${escapeHtml(c.location_name)}: ${c.incident_count} incidents (${escapeHtml(c.concentration_level)})`,
        { direction: "top" }
      );
      badgeMarker.on("click", () => {
        if (onSelectCluster) onSelectCluster(c.location_id);
        map.setView([c.centroid_lat, c.centroid_lon], Math.max(map.getZoom(), 12), { animate: true });
      });
      badgeMarker.addTo(layer);
    });
  }, [clusters, showClusters, selectedLocationId, onSelectCluster]);

  // Update individual incident markers
  useEffect(() => {
    const layer = markerLayerRef.current;
    if (!layer) return;

    layer.clearLayers();
    if (!showMarkers) return;

    incidents.slice(0, 350).forEach((inc) => {
      const sevColor =
        inc.severity === "High" ? "#b91c1c" : inc.severity === "Moderate" ? "#d97706" : "#0284c7";
      const marker = L.circleMarker([inc.latitude, inc.longitude], {
        radius: 4.5,
        color: "#ffffff",
        weight: 1,
        fillColor: sevColor,
        fillOpacity: 0.85,
      });
      marker.bindPopup(
        `<div style="font-family:Inter,sans-serif;min-width:190px">
          <div style="font-size:11px;font-weight:700;color:${sevColor}">${escapeHtml(inc.severity)} Severity</div>
          <div style="font-size:13px;font-weight:800;color:#0b2545">${escapeHtml(inc.crime_category)}</div>
          <div style="font-size:12px;color:#334155;margin-top:3px"><b>Date:</b> ${escapeHtml(inc.incident_date)} (${escapeHtml(inc.incident_time)})</div>
          <div style="font-size:12px;color:#334155"><b>Area:</b> ${escapeHtml(inc.locality)}, ${escapeHtml(inc.city)}</div>
          <div style="font-size:11px;color:#64748b;margin-top:3px">Source: ${escapeHtml(inc.data_source)}</div>
        </div>`
      );
      marker.addTo(layer);
    });
  }, [incidents, showMarkers]);

  // Focus selected cluster smoothly when chosen from list
  useEffect(() => {
    const map = mapInstanceRef.current;
    if (!map || !selectedLocationId) return;
    const found = clusters.find((c) => c.location_id === selectedLocationId);
    if (found) {
      map.setView([found.centroid_lat, found.centroid_lon], Math.max(map.getZoom(), 12), {
        animate: true,
      });
    }
  }, [selectedLocationId, clusters]);

  const handleFitData = () => {
    const map = mapInstanceRef.current;
    if (!map) return;
    const pts = incidents.length > 0 ? incidents : heatmapPoints;
    if (!pts.length) {
      map.setView([22.5, 79.0], 5);
      return;
    }
    const bounds = L.latLngBounds(pts.map((p) => [p.latitude, p.longitude]));
    map.fitBounds(bounds, { padding: [35, 35], maxZoom: 13 });
  };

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
      {/* Map Controls & Zoom Presets Bar */}
      <div
        style={{
          padding: "12px 16px",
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
          <MapPin size={16} color="#0b2545" />
          <span style={{ fontSize: 13, fontWeight: 800, color: "#0b2545" }}>
            Interactive India Geospatial Crime Heatmap (OpenStreetMap)
          </span>
        </div>

        {/* Layer Toggles */}
        <div style={{ display: "flex", alignItems: "center", gap: 10, flexWrap: "wrap", fontSize: 12 }}>
          <span style={{ display: "inline-flex", alignItems: "center", gap: 4, fontWeight: 700, color: "#475569" }}>
            <Layers size={13} /> Layers:
          </span>
          <label style={{ display: "inline-flex", alignItems: "center", gap: 4, cursor: "pointer" }}>
            <input type="checkbox" checked={showHeatmap} onChange={(e) => setShowHeatmap(e.target.checked)} />
            <span>KDE Heatmap</span>
          </label>
          <label style={{ display: "inline-flex", alignItems: "center", gap: 4, cursor: "pointer" }}>
            <input type="checkbox" checked={showClusters} onChange={(e) => setShowClusters(e.target.checked)} />
            <span>Hotspots ({clusters.length})</span>
          </label>
          <label style={{ display: "inline-flex", alignItems: "center", gap: 4, cursor: "pointer" }}>
            <input type="checkbox" checked={showMarkers} onChange={(e) => setShowMarkers(e.target.checked)} />
            <span>Incidents ({incidents.length})</span>
          </label>
          <button
            type="button"
            className="btn btn-secondary-sm"
            onClick={handleFitData}
            style={{ height: 28, padding: "0 10px", fontSize: 11 }}
          >
            <Maximize2 size={12} />
            <span>Fit Filtered Data</span>
          </button>
        </div>
      </div>

      {/* Quick State / City Zoom Ribbon */}
      <div
        style={{
          padding: "8px 16px",
          background: "#f1f5f9",
          borderBottom: "1px solid #e2e8f0",
          display: "flex",
          alignItems: "center",
          gap: 6,
          overflowX: "auto",
        }}
      >
        <span style={{ fontSize: 11, fontWeight: 700, color: "#475569", whiteSpace: "nowrap" }}>
          Zoom to Region:
        </span>
        {INDIA_ZOOM_PRESETS.map((z) => (
          <button
            key={z.label}
            type="button"
            onClick={() => mapInstanceRef.current?.setView(z.center, z.zoom, { animate: true })}
            style={{
              padding: "3px 9px",
              borderRadius: 14,
              border: "1px solid #cbd5e1",
              background: "#ffffff",
              fontSize: 11,
              fontWeight: 600,
              color: "#0b2545",
              cursor: "pointer",
              whiteSpace: "nowrap",
            }}
          >
            {z.label}
          </button>
        ))}
      </div>

      {/* Leaflet Canvas */}
      <div style={{ position: "relative" }}>
        <div ref={mapContainerRef} style={{ height: 470, width: "100%", zIndex: 1 }} />

        {/* Map Intensity & Concentration Legend */}
        <div
          style={{
            position: "absolute",
            bottom: 14,
            left: 14,
            zIndex: 500,
            background: "rgba(255, 255, 255, 0.94)",
            border: "1px solid #cbd5e1",
            borderRadius: 8,
            padding: "10px 12px",
            boxShadow: "0 2px 8px rgba(0,0,0,0.12)",
            fontSize: 11,
            maxWidth: 230,
          }}
        >
          <div style={{ fontWeight: 800, color: "#0b2545", marginBottom: 6 }}>
            Intensity &amp; Hotspot Legend
          </div>
          <div style={{ display: "flex", alignItems: "center", gap: 6, marginBottom: 6 }}>
            <span style={{ color: "#475569" }}>Low</span>
            <div
              style={{
                flex: 1,
                height: 8,
                borderRadius: 4,
                background: "linear-gradient(90deg, #3b82f6 0%, #10b981 35%, #f59e0b 70%, #dc2626 100%)",
              }}
            />
            <span style={{ color: "#475569" }}>High</span>
          </div>
          <div style={{ display: "flex", flexDirection: "column", gap: 3 }}>
            <div style={{ display: "flex", alignItems: "center", gap: 6 }}>
              <span style={{ width: 10, height: 10, borderRadius: "50%", background: "#b91c1c", display: "inline-block" }} />
              <span>High concentration hotspot</span>
            </div>
            <div style={{ display: "flex", alignItems: "center", gap: 6 }}>
              <span style={{ width: 10, height: 10, borderRadius: "50%", background: "#d97706", display: "inline-block" }} />
              <span>Moderate concentration</span>
            </div>
            <div style={{ display: "flex", alignItems: "center", gap: 6 }}>
              <span style={{ width: 10, height: 10, borderRadius: "50%", background: "#0284c7", display: "inline-block" }} />
              <span>Low concentration</span>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}

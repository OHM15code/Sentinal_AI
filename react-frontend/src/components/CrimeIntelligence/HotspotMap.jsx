import CrimeHeatmap from "./CrimeHeatmap";

/**
 * HotspotMap exposes the interactive Leaflet map focused on DBSCAN cluster exploration
 * alongside the KDE heatmap surface.
 */
export default function HotspotMap(props) {
  return <CrimeHeatmap {...props} />;
}

"""
hotspot_detection_service.py

AI Geospatial Hotspot & Density Detection Engine.
Implements:
1. DBSCAN clustering using Haversine metric on earth radians (configurable eps_km & min_samples).
2. Optional HDBSCAN clustering for multi-density regions when sufficient records exist.
3. Kernel Density Estimation (KDE) using Haversine Gaussian kernel for continuous crime density.
4. Statistically derived concentration classifications ("High concentration", "Moderate concentration",
   "Low concentration") using percentile & standard-deviation thresholds.
5. Version-keyed in-memory caching to avoid redundant DBSCAN/KDE recalculation on identical filter queries.
"""

import math
from collections import Counter, defaultdict
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Tuple

import numpy as np
from sklearn.cluster import DBSCAN
from sklearn.neighbors import KernelDensity

try:
    from sklearn.cluster import HDBSCAN
    _HAS_HDBSCAN = True
except ImportError:
    _HAS_HDBSCAN = False

from .crime_analytics_service import get_data_version
from .geospatial_service import haversine_km
from .models import HeatmapPoint, HeatmapResponse, HotspotCluster, HotspotsResponse

EARTH_RADIUS_KM = 6371.0088

# Cache keyed by tuple(cache_key) -> computed response
_HOTSPOT_CACHE: Dict[tuple, HotspotsResponse] = {}
_HEATMAP_CACHE: Dict[tuple, HeatmapResponse] = {}


def _filter_signature(filters: dict) -> tuple:
    return (
        get_data_version(),
        filters.get("category") or "",
        filters.get("state") or "",
        filters.get("district") or "",
        filters.get("city") or "",
        filters.get("start_date") or "",
        filters.get("end_date") or "",
        filters.get("time_of_day") or "",
        filters.get("severity") or "",
        filters.get("data_mode") or "all",
    )


def _format_peak_hours(hours: List[int]) -> List[str]:
    if not hours:
        return []
    buckets = Counter()
    for h in hours:
        if 6 <= h <= 11:
            buckets["Morning (06:00–11:59)"] += 1
        elif 12 <= h <= 16:
            buckets["Afternoon (12:00–16:59)"] += 1
        elif 17 <= h <= 20:
            buckets["Evening (17:00–20:59)"] += 1
        else:
            buckets["Night (21:00–05:59)"] += 1
    return [f"{lbl} ({cnt})" for lbl, cnt in buckets.most_common(2)]


def _compute_recent_change(dates: List[str]) -> Optional[float]:
    if not dates:
        return None
    try:
        parsed = [datetime.strptime(d, "%Y-%m-%d") for d in dates]
        max_dt = max(parsed)
        cur_start = max_dt - timedelta(days=29)
        prev_start = max_dt - timedelta(days=59)
        cur_cnt = sum(1 for d in parsed if d >= cur_start)
        prev_cnt = sum(1 for d in parsed if prev_start <= d < cur_start)
        if prev_cnt == 0:
            return None
        return round(((cur_cnt - prev_cnt) * 100.0) / prev_cnt, 1)
    except Exception:
        return None


def detect_hotspots(
    records: List[dict],
    filters: Optional[dict] = None,
    eps_km: float = 3.0,
    min_samples: int = 3,
    algorithm: str = "dbscan",
) -> HotspotsResponse:
    """
    Execute DBSCAN (or optional HDBSCAN) spatial clustering on reported incidents
    to identify statistical hotspot concentrations and isolated noise points.
    """
    filters = filters or {}
    algo_norm = "hdbscan" if (algorithm or "").lower() == "hdbscan" and _HAS_HDBSCAN else "dbscan"
    cache_key = ("hotspots",) + _filter_signature(filters) + (round(eps_km, 2), int(min_samples), algo_norm)

    if cache_key in _HOTSPOT_CACHE:
        return _HOTSPOT_CACHE[cache_key]

    has_demo = any(r.get("data_source") == "demonstration" for r in records)
    total = len(records)

    if total == 0:
        resp = HotspotsResponse(
            algorithm=algo_norm.upper(),
            eps_km=eps_km,
            min_samples=min_samples,
            total_incidents_analyzed=0,
            clustered_incidents=0,
            isolated_noise_count=0,
            total_clusters=0,
            threshold_explanation="No records available under current filters to compute statistical clusters.",
            has_demo_data=False,
            clusters=[],
        )
        return resp

    coords_rad = np.radians([[r["latitude"], r["longitude"]] for r in records])

    if algo_norm == "hdbscan" and total >= max(min_samples + 2, 10):
        clusterer = HDBSCAN(
            min_cluster_size=max(2, min_samples),
            metric="haversine",
        )
        labels = clusterer.fit_predict(coords_rad)
    else:
        algo_norm = "dbscan"
        eps_rad = eps_km / EARTH_RADIUS_KM
        clusterer = DBSCAN(
            eps=eps_rad,
            min_samples=max(2, min_samples),
            metric="haversine",
            algorithm="ball_tree",
        )
        labels = clusterer.fit_predict(coords_rad)

    grouped: Dict[int, List[dict]] = defaultdict(list)
    noise_count = 0
    for rec, lbl in zip(records, labels):
        lbl_int = int(lbl)
        if lbl_int == -1:
            noise_count += 1
        else:
            grouped[lbl_int].append(rec)

    if not grouped:
        resp = HotspotsResponse(
            algorithm=algo_norm.upper(),
            eps_km=eps_km,
            min_samples=min_samples,
            total_incidents_analyzed=total,
            clustered_incidents=0,
            isolated_noise_count=noise_count,
            total_clusters=0,
            threshold_explanation=(
                f"No dense clusters met min_samples={min_samples} within {eps_km} km radius; "
                f"all {noise_count} incidents were classified as isolated noise."
            ),
            has_demo_data=has_demo,
            clusters=[],
        )
        _HOTSPOT_CACHE[cache_key] = resp
        return resp

    # Compute cluster metrics first so we can derive statistical percentile thresholds
    raw_clusters = []
    counts_arr = []
    for lbl_int, grp in grouped.items():
        c_lat = float(np.mean([g["latitude"] for g in grp]))
        c_lon = float(np.mean([g["longitude"] for g in grp]))
        dists = [haversine_km(c_lat, c_lon, g["latitude"], g["longitude"]) for g in grp]
        radius_km = max(0.35, round(max(dists) if dists else 0.5, 2))
        area_sq_km = math.pi * (radius_km ** 2)
        density = round(len(grp) / max(area_sq_km, 0.25), 2)
        counts_arr.append(len(grp))
        raw_clusters.append((lbl_int, grp, c_lat, c_lon, radius_km, density))

    arr_np = np.array(counts_arr, dtype=float)
    q75 = float(np.percentile(arr_np, 75)) if len(arr_np) >= 2 else float(arr_np[0])
    q35 = float(np.percentile(arr_np, 35)) if len(arr_np) >= 2 else float(arr_np[0]) * 0.5
    mean_c = float(np.mean(arr_np))
    std_c = float(np.std(arr_np))
    high_thresh = max(q75, mean_c + 0.35 * std_c) if len(arr_np) >= 3 else q75

    clusters_out: List[HotspotCluster] = []
    for lbl_int, grp, c_lat, c_lon, radius_km, density in raw_clusters:
        cnt = len(grp)
        if cnt >= high_thresh and cnt >= max(min_samples + 2, 5):
            tier = "High concentration"
        elif cnt >= q35 and cnt >= min_samples:
            tier = "Moderate concentration"
        else:
            tier = "Low concentration"

        loc_counter = Counter(g.get("locality") or g.get("city") or "Area" for g in grp)
        city_counter = Counter(g.get("city") or "Unknown" for g in grp)
        dist_counter = Counter(g.get("district") or "Unknown" for g in grp)
        state_counter = Counter(g.get("state") or "Unknown" for g in grp)
        cat_counter = Counter(g.get("crime_category") or "OTHER OFFENSE" for g in grp)
        sources = sorted({g.get("data_source", "unknown") for g in grp})

        top_loc = loc_counter.most_common(1)[0][0]
        top_city = city_counter.most_common(1)[0][0]
        top_dist = dist_counter.most_common(1)[0][0]
        top_state = state_counter.most_common(1)[0][0]
        loc_display = f"{top_loc}, {top_city}" if top_loc.lower() != top_city.lower() else top_city

        top_cats = [
            {"category": cat, "count": c_cnt, "share_pct": round(c_cnt * 100.0 / cnt, 1)}
            for cat, c_cnt in cat_counter.most_common(4)
        ]

        dates = sorted({g["incident_date"] for g in grp})
        hours = [g["hour"] for g in grp]
        loc_id = f"cluster-{lbl_int}-{abs(hash((round(c_lat, 3), round(c_lon, 3)))) % 10000}"

        clusters_out.append(
            HotspotCluster(
                location_id=loc_id,
                cluster_label=lbl_int,
                location_name=loc_display,
                state=top_state,
                district=top_dist,
                city=top_city,
                centroid_lat=round(c_lat, 5),
                centroid_lon=round(c_lon, 5),
                radius_km=radius_km,
                incident_count=cnt,
                density_per_sq_km=density,
                concentration_level=tier,
                top_categories=top_cats,
                peak_hours=_format_peak_hours(hours),
                recent_change_pct=_compute_recent_change([g["incident_date"] for g in grp]),
                sample_dates=dates[-5:],
                data_sources=sources,
            )
        )

    clusters_out.sort(key=lambda c: c.incident_count, reverse=True)

    thresh_desc = (
        f"Statistical Hotspot Classification ({algo_norm.upper()}, eps={eps_km} km, min_samples={min_samples}): "
        f"High concentration >= {high_thresh:.1f} incidents (75th percentile / mean+0.35σ={mean_c:.1f}+{0.35*std_c:.1f}); "
        f"Moderate concentration >= {q35:.1f} incidents (35th percentile); Low concentration < {q35:.1f} incidents. "
        f"Labels represent statistical reported incident concentration, not inherent area danger."
    )

    resp = HotspotsResponse(
        algorithm=algo_norm.upper(),
        eps_km=eps_km,
        min_samples=min_samples,
        total_incidents_analyzed=total,
        clustered_incidents=total - noise_count,
        isolated_noise_count=noise_count,
        total_clusters=len(clusters_out),
        threshold_explanation=thresh_desc,
        has_demo_data=has_demo,
        clusters=clusters_out,
    )

    if len(_HOTSPOT_CACHE) > 32:
        _HOTSPOT_CACHE.clear()
    _HOTSPOT_CACHE[cache_key] = resp
    return resp


def compute_kde_heatmap(
    records: List[dict],
    filters: Optional[dict] = None,
    bandwidth_km: float = 3.5,
) -> HeatmapResponse:
    """
    Compute Kernel Density Estimation (KDE) surface using Haversine Gaussian kernel
    to generate normalized continuous crime density intensities (0.0 to 1.0).
    """
    filters = filters or {}
    cache_key = ("heatmap",) + _filter_signature(filters) + (round(bandwidth_km, 2),)
    if cache_key in _HEATMAP_CACHE:
        return _HEATMAP_CACHE[cache_key]

    has_demo = any(r.get("data_source") == "demonstration" for r in records)
    total = len(records)

    if total == 0:
        return HeatmapResponse(
            bandwidth_km=bandwidth_km,
            total_points=0,
            max_raw_density=0.0,
            has_demo_data=False,
            points=[],
        )

    coords_rad = np.radians([[r["latitude"], r["longitude"]] for r in records])
    bw_rad = max(0.2, bandwidth_km) / EARTH_RADIUS_KM

    kde = KernelDensity(bandwidth=bw_rad, metric="haversine", kernel="gaussian")
    kde.fit(coords_rad)
    log_densities = kde.score_samples(coords_rad)
    raw_densities = np.exp(log_densities)

    max_d = float(np.max(raw_densities)) if len(raw_densities) else 1.0
    min_d = float(np.min(raw_densities)) if len(raw_densities) else 0.0
    span = max(max_d - min_d, 1e-12)

    points: List[HeatmapPoint] = []
    for rec, dens in zip(records, raw_densities):
        norm_intensity = round(0.15 + 0.85 * ((float(dens) - min_d) / span), 4) if total > 1 else 0.75
        points.append(
            HeatmapPoint(
                latitude=rec["latitude"],
                longitude=rec["longitude"],
                intensity=norm_intensity,
                crime_category=rec["crime_category"],
                incident_date=rec["incident_date"],
                city=rec["city"],
                district=rec["district"],
                state=rec["state"],
            )
        )

    resp = HeatmapResponse(
        bandwidth_km=bandwidth_km,
        total_points=total,
        max_raw_density=round(max_d, 4),
        has_demo_data=has_demo,
        points=points,
    )
    if len(_HEATMAP_CACHE) > 32:
        _HEATMAP_CACHE.clear()
    _HEATMAP_CACHE[cache_key] = resp
    return resp

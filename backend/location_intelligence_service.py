"""
location_intelligence_service.py

Location-level drill-down intelligence and AI-generated statistical explanations.
Strictly feeds computed backend statistics to Sentinel AI's existing LLM service
and forbids any fabricated numbers or unsupported claims.
"""

from collections import Counter
from datetime import datetime, timedelta
from typing import List, Optional

from .geospatial_service import haversine_km
from .legal_service import HF_MODEL_NAME, _call_cloud_legal_engine, _call_hf_qwen_model
from .models import (
    HotspotCluster,
    HotspotsResponse,
    IncidentRecordPublic,
    LocationAIAnalysisResponse,
    LocationIntelligenceResponse,
)


def get_location_intelligence(
    location_id: str,
    records: List[dict],
    hotspots_resp: HotspotsResponse,
) -> Optional[LocationIntelligenceResponse]:
    """
    Build verified location statistics for a selected hotspot cluster or named locality/city.
    """
    target_cluster: Optional[HotspotCluster] = next(
        (c for c in hotspots_resp.clusters if c.location_id == location_id),
        None,
    )

    if target_cluster is not None:
        c_lat = target_cluster.centroid_lat
        c_lon = target_cluster.centroid_lon
        search_radius = max(target_cluster.radius_km + 0.25, hotspots_resp.eps_km)
        local_records = [
            r
            for r in records
            if haversine_km(c_lat, c_lon, r["latitude"], r["longitude"]) <= search_radius
        ]
        if not local_records:
            local_records = [r for r in records if r["city"].lower() == target_cluster.city.lower()]
        loc_name = target_cluster.location_name
        state = target_cluster.state
        district = target_cluster.district
        city = target_cluster.city
        conc_level = target_cluster.concentration_level
        density = target_cluster.density_per_sq_km
    else:
        # Support direct city / locality lookup as fallback
        q = location_id.strip().lower()
        local_records = [
            r
            for r in records
            if q in (r.get("city") or "").lower()
            or q in (r.get("locality") or "").lower()
            or q in (r.get("district") or "").lower()
        ]
        if not local_records:
            return None
        loc_name = local_records[0].get("locality") or local_records[0]["city"]
        state = local_records[0]["state"]
        district = local_records[0]["district"]
        city = local_records[0]["city"]
        c_lat = round(sum(r["latitude"] for r in local_records) / len(local_records), 5)
        c_lon = round(sum(r["longitude"] for r in local_records) / len(local_records), 5)
        conc_level = "Moderate concentration" if len(local_records) >= 5 else "Low concentration"
        density = round(len(local_records) / max(3.14 * (hotspots_resp.eps_km ** 2), 1.0), 2)

    cnt = len(local_records)
    cat_counts = Counter(r["crime_category"] for r in local_records)
    most_freq = cat_counts.most_common(1)[0][0] if cat_counts else "N/A"
    cat_breakdown = [
        {"category": cat, "count": c_cnt, "share_pct": round(c_cnt * 100.0 / max(cnt, 1), 1)}
        for cat, c_cnt in cat_counts.most_common()
    ]

    ym_counts = Counter(r["incident_date"][:7] for r in local_records)
    monthly_dist = [{"month": ym, "count": ym_counts[ym]} for ym in sorted(ym_counts.keys())]

    # 30-day comparison anchored to dataset reference date
    all_dates = []
    for r in records:
        try:
            all_dates.append(datetime.strptime(r["incident_date"], "%Y-%m-%d"))
        except Exception:
            pass
    ref_max = max(all_dates) if all_dates else datetime.now()
    cur_start = ref_max - timedelta(days=29)
    prev_start = ref_max - timedelta(days=59)

    r30 = 0
    p30 = 0
    for r in local_records:
        try:
            dt = datetime.strptime(r["incident_date"], "%Y-%m-%d")
            if dt >= cur_start:
                r30 += 1
            elif prev_start <= dt < cur_start:
                p30 += 1
        except Exception:
            continue

    recent_pct = None
    if p30 > 0:
        recent_pct = round(((r30 - p30) * 100.0) / p30, 1)
    elif r30 > 0:
        recent_pct = 100.0

    # Peak time buckets
    buckets = Counter()
    for r in local_records:
        h = r["hour"]
        if 6 <= h <= 11:
            buckets["Morning (06:00–11:59)"] += 1
        elif 12 <= h <= 16:
            buckets["Afternoon (12:00–16:59)"] += 1
        elif 17 <= h <= 20:
            buckets["Evening (17:00–20:59)"] += 1
        else:
            buckets["Night (21:00–05:59)"] += 1
    peak_periods = [f"{k} ({v} incidents)" for k, v in buckets.most_common(3)]

    nearby = [IncidentRecordPublic(**r) for r in local_records[:15]]
    sources = sorted({r.get("data_source", "unknown") for r in local_records})

    return LocationIntelligenceResponse(
        location_id=location_id,
        location_name=loc_name,
        state=state,
        district=district,
        city=city,
        centroid_lat=c_lat,
        centroid_lon=c_lon,
        incident_count=cnt,
        concentration_level=conc_level,
        density_per_sq_km=density,
        most_frequent_category=most_freq,
        category_breakdown=cat_breakdown,
        historical_monthly_distribution=monthly_dist,
        recent_30d_count=r30,
        previous_30d_count=p30,
        recent_change_pct=recent_pct,
        peak_time_periods=peak_periods,
        nearby_incidents=nearby,
        data_sources=sources,
    )


def _compute_data_limitations(loc: LocationIntelligenceResponse) -> List[str]:
    limitations = [
        "Figures reflect reported incidents present in the selected dataset and do not capture unreported occurrences.",
        "Cluster labels represent statistical incident concentration rather than inherent neighbourhood safety.",
    ]
    if "demonstration" in loc.data_sources:
        limitations.append(
            "DEMO DATA NOTICE: This location includes records from Sentinel AI's illustrative demonstration dataset."
        )
    if loc.incident_count < 10:
        limitations.append(
            f"Small sample size ({loc.incident_count} incidents) limits statistical significance of period-over-period percentages."
        )
    return limitations


async def analyze_location_with_ai(
    loc: LocationIntelligenceResponse,
    hotspots_resp: HotspotsResponse,
) -> LocationAIAnalysisResponse:
    """
    Generate a structured analytical explanation grounded STRICTLY in computed backend statistics.
    """
    limitations = _compute_data_limitations(loc)
    trend_dir = (
        "increasing"
        if (loc.recent_change_pct is not None and loc.recent_change_pct >= 15.0)
        else "decreasing"
        if (loc.recent_change_pct is not None and loc.recent_change_pct <= -15.0)
        else "relatively stable"
    )

    verified_stats = {
        "location_name": loc.location_name,
        "district": loc.district,
        "state": loc.state,
        "incident_count": loc.incident_count,
        "concentration_level": loc.concentration_level,
        "density_per_sq_km": loc.density_per_sq_km,
        "algorithm": hotspots_resp.algorithm,
        "eps_km": hotspots_resp.eps_km,
        "min_samples": hotspots_resp.min_samples,
        "most_frequent_category": loc.most_frequent_category,
        "top_categories": loc.category_breakdown[:4],
        "recent_30d_count": loc.recent_30d_count,
        "previous_30d_count": loc.previous_30d_count,
        "recent_change_pct": loc.recent_change_pct,
        "trend_direction": trend_dir,
        "peak_time_periods": loc.peak_time_periods,
        "data_sources": loc.data_sources,
    }

    cats_str = ", ".join(
        f"{c['category']} ({c['count']} / {c['share_pct']}%)"
        for c in loc.category_breakdown[:4]
    )

    system_prompt = (
        f"You are Sentinel AI's Geospatial Crime Intelligence Analyst ({HF_MODEL_NAME}). "
        "Your role is to explain calculated spatial clustering and trend statistics neutrally and accurately.\n\n"
        "STRICT FACTUAL RULES:\n"
        "1. Use ONLY the exact statistics provided below. NEVER invent numbers, dates, case names, or external facts.\n"
        "2. Explain clearly:\n"
        "   - Why this area was classified as a statistical hotspot (referencing the algorithm, radius, and density).\n"
        "   - Which crime categories contribute most to the reported concentration.\n"
        "   - Whether reported concentration is increasing, decreasing, or stable.\n"
        "   - Key data limitations (explicitly mentioning demonstration data if present, reporting bias, and sample size).\n"
        "3. Use neutral statistical terminology ('reported incident concentration', 'statistical hotspot'). Never claim crime will definitely occur or label residents/individuals."
    )

    prompt = (
        f"Analyze the following verified location statistics:\n"
        f"- Location: {loc.location_name}, District {loc.district}, {loc.state}\n"
        f"- Clustering Method: {hotspots_resp.algorithm} (radius={hotspots_resp.eps_km} km, min_samples={hotspots_resp.min_samples})\n"
        f"- Concentration Classification: {loc.concentration_level}\n"
        f"- Reported Incidents in Cluster: {loc.incident_count} ({loc.density_per_sq_km} incidents/sq.km)\n"
        f"- Primary Categories: {cats_str}\n"
        f"- Recent 30 Days vs Previous 30 Days: {loc.recent_30d_count} vs {loc.previous_30d_count} (change: {loc.recent_change_pct}% -> {trend_dir})\n"
        f"- Peak Reporting Windows: {', '.join(loc.peak_time_periods) or 'Distributed across day'}\n"
        f"- Data Sources Present: {', '.join(loc.data_sources)}\n"
        f"- Limitations: {' | '.join(limitations)}\n\n"
        f"Produce a concise, structured Markdown analysis with 4 clear subheadings."
    )

    ai_text = await _call_hf_qwen_model(prompt, system_prompt=system_prompt, max_new_tokens=650)
    if not ai_text:
        ai_text = await _call_cloud_legal_engine(prompt, system_prompt=system_prompt, max_output_tokens=650)

    if not ai_text:
        change_txt = f"{loc.recent_change_pct:+.1f}%" if loc.recent_change_pct is not None else "N/A"
        ai_text = f"""### Statistical Hotspot Assessment: {loc.location_name}

#### 1. Why Identified as a Statistical Hotspot
Using **{hotspots_resp.algorithm}** spatial clustering (`eps = {hotspots_resp.eps_km} km`, `min_samples = {hotspots_resp.min_samples}`), **{loc.incident_count}** geographically proximate reported incidents grouped within this zone, yielding a density of **{loc.density_per_sq_km} incidents/sq.km** and a classification of **{loc.concentration_level}**.

#### 2. Key Contributing Categories
The concentration is primarily driven by **{loc.most_frequent_category}**. Breakdown of top categories: {cats_str or 'N/A'}. Peak reporting activity occurs during: {', '.join(loc.peak_time_periods) or 'all hours'}.

#### 3. Recent Trajectory
Comparing the latest 30-day window (**{loc.recent_30d_count}** incidents) against the prior 30-day window (**{loc.previous_30d_count}** incidents) shows a **{change_txt}** shift, indicating a **{trend_dir}** historical trend.

#### 4. Data Scope & Limitations
{chr(10).join(f'- {lim}' for lim in limitations)}"""

    return LocationAIAnalysisResponse(
        location_id=loc.location_id,
        location_name=loc.location_name,
        explanation_markdown=ai_text,
        verified_statistics=verified_stats,
        data_limitations=limitations,
        model_used=HF_MODEL_NAME,
    )

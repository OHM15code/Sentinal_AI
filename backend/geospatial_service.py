"""
geospatial_service.py

Geospatial validation, distance computations, cached OpenStreetMap Nominatim
geocoding (constrained to India), and geographical crime pattern aggregation.
Never assigns random coordinates to real incidents.
"""

import math
import sqlite3
from collections import Counter, defaultdict
from datetime import datetime
from typing import Dict, List, Optional, Tuple

import httpx

# Geographical bounding box covering mainland India & island territories
INDIA_LAT_MIN = 6.0
INDIA_LAT_MAX = 37.6
INDIA_LON_MIN = 68.0
INDIA_LON_MAX = 97.6

# Documented Indian City/State administrative centroids (used only when geocoding exact street fails
# and flagged explicitly with precision='city_centroid', never random jitter)
INDIAN_CITY_CENTROIDS: Dict[str, Tuple[float, float, str]] = {
    "new delhi": (28.6139, 77.2090, "Delhi"),
    "delhi": (28.6139, 77.2090, "Delhi"),
    "mumbai": (19.0760, 72.8777, "Maharashtra"),
    "pune": (18.5204, 73.8567, "Maharashtra"),
    "nagpur": (21.1458, 79.0882, "Maharashtra"),
    "bengaluru": (12.9716, 77.5946, "Karnataka"),
    "bangalore": (12.9716, 77.5946, "Karnataka"),
    "mysuru": (12.2958, 76.6394, "Karnataka"),
    "chennai": (13.0827, 80.2707, "Tamil Nadu"),
    "coimbatore": (11.0168, 76.9558, "Tamil Nadu"),
    "hyderabad": (17.3850, 78.4867, "Telangana"),
    "kolkata": (22.5726, 88.3639, "West Bengal"),
    "jaipur": (26.9124, 75.7873, "Rajasthan"),
    "lucknow": (26.8467, 80.9462, "Uttar Pradesh"),
    "kanpur": (26.4499, 80.3319, "Uttar Pradesh"),
    "noida": (28.5355, 77.3910, "Uttar Pradesh"),
    "gurugram": (28.4595, 77.0266, "Haryana"),
    "ahmedabad": (23.0225, 72.5714, "Gujarat"),
    "surat": (21.1702, 72.8311, "Gujarat"),
    "bhopal": (23.2599, 77.4126, "Madhya Pradesh"),
    "indore": (22.7196, 75.8577, "Madhya Pradesh"),
    "patna": (25.5941, 85.1376, "Bihar"),
    "chandigarh": (30.7333, 76.7794, "Chandigarh"),
    "kochi": (9.9312, 76.2673, "Kerala"),
    "thiruvananthapuram": (8.5241, 76.9366, "Kerala"),
    "guwahati": (26.1445, 91.7362, "Assam"),
    "bhubaneswar": (20.2961, 85.8245, "Odisha"),
}


def is_valid_coordinate(lat: float, lon: float, require_india: bool = False) -> bool:
    """Validate finite geographic bounds and optional India bounding box."""
    if lat is None or lon is None:
        return False
    if math.isnan(lat) or math.isnan(lon):
        return False
    if not (-90.0 <= lat <= 90.0 and -180.0 <= lon <= 180.0):
        return False
    if lat == 0.0 and lon == 0.0:
        return False
    if require_india:
        return INDIA_LAT_MIN <= lat <= INDIA_LAT_MAX and INDIA_LON_MIN <= lon <= INDIA_LON_MAX
    return True


def haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Great-circle distance between two points in kilometres."""
    r = 6371.0
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlambda = math.radians(lon2 - lon1)
    a = math.sin(dphi / 2) ** 2 + math.cos(phi1) * math.cos(phi2) * math.sin(dlambda / 2) ** 2
    return 2.0 * r * math.atan2(math.sqrt(a), math.sqrt(1.0 - a))


def geocode_address_india(
    db_path: str,
    city: str = "",
    district: str = "",
    state: str = "",
    locality: str = "",
    allow_remote_lookup: bool = True,
) -> Optional[dict]:
    """
    Resolve an Indian address/city to validated coordinates using:
      1. SQLite geocode_cache
      2. Known Indian city centroid table
      3. OpenStreetMap Nominatim (countrycodes=in) with strict validation
    Returns dict {latitude, longitude, precision} or None if unresolvable.
    Never generates random coordinates.
    """
    parts = [p.strip() for p in [locality, city, district, state] if p and p.strip()]
    if not parts:
        return None
    cache_key = " | ".join(parts).lower()

    # 1. Check SQLite cache
    try:
        with sqlite3.connect(db_path) as conn:
            row = conn.execute(
                "SELECT latitude, longitude, precision FROM geocode_cache WHERE query_key = ?",
                (cache_key,),
            ).fetchone()
            if row and is_valid_coordinate(row[0], row[1], require_india=True):
                return {"latitude": float(row[0]), "longitude": float(row[1]), "precision": row[2]}
    except Exception:
        pass

    # 2. Check known Indian city centroids when city matches directly and no finer locality was passed
    city_norm = (city or district or "").strip().lower()
    if city_norm in INDIAN_CITY_CENTROIDS and not locality.strip():
        lat, lon, _ = INDIAN_CITY_CENTROIDS[city_norm]
        _save_geocode_cache(db_path, cache_key, lat, lon, "city_centroid")
        return {"latitude": lat, "longitude": lon, "precision": "city_centroid"}

    # 3. Remote OpenStreetMap Nominatim geocoding (when permitted)
    if allow_remote_lookup:
        query_str = ", ".join(parts + ["India"])
        try:
            headers = {"User-Agent": "SentinelAI-CrimeIntelligence/1.0"}
            with httpx.Client(timeout=4.0) as client:
                resp = client.get(
                    "https://nominatim.openstreetmap.org/search",
                    params={"q": query_str, "format": "json", "countrycodes": "in", "limit": 1},
                    headers=headers,
                )
                if resp.status_code == 200:
                    results = resp.json()
                    if results:
                        lat = float(results[0]["lat"])
                        lon = float(results[0]["lon"])
                        if is_valid_coordinate(lat, lon, require_india=True):
                            _save_geocode_cache(db_path, cache_key, lat, lon, "nominatim")
                            return {"latitude": lat, "longitude": lon, "precision": "nominatim"}
        except Exception:
            pass

    # 4. City centroid fallback ONLY if city is explicitly recognized (never random)
    if city_norm in INDIAN_CITY_CENTROIDS:
        lat, lon, _ = INDIAN_CITY_CENTROIDS[city_norm]
        _save_geocode_cache(db_path, cache_key, lat, lon, "city_centroid")
        return {"latitude": lat, "longitude": lon, "precision": "city_centroid"}

    return None


def _save_geocode_cache(db_path: str, query_key: str, lat: float, lon: float, precision: str) -> None:
    try:
        with sqlite3.connect(db_path) as conn:
            conn.execute(
                """
                INSERT OR REPLACE INTO geocode_cache (query_key, latitude, longitude, precision, cached_at)
                VALUES (?, ?, ?, ?, ?)
                """,
                (query_key, lat, lon, precision, datetime.utcnow().isoformat()),
            )
            conn.commit()
    except Exception:
        pass


def compute_geographical_patterns(records: List[dict]) -> dict:
    """Compute top districts, top cities, recurring localities, and category variation by location."""
    if not records:
        return {
            "top_districts": [],
            "top_cities": [],
            "recurring_areas": [],
            "location_variation": [],
        }

    district_counts: Counter = Counter()
    district_states: Dict[str, str] = {}
    city_counts: Counter = Counter()
    city_states: Dict[str, str] = {}
    area_counts: Counter = Counter()
    area_meta: Dict[str, dict] = {}
    city_cats: Dict[str, Counter] = defaultdict(Counter)

    for r in records:
        dist = r.get("district") or "Unknown"
        st = r.get("state") or "Unknown"
        city = r.get("city") or "Unknown"
        loc = r.get("locality") or city
        cat = r.get("crime_category") or "OTHER OFFENSE"

        district_counts[(dist, st)] += 1
        district_states[dist] = st

        city_counts[(city, st)] += 1
        city_states[city] = st
        city_cats[city][cat] += 1

        area_key = f"{loc}, {city}"
        area_counts[area_key] += 1
        if area_key not in area_meta:
            area_meta[area_key] = {"locality": loc, "city": city, "district": dist, "state": st, "cats": Counter()}
        area_meta[area_key]["cats"][cat] += 1

    top_districts = [
        {"district": d, "state": s, "count": cnt}
        for (d, s), cnt in district_counts.most_common(10)
    ]

    top_cities = [
        {"city": c, "state": s, "count": cnt}
        for (c, s), cnt in city_counts.most_common(10)
    ]

    recurring_areas = [
        {
            "area": area_key,
            "locality": area_meta[area_key]["locality"],
            "city": area_meta[area_key]["city"],
            "district": area_meta[area_key]["district"],
            "state": area_meta[area_key]["state"],
            "count": cnt,
            "top_category": area_meta[area_key]["cats"].most_common(1)[0][0],
        }
        for area_key, cnt in area_counts.most_common(10)
        if cnt >= 2
    ]

    location_variation = []
    for (city, state), total in city_counts.most_common(8):
        top_cats = [
            {"category": cat, "count": c_cnt, "share_pct": round(c_cnt * 100.0 / total, 1)}
            for cat, c_cnt in city_cats[city].most_common(4)
        ]
        location_variation.append({
            "city": city,
            "state": state,
            "total_incidents": total,
            "top_categories": top_cats,
        })

    return {
        "top_districts": top_districts,
        "top_cities": top_cities,
        "recurring_areas": recurring_areas,
        "location_variation": location_variation,
    }

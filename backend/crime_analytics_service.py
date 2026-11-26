"""
crime_analytics_service.py

Core data management, SQLite incident persistence, CSV validation & import pipeline,
category normalization (aligned to Sentinel AI's 29 classifier classes),
multi-filter queries, and overview / category / temporal analytics.
"""

import csv
import hashlib
import io
import math
import os
import sqlite3
import threading
import uuid
from collections import Counter, defaultdict
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional, Tuple

from .classifier import _CLASS_NAMES
from .config import PROJECT_ROOT
from .geospatial_service import (
    compute_geographical_patterns,
    geocode_address_india,
    is_valid_coordinate,
)
from .models import (
    CSVImportCommitResponse,
    CSVPreviewResponse,
    CSVPreviewRow,
    CategoryDistItem,
    CategoryDistributionResponse,
    IncidentRecordPublic,
    PaginatedIncidentsResponse,
    RecordIncidentRequest,
    TemporalAnalysisResponse,
)

DB_PATH = str(PROJECT_ROOT / "data" / "sentinel_incidents.db")
DEMO_CSV_PATH = PROJECT_ROOT / "data" / "demo" / "india_crime_demo.csv"
MAX_CSV_BYTES = 10 * 1024 * 1024  # 10 MB

_LOCK = threading.RLock()
_DATA_VERSION = 1

# Ephemeral in-memory staged previews keyed by import_token (never persisted until user confirms)
_STAGED_IMPORTS: Dict[str, dict] = {}

CANONICAL_SET = set(_CLASS_NAMES)

# Map common aliases / Indian descriptors strictly to Sentinel AI's 29 classifier categories
CATEGORY_ALIASES: Dict[str, str] = {
    "VEHICLE THEFT": "MOTOR VEHICLE THEFT",
    "AUTO THEFT": "MOTOR VEHICLE THEFT",
    "CAR THEFT": "MOTOR VEHICLE THEFT",
    "BIKE THEFT": "MOTOR VEHICLE THEFT",
    "MOTORCYCLE THEFT": "MOTOR VEHICLE THEFT",
    "CYBERCRIME": "DECEPTIVE PRACTICE",
    "CYBER CRIME": "DECEPTIVE PRACTICE",
    "CYBER FRAUD": "DECEPTIVE PRACTICE",
    "ONLINE FRAUD": "DECEPTIVE PRACTICE",
    "UPI SCAM": "DECEPTIVE PRACTICE",
    "FRAUD": "DECEPTIVE PRACTICE",
    "CHEATING": "DECEPTIVE PRACTICE",
    "PHISHING": "DECEPTIVE PRACTICE",
    "IDENTITY THEFT": "DECEPTIVE PRACTICE",
    "DOMESTIC VIOLENCE": "BATTERY",
    "DOMESTIC ABUSE": "BATTERY",
    "DOMESTIC HARASSMENT": "BATTERY",
    "PHYSICAL ASSAULT": "ASSAULT",
    "HURT": "BATTERY",
    "GRIEVOUS HURT": "BATTERY",
    "HOUSE BURGLARY": "BURGLARY",
    "HOUSE BREAKING": "BURGLARY",
    "SNATCHING": "ROBBERY",
    "CHAIN SNATCHING": "ROBBERY",
    "VANDALISM": "CRIMINAL DAMAGE",
    "MISCHIEF": "CRIMINAL DAMAGE",
    "DRUG OFFENCE": "NARCOTICS",
    "NDPS": "NARCOTICS",
    "HARASSMENT": "STALKING",
    "CYBER STALKING": "STALKING",
    "SEXUAL HARASSMENT": "SEX OFFENSE",
    "TRESPASS": "CRIMINAL TRESPASS",
    "THREAT": "INTIMIDATION",
    "CRIMINAL INTIMIDATION": "INTIMIDATION",
    "MURDER": "HOMICIDE",
}

HIGH_SEVERITY_CATS = {
    "HOMICIDE",
    "KIDNAPPING",
    "ROBBERY",
    "CRIM SEXUAL ASSAULT",
    "HUMAN TRAFFICKING",
    "ARSON",
    "ASSAULT",
    "BATTERY",
    "BURGLARY",
    "WEAPONS VIOLATION",
}
LOW_SEVERITY_CATS = {
    "CRIMINAL TRESPASS",
    "CRIMINAL DAMAGE",
    "PUBLIC PEACE VIOLATION",
    "GAMBLING",
    "LIQUOR LAW VIOLATION",
    "NON-CRIMINAL",
    "PUBLIC INDECENCY",
    "OBSCENITY",
}


def get_data_version() -> int:
    return _DATA_VERSION


def bump_data_version() -> int:
    global _DATA_VERSION
    with _LOCK:
        _DATA_VERSION += 1
        return _DATA_VERSION


def normalize_category(raw_cat: str) -> str:
    """Normalize arbitrary crime label onto one of Sentinel AI's 29 canonical classes."""
    if not raw_cat:
        return "OTHER OFFENSE"
    cleaned = str(raw_cat).strip().upper()
    if cleaned in CANONICAL_SET:
        return cleaned
    if cleaned in CATEGORY_ALIASES:
        return CATEGORY_ALIASES[cleaned]
    for alias, target in CATEGORY_ALIASES.items():
        if alias in cleaned:
            return target
    for canon in _CLASS_NAMES:
        if canon in cleaned or cleaned in canon:
            return canon
    return "OTHER OFFENSE"


def derive_severity(category: str) -> str:
    if category in HIGH_SEVERITY_CATS:
        return "High"
    if category in LOW_SEVERITY_CATS:
        return "Low"
    return "Moderate"


def sanitize_csv_text(val: str, max_len: int = 240) -> str:
    """Prevent CSV formula injection (=, +, -, @) and strip control chars."""
    s = str(val or "").strip()
    if s and s[0] in ("=", "+", "-", "@", "\t", "\r"):
        s = s.lstrip("=+-@\t\r ")
    return s[:max_len]


def _compute_record_hash(
    category: str, date_str: str, time_str: str, lat: float, lon: float, city: str
) -> str:
    raw = f"{category}|{date_str}|{time_str}|{round(lat, 5)}|{round(lon, 5)}|{city.lower().strip()}"
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def _parse_date_and_time(date_raw: str, time_raw: str = "12:00") -> Tuple[Optional[str], str, int, str, int]:
    """Validate and normalize date/time to (YYYY-MM-DD, HH:MM, month, day_of_week, hour)."""
    date_formats = ("%Y-%m-%d", "%d-%m-%Y", "%d/%m/%Y", "%Y/%m/%d", "%m/%d/%Y")
    parsed_dt = None
    for fmt in date_formats:
        try:
            parsed_dt = datetime.strptime(str(date_raw).strip(), fmt)
            break
        except ValueError:
            continue
    if parsed_dt is None:
        return None, "12:00", 1, "Monday", 12

    hour, minute = 12, 0
    t_str = str(time_raw or "12:00").strip()
    if ":" in t_str:
        parts = t_str.split(":")
        try:
            hour = max(0, min(23, int(parts[0])))
            minute = max(0, min(59, int(parts[1][:2])))
        except ValueError:
            hour, minute = 12, 0
    elif t_str.isdigit():
        hour = max(0, min(23, int(t_str)))

    return (
        parsed_dt.strftime("%Y-%m-%d"),
        f"{hour:02d}:{minute:02d}",
        parsed_dt.month,
        parsed_dt.strftime("%A"),
        hour,
    )


def ensure_db_initialized(seed_demo_if_first_run: bool = True) -> None:
    """Create SQLite schema and load documented demonstration dataset on first initialization."""
    os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
    with _LOCK:
        with sqlite3.connect(DB_PATH) as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS incidents (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    record_hash TEXT UNIQUE NOT NULL,
                    crime_category TEXT NOT NULL,
                    incident_date TEXT NOT NULL,
                    incident_time TEXT NOT NULL,
                    month INTEGER NOT NULL,
                    day_of_week TEXT NOT NULL,
                    hour INTEGER NOT NULL,
                    latitude REAL NOT NULL,
                    longitude REAL NOT NULL,
                    state TEXT NOT NULL,
                    district TEXT NOT NULL,
                    city TEXT NOT NULL,
                    locality TEXT NOT NULL,
                    severity TEXT NOT NULL,
                    domestic INTEGER NOT NULL DEFAULT 0,
                    description_summary TEXT NOT NULL DEFAULT '',
                    data_source TEXT NOT NULL DEFAULT 'sentinel_record',
                    created_at TEXT NOT NULL
                )
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS geocode_cache (
                    query_key TEXT PRIMARY KEY,
                    latitude REAL NOT NULL,
                    longitude REAL NOT NULL,
                    precision TEXT NOT NULL,
                    cached_at TEXT NOT NULL
                )
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS meta (
                    key TEXT PRIMARY KEY,
                    value TEXT NOT NULL
                )
                """
            )
            conn.execute("CREATE INDEX IF NOT EXISTS idx_inc_date ON incidents(incident_date)")
            conn.execute("CREATE INDEX IF NOT EXISTS idx_inc_cat ON incidents(crime_category)")
            conn.execute("CREATE INDEX IF NOT EXISTS idx_inc_state ON incidents(state)")
            conn.execute("CREATE INDEX IF NOT EXISTS idx_inc_source ON incidents(data_source)")
            conn.commit()

            if seed_demo_if_first_run:
                seeded = conn.execute("SELECT value FROM meta WHERE key = 'demo_seeded'").fetchone()
                if not seeded and DEMO_CSV_PATH.exists():
                    _load_demo_csv_into_conn(conn)
                    conn.execute(
                        "INSERT OR REPLACE INTO meta (key, value) VALUES ('demo_seeded', 'true')"
                    )
                    conn.commit()


def _load_demo_csv_into_conn(conn: sqlite3.Connection) -> int:
    if not DEMO_CSV_PATH.exists():
        return 0
    inserted = 0
    now_iso = datetime.utcnow().isoformat()
    with DEMO_CSV_PATH.open("r", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for row in reader:
            cat = normalize_category(row.get("crime_category", ""))
            dt_str, tm_str, mon, dow, hr = _parse_date_and_time(
                row.get("incident_date", ""), row.get("incident_time", "12:00")
            )
            if not dt_str:
                continue
            lat = float(row["latitude"])
            lon = float(row["longitude"])
            city = sanitize_csv_text(row.get("city", "Unknown"), 80)
            rhash = _compute_record_hash(cat, dt_str, tm_str, lat, lon, city)
            try:
                conn.execute(
                    """
                    INSERT OR IGNORE INTO incidents (
                        record_hash, crime_category, incident_date, incident_time,
                        month, day_of_week, hour, latitude, longitude,
                        state, district, city, locality, severity, domestic,
                        description_summary, data_source, created_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        rhash,
                        cat,
                        dt_str,
                        tm_str,
                        mon,
                        dow,
                        hr,
                        lat,
                        lon,
                        sanitize_csv_text(row.get("state", "Unknown"), 80),
                        sanitize_csv_text(row.get("district", "Unknown"), 80),
                        city,
                        sanitize_csv_text(row.get("locality", city), 120),
                        row.get("severity") or derive_severity(cat),
                        int(row.get("domestic", 0)),
                        sanitize_csv_text(row.get("description", ""), 240),
                        "demonstration",
                        now_iso,
                    ),
                )
                inserted += 1
            except sqlite3.Error:
                continue
    return inserted


def clear_demonstration_data() -> int:
    """Allow users to remove demonstration records when switching to real verified data or testing empty state."""
    ensure_db_initialized()
    with _LOCK:
        with sqlite3.connect(DB_PATH) as conn:
            cur = conn.execute("DELETE FROM incidents WHERE data_source = 'demonstration'")
            conn.commit()
            bump_data_version()
            return cur.rowcount


def restore_demonstration_data() -> int:
    """Re-seed documented demonstration data if user wants to restore demo mode."""
    ensure_db_initialized(seed_demo_if_first_run=False)
    with _LOCK:
        with sqlite3.connect(DB_PATH) as conn:
            inserted = _load_demo_csv_into_conn(conn)
            conn.commit()
            bump_data_version()
            return inserted


def record_sentinel_incident(req: RecordIncidentRequest) -> dict:
    """Persist a sanitized Sentinel AI incident record (no complainant PII)."""
    ensure_db_initialized()
    cat = normalize_category(req.crime_category)

    now = datetime.now()
    dt_str = req.incident_date or now.strftime("%Y-%m-%d")
    tm_str = req.incident_time or (f"{req.hour:02d}:00" if req.hour is not None else now.strftime("%H:%M"))
    norm_dt, norm_tm, mon, dow, hr = _parse_date_and_time(dt_str, tm_str)
    if not norm_dt:
        norm_dt = now.strftime("%Y-%m-%d")
    if req.month is not None:
        mon = req.month
    if req.day_of_week:
        dow = req.day_of_week
    if req.hour is not None:
        hr = req.hour

    lat, lon = req.latitude, req.longitude
    if lat is None or lon is None or not is_valid_coordinate(lat, lon):
        geo = geocode_address_india(
            DB_PATH,
            city=req.city or "",
            district=req.district or "",
            state=req.state or "",
            locality=req.locality or "",
            allow_remote_lookup=False,
        )
        if not geo:
            raise ValueError("Valid latitude/longitude or resolvable Indian city/address is required.")
        lat, lon = geo["latitude"], geo["longitude"]

    state = sanitize_csv_text(req.state or "Unknown", 80)
    district = sanitize_csv_text(req.district or "Unknown", 80)
    city = sanitize_csv_text(req.city or "Unknown", 80)
    locality = sanitize_csv_text(req.locality or city, 120)
    desc = sanitize_csv_text(req.description_summary or f"Classified as {cat}", 240)
    source = req.data_source if req.data_source in {"sentinel_record", "imported_csv", "demonstration"} else "sentinel_record"
    rhash = _compute_record_hash(cat, norm_dt, norm_tm, lat, lon, city)

    with _LOCK:
        with sqlite3.connect(DB_PATH) as conn:
            conn.execute(
                """
                INSERT OR IGNORE INTO incidents (
                    record_hash, crime_category, incident_date, incident_time,
                    month, day_of_week, hour, latitude, longitude,
                    state, district, city, locality, severity, domestic,
                    description_summary, data_source, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    rhash,
                    cat,
                    norm_dt,
                    norm_tm,
                    mon,
                    dow,
                    hr,
                    float(lat),
                    float(lon),
                    state,
                    district,
                    city,
                    locality,
                    derive_severity(cat),
                    1 if req.domestic else 0,
                    desc,
                    source,
                    datetime.utcnow().isoformat(),
                ),
            )
            conn.commit()
            bump_data_version()
    return {"status": "recorded", "crime_category": cat, "data_source": source}


def query_filtered_incidents(
    category: Optional[str] = None,
    state: Optional[str] = None,
    district: Optional[str] = None,
    city: Optional[str] = None,
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
    time_of_day: Optional[str] = None,
    severity: Optional[str] = None,
    data_mode: str = "all",
    db_path: str = DB_PATH,
) -> List[dict]:
    """Retrieve matching sanitized incident records with dynamic SQL filters."""
    if db_path == DB_PATH:
        ensure_db_initialized()

    clauses = []
    params: List = []

    if category and category.upper() != "ALL":
        clauses.append("UPPER(crime_category) = ?")
        params.append(normalize_category(category))
    if state and state.upper() != "ALL":
        clauses.append("LOWER(state) = ?")
        params.append(state.strip().lower())
    if district and district.upper() != "ALL":
        clauses.append("LOWER(district) = ?")
        params.append(district.strip().lower())
    if city and city.upper() != "ALL":
        clauses.append("LOWER(city) = ?")
        params.append(city.strip().lower())
    if start_date:
        clauses.append("incident_date >= ?")
        params.append(start_date.strip())
    if end_date:
        clauses.append("incident_date <= ?")
        params.append(end_date.strip())
    if severity and severity.upper() != "ALL":
        clauses.append("LOWER(severity) = ?")
        params.append(severity.strip().lower())

    if time_of_day:
        tod = time_of_day.strip().lower()
        if tod == "morning":
            clauses.append("hour >= 6 AND hour <= 11")
        elif tod == "afternoon":
            clauses.append("hour >= 12 AND hour <= 16")
        elif tod == "evening":
            clauses.append("hour >= 17 AND hour <= 20")
        elif tod == "night":
            clauses.append("(hour >= 21 OR hour <= 5)")

    mode = (data_mode or "all").lower()
    if mode == "real_only":
        clauses.append("data_source IN ('sentinel_record', 'imported_csv')")
    elif mode == "imported_only":
        clauses.append("data_source = 'imported_csv'")
    elif mode == "demo_only":
        clauses.append("data_source = 'demonstration'")

    where_sql = ("WHERE " + " AND ".join(clauses)) if clauses else ""
    sql = f"""
        SELECT id, crime_category, incident_date, incident_time, month, day_of_week, hour,
               latitude, longitude, state, district, city, locality, severity, domestic,
               description_summary, data_source
        FROM incidents
        {where_sql}
        ORDER BY incident_date DESC, incident_time DESC, id DESC
    """

    with sqlite3.connect(db_path) as conn:
        conn.row_factory = sqlite3.Row
        rows = conn.execute(sql, params).fetchall()
        return [
            {
                "id": r["id"],
                "crime_category": r["crime_category"],
                "incident_date": r["incident_date"],
                "incident_time": r["incident_time"],
                "month": r["month"],
                "day_of_week": r["day_of_week"],
                "hour": r["hour"],
                "latitude": r["latitude"],
                "longitude": r["longitude"],
                "state": r["state"],
                "district": r["district"],
                "city": r["city"],
                "locality": r["locality"],
                "severity": r["severity"],
                "domestic": bool(r["domestic"]),
                "description_summary": r["description_summary"],
                "data_source": r["data_source"],
            }
            for r in rows
        ]


def get_filter_options(db_path: str = DB_PATH) -> dict:
    """Return distinct states, districts, cities, categories, date range, and source counts."""
    if db_path == DB_PATH:
        ensure_db_initialized()

    with sqlite3.connect(db_path) as conn:
        states = [r[0] for r in conn.execute("SELECT DISTINCT state FROM incidents ORDER BY state").fetchall()]
        districts = [r[0] for r in conn.execute("SELECT DISTINCT district FROM incidents ORDER BY district").fetchall()]
        cities = [r[0] for r in conn.execute("SELECT DISTINCT city FROM incidents ORDER BY city").fetchall()]
        categories = [r[0] for r in conn.execute("SELECT DISTINCT crime_category FROM incidents ORDER BY crime_category").fetchall()]
        bounds = conn.execute("SELECT MIN(incident_date), MAX(incident_date), COUNT(*) FROM incidents").fetchone()
        src_rows = conn.execute("SELECT data_source, COUNT(*) FROM incidents GROUP BY data_source").fetchall()

    source_counts = {r[0]: r[1] for r in src_rows}
    return {
        "states": states,
        "districts": districts,
        "cities": cities,
        "categories": categories,
        "canonical_classifier_categories": list(_CLASS_NAMES),
        "min_date": bounds[0] if bounds else None,
        "max_date": bounds[1] if bounds else None,
        "total_records": bounds[2] if bounds else 0,
        "source_counts": source_counts,
        "has_demo_data": source_counts.get("demonstration", 0) > 0,
    }


def get_paginated_incidents(
    records: List[dict], page: int = 1, page_size: int = 25
) -> PaginatedIncidentsResponse:
    total = len(records)
    total_pages = max(1, math.ceil(total / page_size)) if total > 0 else 1
    safe_page = max(1, min(page, total_pages))
    start = (safe_page - 1) * page_size
    end = start + page_size
    items = [IncidentRecordPublic(**r) for r in records[start:end]]
    has_demo = any(r.get("data_source") == "demonstration" for r in records)
    return PaginatedIncidentsResponse(
        total=total,
        page=safe_page,
        page_size=page_size,
        total_pages=total_pages,
        has_demo_data=has_demo,
        items=items,
    )


def compute_category_distribution(records: List[dict]) -> CategoryDistributionResponse:
    total = len(records)
    has_demo = any(r.get("data_source") == "demonstration" for r in records)
    if total == 0:
        return CategoryDistributionResponse(
            total_incidents=0, has_demo_data=False, categories=[], location_variation=[]
        )

    counts = Counter(r["crime_category"] for r in records)
    items = [
        CategoryDistItem(
            category=cat,
            count=cnt,
            percentage=round(cnt * 100.0 / total, 1),
            severity=derive_severity(cat),
        )
        for cat, cnt in counts.most_common()
    ]
    geo_patterns = compute_geographical_patterns(records)
    return CategoryDistributionResponse(
        total_incidents=total,
        has_demo_data=has_demo,
        categories=items,
        location_variation=geo_patterns["location_variation"],
    )


def compute_temporal_analysis(records: List[dict]) -> TemporalAnalysisResponse:
    total = len(records)
    has_demo = any(r.get("data_source") == "demonstration" for r in records)

    days_order = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
    month_names = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]

    if total == 0:
        return TemporalAnalysisResponse(
            total_incidents=0,
            has_demo_data=False,
            hourly=[{"hour": h, "label": f"{h:02d}:00", "count": 0} for h in range(24)],
            daily=[{"day": d, "count": 0} for d in days_order],
            monthly=[],
            weekday_vs_weekend={"weekday_count": 0, "weekend_count": 0, "weekday_pct": 0.0, "weekend_pct": 0.0},
            seasonal=[],
            weekday_hour_matrix=[],
        )

    hr_counts = Counter(r["hour"] for r in records)
    day_counts = Counter(r["day_of_week"] for r in records)
    ym_counts: Counter = Counter()
    matrix_counts: Counter = Counter()
    weekday_cnt = 0
    weekend_cnt = 0
    season_counts: Counter = Counter()

    for r in records:
        ym = r["incident_date"][:7]  # YYYY-MM
        ym_counts[ym] += 1
        matrix_counts[(r["day_of_week"], r["hour"])] += 1
        if r["day_of_week"] in ("Saturday", "Sunday"):
            weekend_cnt += 1
        else:
            weekday_cnt += 1

        m = r["month"]
        if m in (12, 1, 2):
            season_counts["Winter (Dec–Feb)"] += 1
        elif m in (3, 4, 5):
            season_counts["Summer (Mar–May)"] += 1
        elif m in (6, 7, 8, 9):
            season_counts["Monsoon (Jun–Sep)"] += 1
        else:
            season_counts["Post-Monsoon (Oct–Nov)"] += 1

    hourly = [{"hour": h, "label": f"{h:02d}:00", "count": hr_counts.get(h, 0)} for h in range(24)]
    daily = [{"day": d, "count": day_counts.get(d, 0)} for d in days_order]

    monthly = []
    for ym in sorted(ym_counts.keys()):
        yr, mo = ym.split("-")
        mo_lbl = f"{month_names[int(mo)-1]} {yr}"
        monthly.append({"month_key": ym, "label": mo_lbl, "count": ym_counts[ym]})

    matrix = []
    for d_idx, d in enumerate(days_order):
        for h in range(24):
            matrix.append({"day": d, "day_index": d_idx, "hour": h, "count": matrix_counts.get((d, h), 0)})

    seasonal = [
        {"season": s, "count": season_counts.get(s, 0), "percentage": round(season_counts.get(s, 0) * 100.0 / total, 1)}
        for s in ["Winter (Dec–Feb)", "Summer (Mar–May)", "Monsoon (Jun–Sep)", "Post-Monsoon (Oct–Nov)"]
    ]

    return TemporalAnalysisResponse(
        total_incidents=total,
        has_demo_data=has_demo,
        hourly=hourly,
        daily=daily,
        monthly=monthly,
        weekday_vs_weekend={
            "weekday_count": weekday_cnt,
            "weekend_count": weekend_cnt,
            "weekday_pct": round(weekday_cnt * 100.0 / total, 1),
            "weekend_pct": round(weekend_cnt * 100.0 / total, 1),
        },
        seasonal=seasonal,
        weekday_hour_matrix=matrix,
    )


# ── CSV Validation, Preview & Non-Overwriting Import ─────────────────────────

COLUMN_MAP_ALIASES = {
    "crime_category": ["crime_category", "crime_type", "category", "primary_type", "offence", "offense"],
    "incident_date": ["incident_date", "date", "occurred_on", "reported_date"],
    "incident_time": ["incident_time", "time", "hour"],
    "latitude": ["latitude", "lat"],
    "longitude": ["longitude", "lon", "lng", "long"],
    "state": ["state", "state_ut"],
    "district": ["district"],
    "city": ["city", "town"],
    "locality": ["locality", "area", "location", "address", "landmark"],
    "description": ["description", "description_summary", "details", "narrative"],
    "domestic": ["domestic"],
}


def _resolve_csv_columns(fieldnames: List[str]) -> Dict[str, Optional[str]]:
    lower_lookup = {fn.strip().lower(): fn for fn in (fieldnames or [])}
    resolved: Dict[str, Optional[str]] = {}
    for canonical, candidates in COLUMN_MAP_ALIASES.items():
        found = None
        for cand in candidates:
            if cand in lower_lookup:
                found = lower_lookup[cand]
                break
        resolved[canonical] = found
    return resolved


def preview_csv_import(filename: str, csv_bytes: bytes, db_path: str = DB_PATH) -> CSVPreviewResponse:
    """
    Validate uploaded CSV rows (schema, dates, coordinates, categories, duplicates).
    Stages valid rows in memory behind import_token for explicit user confirmation.
    """
    if len(csv_bytes) == 0:
        raise ValueError("Uploaded CSV file is empty.")
    if len(csv_bytes) > MAX_CSV_BYTES:
        raise ValueError("CSV file exceeds the 10 MB upload limit.")

    try:
        text = csv_bytes.decode("utf-8-sig")
    except UnicodeDecodeError:
        text = csv_bytes.decode("latin-1")

    reader = csv.DictReader(io.StringIO(text))
    if not reader.fieldnames:
        raise ValueError("CSV file has no header row.")

    col_map = _resolve_csv_columns(reader.fieldnames)
    missing_core = [k for k in ("crime_category", "incident_date") if not col_map.get(k)]
    if missing_core:
        raise ValueError(
            f"Missing required column(s): {', '.join(missing_core)}. "
            "Include columns such as crime_type/category and date/incident_date."
        )

    if db_path == DB_PATH:
        ensure_db_initialized()

    with sqlite3.connect(db_path) as conn:
        existing_hashes = {r[0] for r in conn.execute("SELECT record_hash FROM incidents").fetchall()}

    seen_in_file = set()
    staged_rows: List[dict] = []
    preview_rows: List[CSVPreviewRow] = []
    errors: List[str] = []
    valid_count = 0
    dup_count = 0
    invalid_count = 0
    total_rows = 0

    for idx, row in enumerate(reader, start=1):
        total_rows += 1
        raw_cat = sanitize_csv_text(row.get(col_map["crime_category"], ""), 100)
        raw_date = sanitize_csv_text(row.get(col_map["incident_date"], ""), 40)
        raw_time = sanitize_csv_text(row.get(col_map["incident_time"], "12:00"), 20) if col_map["incident_time"] else "12:00"
        state = sanitize_csv_text(row.get(col_map["state"], "Unknown"), 80) if col_map["state"] else "Unknown"
        district = sanitize_csv_text(row.get(col_map["district"], "Unknown"), 80) if col_map["district"] else "Unknown"
        city = sanitize_csv_text(row.get(col_map["city"], "Unknown"), 80) if col_map["city"] else "Unknown"
        locality = sanitize_csv_text(row.get(col_map["locality"], city), 120) if col_map["locality"] else city
        desc = sanitize_csv_text(row.get(col_map["description"], ""), 240) if col_map["description"] else ""
        dom_raw = str(row.get(col_map["domestic"], "0") if col_map["domestic"] else "0").strip().lower()
        domestic = 1 if dom_raw in ("1", "true", "yes", "y") else 0

        norm_cat = normalize_category(raw_cat)
        norm_dt, norm_tm, mon, dow, hr = _parse_date_and_time(raw_date, raw_time)

        row_status = "valid"
        reason = None
        lat_val, lon_val = 0.0, 0.0

        if not raw_cat:
            row_status = "invalid"
            reason = "Missing crime category."
        elif not norm_dt:
            row_status = "invalid"
            reason = f"Invalid date '{raw_date}' (expected YYYY-MM-DD or DD-MM-YYYY)."
        else:
            raw_lat = row.get(col_map["latitude"], "") if col_map["latitude"] else ""
            raw_lon = row.get(col_map["longitude"], "") if col_map["longitude"] else ""
            try:
                if str(raw_lat).strip() and str(raw_lon).strip():
                    lat_val = float(str(raw_lat).strip())
                    lon_val = float(str(raw_lon).strip())
                    if not is_valid_coordinate(lat_val, lon_val, require_india=False):
                        row_status = "invalid"
                        reason = f"Out-of-bounds coordinates ({lat_val}, {lon_val})."
                else:
                    # Attempt validated cached geocoding from city/district/state (never random)
                    geo = geocode_address_india(
                        db_path, city=city, district=district, state=state, locality=locality, allow_remote_lookup=False
                    )
                    if geo:
                        lat_val, lon_val = geo["latitude"], geo["longitude"]
                    else:
                        row_status = "invalid"
                        reason = "Missing latitude/longitude and city could not be geocoded."
            except ValueError:
                row_status = "invalid"
                reason = "Non-numeric latitude/longitude."

        if row_status == "valid":
            rhash = _compute_record_hash(norm_cat, norm_dt, norm_tm, lat_val, lon_val, city)
            if rhash in existing_hashes or rhash in seen_in_file:
                row_status = "duplicate"
                reason = "Duplicate record already exists in dataset or earlier in file."
                dup_count += 1
            else:
                seen_in_file.add(rhash)
                valid_count += 1
                staged_rows.append({
                    "record_hash": rhash,
                    "crime_category": norm_cat,
                    "incident_date": norm_dt,
                    "incident_time": norm_tm,
                    "month": mon,
                    "day_of_week": dow,
                    "hour": hr,
                    "latitude": lat_val,
                    "longitude": lon_val,
                    "state": state,
                    "district": district,
                    "city": city,
                    "locality": locality,
                    "severity": derive_severity(norm_cat),
                    "domestic": domestic,
                    "description_summary": desc or f"Imported {norm_cat.lower()} record",
                })
        else:
            invalid_count += 1
            if len(errors) < 25:
                errors.append(f"Row {idx}: {reason}")

        if len(preview_rows) < 50:
            preview_rows.append(
                CSVPreviewRow(
                    row_number=idx,
                    crime_category=norm_cat,
                    incident_date=norm_dt or raw_date,
                    incident_time=norm_tm,
                    latitude=round(lat_val, 5),
                    longitude=round(lon_val, 5),
                    state=state,
                    district=district,
                    city=city,
                    locality=locality,
                    status=row_status,
                    reason=reason,
                )
            )

    token = uuid.uuid4().hex
    _STAGED_IMPORTS[token] = {
        "rows": staged_rows,
        "dup_count": dup_count,
        "invalid_count": invalid_count,
        "created_at": datetime.utcnow().isoformat(),
    }
    # Cap staged cache size
    if len(_STAGED_IMPORTS) > 15:
        oldest_key = next(iter(_STAGED_IMPORTS))
        _STAGED_IMPORTS.pop(oldest_key, None)

    return CSVPreviewResponse(
        filename=sanitize_csv_text(os.path.basename(filename), 100),
        total_rows=total_rows,
        valid_count=valid_count,
        duplicate_count=dup_count,
        invalid_count=invalid_count,
        detected_columns={k: v for k, v in col_map.items() if v},
        preview_rows=preview_rows,
        errors=errors,
        import_token=token,
    )


def commit_csv_import(
    import_token: str,
    dataset_label: str = "imported_csv",
    db_path: str = DB_PATH,
) -> CSVImportCommitResponse:
    """Commit staged valid CSV rows without overwriting existing Sentinel AI records."""
    staged = _STAGED_IMPORTS.pop(import_token, None)
    if not staged:
        raise ValueError("Import token expired or invalid. Please re-upload the CSV to preview.")

    rows = staged["rows"]
    source = "demonstration" if dataset_label == "demonstration" else "imported_csv"
    now_iso = datetime.utcnow().isoformat()
    inserted = 0

    with _LOCK:
        with sqlite3.connect(db_path) as conn:
            for r in rows:
                cur = conn.execute(
                    """
                    INSERT OR IGNORE INTO incidents (
                        record_hash, crime_category, incident_date, incident_time,
                        month, day_of_week, hour, latitude, longitude,
                        state, district, city, locality, severity, domestic,
                        description_summary, data_source, created_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        r["record_hash"],
                        r["crime_category"],
                        r["incident_date"],
                        r["incident_time"],
                        r["month"],
                        r["day_of_week"],
                        r["hour"],
                        r["latitude"],
                        r["longitude"],
                        r["state"],
                        r["district"],
                        r["city"],
                        r["locality"],
                        r["severity"],
                        r["domestic"],
                        r["description_summary"],
                        source,
                        now_iso,
                    ),
                )
                if cur.rowcount > 0:
                    inserted += 1
            conn.commit()
            bump_data_version()

    return CSVImportCommitResponse(
        inserted_count=inserted,
        skipped_duplicates=staged["dup_count"],
        skipped_invalid=staged["invalid_count"],
        data_source=source,
        message=f"Successfully imported {inserted} verified record(s) without overwriting existing incidents.",
    )

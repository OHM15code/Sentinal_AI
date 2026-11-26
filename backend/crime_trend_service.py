"""
crime_trend_service.py

Emerging Crime Trend & Statistical Anomaly Detection Engine.
Computes:
- Last 30 days vs previous 30 days comparison
- Current month vs previous month comparison
- Moving averages (7-day rolling window)
- Isolation Forest anomaly detection on daily time-series activity
- Category-level and Location-level emerging trends ("Increasing", "Decreasing", "Stable", "Unusual Activity")
"""

from collections import Counter, defaultdict
from datetime import datetime, timedelta
from typing import Dict, List, Optional

import numpy as np
from sklearn.ensemble import IsolationForest

from .models import (
    CategoryTrendItem,
    LocationTrendItem,
    TrendSeriesPoint,
    TrendsResponse,
)


def _pct_change(current: int, previous: int) -> Optional[float]:
    if previous == 0:
        return 100.0 if current > 0 else 0.0
    return round(((current - previous) * 100.0) / previous, 1)


def _classify_trend(
    current: int, previous: int, pct: Optional[float], has_anomaly: bool = False
) -> str:
    if has_anomaly and current > previous:
        return "Unusual Activity"
    if current == 0 and previous == 0:
        return "Stable"
    if pct is None:
        return "Stable"
    if pct >= 15.0 and (current - previous) >= 2:
        return "Increasing"
    if pct <= -15.0 and (previous - current) >= 2:
        return "Decreasing"
    return "Stable"


def analyze_crime_trends(records: List[dict]) -> TrendsResponse:
    """
    Analyze historical reported incidents to detect emerging trends, moving averages,
    period-over-period shifts, and statistical anomalies using Isolation Forest.
    """
    total = len(records)
    has_demo = any(r.get("data_source") == "demonstration" for r in records)

    methodology = (
        "Computes 30-day & monthly period-over-period percentage changes, 7-day simple moving averages, "
        "and multivariate Isolation Forest anomaly detection across daily incident counts and rolling deviations. "
        "Identifies historical statistical fluctuations without predicting individual or deterministic future crimes."
    )

    if total == 0:
        return TrendsResponse(
            total_incidents=0,
            has_demo_data=False,
            reference_end_date=None,
            last_30_days_count=0,
            prev_30_days_count=0,
            last_30_days_change_pct=None,
            current_month_label=None,
            previous_month_label=None,
            current_month_count=0,
            previous_month_count=0,
            monthly_change_pct=None,
            time_series=[],
            category_trends=[],
            location_trends=[],
            anomalies=[],
            methodology_note=methodology,
        )

    parsed_records = []
    for r in records:
        try:
            dt = datetime.strptime(r["incident_date"], "%Y-%m-%d")
            parsed_records.append((dt, r))
        except Exception:
            continue

    if not parsed_records:
        return TrendsResponse(
            total_incidents=0,
            has_demo_data=has_demo,
            reference_end_date=None,
            last_30_days_count=0,
            prev_30_days_count=0,
            last_30_days_change_pct=None,
            current_month_label=None,
            previous_month_label=None,
            current_month_count=0,
            previous_month_count=0,
            monthly_change_pct=None,
            time_series=[],
            category_trends=[],
            location_trends=[],
            anomalies=[],
            methodology_note=methodology,
        )

    min_dt = min(dt for dt, _ in parsed_records)
    max_dt = max(dt for dt, _ in parsed_records)

    # Window 1: Last 30 days vs Previous 30 days (relative to dataset reference max date)
    cur_30_start = max_dt - timedelta(days=29)
    prev_30_start = max_dt - timedelta(days=59)

    last_30_cnt = 0
    prev_30_cnt = 0
    cat_cur: Counter = Counter()
    cat_prev: Counter = Counter()
    loc_cur: Counter = Counter()
    loc_prev: Counter = Counter()
    loc_meta: Dict[str, tuple] = {}
    daily_counts: Counter = Counter()
    ym_counts: Counter = Counter()
    daily_cats: Dict[str, Counter] = defaultdict(Counter)

    for dt, r in parsed_records:
        d_str = r["incident_date"]
        ym = d_str[:7]
        daily_counts[d_str] += 1
        ym_counts[ym] += 1
        daily_cats[d_str][r["crime_category"]] += 1

        loc_key = f"{r['district']}, {r['state']}"
        loc_meta[loc_key] = (r["state"], r["district"])

        if dt >= cur_30_start:
            last_30_cnt += 1
            cat_cur[r["crime_category"]] += 1
            loc_cur[loc_key] += 1
        elif prev_30_start <= dt < cur_30_start:
            prev_30_cnt += 1
            cat_prev[r["crime_category"]] += 1
            loc_prev[loc_key] += 1

    last_30_pct = _pct_change(last_30_cnt, prev_30_cnt)

    # Window 2: Current Month vs Previous Month
    sorted_months = sorted(ym_counts.keys())
    cur_m_lbl = sorted_months[-1] if sorted_months else None
    prev_m_lbl = sorted_months[-2] if len(sorted_months) >= 2 else None
    cur_m_cnt = ym_counts[cur_m_lbl] if cur_m_lbl else 0
    prev_m_cnt = ym_counts[prev_m_lbl] if prev_m_lbl else 0
    monthly_pct = _pct_change(cur_m_cnt, prev_m_cnt) if prev_m_lbl else None

    # Build contiguous daily series between min_dt and max_dt (capped at 180 days for clarity)
    series_start = max(min_dt, max_dt - timedelta(days=179))
    span_days = (max_dt - series_start).days + 1
    date_seq = [(series_start + timedelta(days=i)).strftime("%Y-%m-%d") for i in range(span_days)]
    raw_counts = [daily_counts.get(d, 0) for d in date_seq]

    # Moving average (7-day rolling window)
    moving_avgs: List[float] = []
    for i in range(len(raw_counts)):
        win = raw_counts[max(0, i - 6) : i + 1]
        moving_avgs.append(round(sum(win) / len(win), 2))

    # Isolation Forest Anomaly Detection on (daily count, deviation from rolling avg)
    anomaly_flags = [False] * len(raw_counts)
    anomalies_out: List[dict] = []

    if len(raw_counts) >= 14 and sum(raw_counts) > 0:
        features = np.array(
            [
                [float(raw_counts[i]), float(raw_counts[i] - moving_avgs[i])]
                for i in range(len(raw_counts))
            ]
        )
        iso = IsolationForest(contamination=0.07, random_state=42)
        preds = iso.fit_predict(features)
        scores = iso.decision_function(features)

        for i, pred in enumerate(preds):
            # Flag positive spike anomalies (count well above moving avg) for review
            if pred == -1 and raw_counts[i] > moving_avgs[i] and raw_counts[i] >= 2:
                anomaly_flags[i] = True
                top_cat = daily_cats[date_seq[i]].most_common(1)[0][0] if daily_cats[date_seq[i]] else "N/A"
                anomalies_out.append({
                    "date": date_seq[i],
                    "incident_count": raw_counts[i],
                    "rolling_avg": moving_avgs[i],
                    "anomaly_score": round(float(scores[i]), 3),
                    "predominant_category": top_cat,
                    "note": "Unusual spike in reported incidents above 7-day moving average requiring further review.",
                })

    time_series = [
        TrendSeriesPoint(
            period=date_seq[i],
            count=raw_counts[i],
            moving_avg=moving_avgs[i],
            is_anomaly=anomaly_flags[i],
        )
        for i in range(len(date_seq))
    ]

    # Category trends
    all_cats = sorted(set(cat_cur.keys()) | set(cat_prev.keys()))
    anomaly_cats = {a["predominant_category"] for a in anomalies_out}
    category_trends: List[CategoryTrendItem] = []
    for cat in all_cats:
        c_cnt = cat_cur.get(cat, 0)
        p_cnt = cat_prev.get(cat, 0)
        pct = _pct_change(c_cnt, p_cnt)
        status = _classify_trend(c_cnt, p_cnt, pct, has_anomaly=(cat in anomaly_cats and (c_cnt - p_cnt) >= 2))
        category_trends.append(
            CategoryTrendItem(
                category=cat,
                current_count=c_cnt,
                previous_count=p_cnt,
                change_pct=pct,
                status=status,
            )
        )
    category_trends.sort(key=lambda x: x.current_count + x.previous_count, reverse=True)

    # Location trends (Districts)
    all_locs = sorted(set(loc_cur.keys()) | set(loc_prev.keys()))
    location_trends: List[LocationTrendItem] = []
    for lkey in all_locs:
        c_cnt = loc_cur.get(lkey, 0)
        p_cnt = loc_prev.get(lkey, 0)
        pct = _pct_change(c_cnt, p_cnt)
        st, dist = loc_meta[lkey]
        status = _classify_trend(c_cnt, p_cnt, pct)
        location_trends.append(
            LocationTrendItem(
                location_label=lkey,
                state=st,
                district=dist,
                current_count=c_cnt,
                previous_count=p_cnt,
                change_pct=pct,
                status=status,
            )
        )
    location_trends.sort(key=lambda x: abs(x.current_count - x.previous_count), reverse=True)

    return TrendsResponse(
        total_incidents=total,
        has_demo_data=has_demo,
        reference_end_date=max_dt.strftime("%Y-%m-%d"),
        last_30_days_count=last_30_cnt,
        prev_30_days_count=prev_30_cnt,
        last_30_days_change_pct=last_30_pct,
        current_month_label=cur_m_lbl,
        previous_month_label=prev_m_lbl,
        current_month_count=cur_m_cnt,
        previous_month_count=prev_m_cnt,
        monthly_change_pct=monthly_pct,
        time_series=time_series,
        category_trends=category_trends[:12],
        location_trends=location_trends[:12],
        anomalies=anomalies_out[-8:],
        methodology_note=methodology,
    )

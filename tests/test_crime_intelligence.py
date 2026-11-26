"""
tests/test_crime_intelligence.py

Comprehensive test suite for AI Crime Pattern & Hotspot Detection:
1. Overview KPIs & filter options (DEMO DATA flag)
2. KDE Heatmap generation (normalized intensities 0..1)
3. DBSCAN & optional HDBSCAN hotspot clustering + threshold calculations
4. Combined filters (date range, category, state, district, city, time_of_day, severity)
5. Category distribution & Temporal analysis (hourly, daily, monthly, weekday/weekend, matrix)
6. Emerging trends, 30d/monthly comparison, moving average & Isolation Forest anomalies
7. Location intelligence & AI statistical explanation (grounded in computed metrics)
8. CSV validation, formula sanitization, duplicate detection, preview & non-overwriting commit
9. Empty dataset resilience (0 records)
10. Large synthetic dataset benchmark (2,500+ points through DBSCAN + KDE + Trends)
"""

import io
import time
import unittest
from fastapi.testclient import TestClient

from backend.crime_analytics_service import ensure_db_initialized, restore_demonstration_data
from backend.crime_trend_service import analyze_crime_trends
from backend.hotspot_detection_service import compute_kde_heatmap, detect_hotspots
from backend.main import app


class TestCrimeIntelligence(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        ensure_db_initialized()
        cls.client = TestClient(app)

    @classmethod
    def tearDownClass(cls):
        # Ensure documented demo data remains available after tests
        restore_demonstration_data()

    def test_01_overview_and_filter_options(self):
        opts_resp = self.client.get("/api/crime-analytics/filter-options")
        self.assertEqual(opts_resp.status_code, 200)
        opts = opts_resp.json()
        self.assertTrue(opts["total_records"] >= 300)
        self.assertTrue(opts["has_demo_data"])
        self.assertIn("THEFT", opts["canonical_classifier_categories"])

        ov_resp = self.client.get("/api/crime-analytics/overview")
        self.assertEqual(ov_resp.status_code, 200)
        ov = ov_resp.json()
        self.assertTrue(ov["total_incidents"] >= 300)
        self.assertTrue(ov["active_hotspots"] >= 1)
        self.assertTrue(ov["has_demo_data"])
        self.assertNotEqual(ov["most_reported_category"], "N/A")
        self.assertNotEqual(ov["highest_incident_district"], "N/A")

    def test_02_kde_heatmap_generation(self):
        resp = self.client.get("/api/crime-analytics/heatmap?bandwidth_km=3.5")
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertTrue(data["total_points"] >= 300)
        self.assertTrue(all(0.0 <= p["intensity"] <= 1.0 for p in data["points"]))

    def test_03_dbscan_and_hdbscan_hotspots(self):
        resp = self.client.get("/api/crime-analytics/hotspots?eps_km=3.0&min_samples=4&algorithm=dbscan")
        self.assertEqual(resp.status_code, 200)
        hs = resp.json()
        self.assertEqual(hs["algorithm"], "DBSCAN")
        self.assertTrue(hs["total_clusters"] >= 1)
        self.assertIn("statistical", hs["threshold_explanation"].lower())
        levels = {c["concentration_level"] for c in hs["clusters"]}
        self.assertTrue(levels.issubset({"High concentration", "Moderate concentration", "Low concentration"}))

        # Test optional HDBSCAN
        resp_h = self.client.get("/api/crime-analytics/hotspots?min_samples=4&algorithm=hdbscan")
        self.assertEqual(resp_h.status_code, 200)
        self.assertTrue(resp_h.json()["total_incidents_analyzed"] >= 300)

    def test_04_combined_filters_and_pagination(self):
        resp = self.client.get(
            "/api/crime-analytics/incidents?state=Delhi&category=MOTOR%20VEHICLE%20THEFT&start_date=2026-06-01&end_date=2026-11-30&time_of_day=night&page=1&page_size=20"
        )
        self.assertEqual(resp.status_code, 200)
        inc = resp.json()
        for item in inc["items"]:
            self.assertEqual(item["state"], "Delhi")
            self.assertEqual(item["crime_category"], "MOTOR VEHICLE THEFT")
            self.assertTrue(item["hour"] >= 21 or item["hour"] <= 5)

        # Invalid date format rejected cleanly
        bad_dt = self.client.get("/api/crime-analytics/overview?start_date=25-11-2026")
        self.assertEqual(bad_dt.status_code, 400)

    def test_05_category_and_temporal_analysis(self):
        cat_resp = self.client.get("/api/crime-analytics/category-distribution")
        self.assertEqual(cat_resp.status_code, 200)
        self.assertTrue(len(cat_resp.json()["categories"]) >= 4)

        temp_resp = self.client.get("/api/crime-analytics/temporal-analysis")
        self.assertEqual(temp_resp.status_code, 200)
        temp = temp_resp.json()
        self.assertEqual(len(temp["hourly"]), 24)
        self.assertEqual(len(temp["daily"]), 7)
        self.assertEqual(len(temp["weekday_hour_matrix"]), 7 * 24)
        self.assertTrue(len(temp["monthly"]) >= 2)

    def test_06_trends_and_isolation_forest_anomalies(self):
        resp = self.client.get("/api/crime-analytics/trends")
        self.assertEqual(resp.status_code, 200)
        tr = resp.json()
        self.assertTrue(len(tr["time_series"]) >= 30)
        self.assertTrue(tr["last_30_days_count"] >= 0)
        self.assertTrue(len(tr["category_trends"]) >= 2)
        self.assertIn("Isolation Forest", tr["methodology_note"])

    def test_07_location_intelligence_and_ai_analysis(self):
        hs = self.client.get("/api/crime-analytics/hotspots?eps_km=3.0&min_samples=3").json()
        self.assertTrue(len(hs["clusters"]) > 0)
        loc_id = hs["clusters"][0]["location_id"]

        loc_resp = self.client.get(f"/api/crime-analytics/location/{loc_id}")
        self.assertEqual(loc_resp.status_code, 200)
        loc = loc_resp.json()
        self.assertEqual(loc["location_id"], loc_id)
        self.assertTrue(loc["incident_count"] >= 3)

        ai_resp = self.client.post(
            "/api/crime-analytics/location-analysis",
            json={"location_id": loc_id, "eps_km": 3.0, "min_samples": 3},
        )
        self.assertEqual(ai_resp.status_code, 200)
        ai_data = ai_resp.json()
        self.assertTrue(len(ai_data["explanation_markdown"]) > 40)
        self.assertEqual(ai_data["verified_statistics"]["incident_count"], loc["incident_count"])
        self.assertTrue(len(ai_data["data_limitations"]) >= 2)

    def test_08_csv_validation_preview_and_import(self):
        csv_content = (
            "crime_type,date,time,latitude,longitude,state,district,city,locality,description\n"
            "CYBER FRAUD,2026-11-24,14:30,28.6320,77.2190,Delhi,New Delhi,New Delhi,Connaught Place,=cmd_test_sanitized\n"
            "THEFT,bad-date,10:00,28.63,77.21,Delhi,New Delhi,New Delhi,CP,Invalid date row\n"
            "ASSAULT,2026-11-24,19:00,999.0,77.21,Delhi,New Delhi,New Delhi,CP,Invalid coord row\n"
            "CYBER FRAUD,2026-11-24,14:30,28.6320,77.2190,Delhi,New Delhi,New Delhi,CP,Duplicate inside CSV\n"
        ).encode("utf-8")

        prev_resp = self.client.post(
            "/api/crime-analytics/import/preview",
            files={"file": ("test_incidents.csv", io.BytesIO(csv_content), "text/csv")},
        )
        self.assertEqual(prev_resp.status_code, 200)
        prev = prev_resp.json()
        self.assertEqual(prev["total_rows"], 4)
        self.assertEqual(prev["valid_count"], 1)
        self.assertEqual(prev["duplicate_count"], 1)
        self.assertEqual(prev["invalid_count"], 2)

        commit_resp = self.client.post(
            "/api/crime-analytics/import/commit",
            json={"import_token": prev["import_token"], "dataset_label": "imported_csv"},
        )
        self.assertEqual(commit_resp.status_code, 200)
        self.assertEqual(commit_resp.json()["inserted_count"], 1)

        # Verify imported record exists under imported_only filter
        imp_check = self.client.get("/api/crime-analytics/incidents?data_mode=imported_only").json()
        self.assertTrue(imp_check["total"] >= 1)

    def test_09_empty_dataset_resilience(self):
        # Query non-existent date window yielding 0 records
        ov = self.client.get("/api/crime-analytics/overview?start_date=1990-01-01&end_date=1990-01-31").json()
        self.assertEqual(ov["total_incidents"], 0)
        self.assertEqual(ov["active_hotspots"], 0)

        hs = self.client.get("/api/crime-analytics/hotspots?start_date=1990-01-01&end_date=1990-01-31").json()
        self.assertEqual(hs["total_clusters"], 0)
        self.assertEqual(hs["clusters"], [])

        tr = self.client.get("/api/crime-analytics/trends?start_date=1990-01-01&end_date=1990-01-31").json()
        self.assertEqual(tr["total_incidents"], 0)

    def test_10_large_dataset_performance(self):
        # Benchmark 2,500 records through DBSCAN + KDE + Trends in memory
        large_records = []
        for i in range(2500):
            large_records.append({
                "id": i + 1,
                "crime_category": "THEFT" if i % 2 == 0 else "DECEPTIVE PRACTICE",
                "incident_date": f"2026-{(i % 6) + 5:02d}-{(i % 27) + 1:02d}",
                "incident_time": f"{i % 24:02d}:00",
                "month": (i % 6) + 5,
                "day_of_week": "Friday",
                "hour": i % 24,
                "latitude": 28.61 + ((i % 20) * 0.001),
                "longitude": 77.21 + ((i % 20) * 0.001),
                "state": "Delhi",
                "district": "New Delhi",
                "city": "New Delhi",
                "locality": "Connaught Place",
                "severity": "Moderate",
                "domestic": False,
                "description_summary": "Large dataset benchmark",
                "data_source": "benchmark",
            })

        t0 = time.time()
        hs = detect_hotspots(large_records, filters={"data_mode": "benchmark"}, eps_km=2.0, min_samples=5)
        hm = compute_kde_heatmap(large_records, filters={"data_mode": "benchmark"}, bandwidth_km=2.5)
        tr = analyze_crime_trends(large_records)
        elapsed = time.time() - t0

        self.assertTrue(hs.total_clusters >= 1)
        self.assertEqual(hm.total_points, 2500)
        self.assertEqual(tr.total_incidents, 2500)
        self.assertLess(elapsed, 5.0)


if __name__ == "__main__":
    unittest.main()

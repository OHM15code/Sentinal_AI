"""
tests/test_api_endpoints.py

Comprehensive integration test suite for all FastAPI endpoints:
- Health check
- Supported classes
- Single prediction
- Initial legal guidance
- Follow-up chat Q&A
- Clear chat
"""

import unittest
from fastapi.testclient import TestClient
from backend.main import app


class TestAPIEndpoints(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.client = TestClient(app)

    def test_health_check(self):
        response = self.client.get("/health")
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual(data["status"], "healthy")
        self.assertTrue(data["model_loaded"])
        self.assertEqual(data["total_classes"], 29)

    def test_get_classes(self):
        response = self.client.get("/classes")
        self.assertEqual(response.status_code, 200)
        classes = response.json()
        self.assertEqual(len(classes), 29)
        self.assertIn("THEFT", classes)
        self.assertIn("BATTERY", classes)
        self.assertIn("MOTOR VEHICLE THEFT", classes)

    def test_prediction(self):
        payload = {
            "month": 7,
            "day_of_week": "Friday",
            "hour": 23,
            "latitude": 41.881832,
            "longitude": -87.623177,
            "location_description": "STREET",
            "domestic": False,
            "description": "AUTOMOBILE",
        }
        response = self.client.post("/predict", json=payload)
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertIn("predicted_primary_type", data)
        self.assertTrue(0.0 <= data["confidence"] <= 1.0)

    def test_legal_guidance(self):
        payload = {
            "predicted_crime": "THEFT",
            "incident_description": "Laptop stolen from passenger car",
            "confidence": 0.88,
            "location_description": "PARKING LOT",
            "domestic": False,
            "session_id": "test_sess_unittest",
        }
        response = self.client.post("/api/legal-guidance", json=payload)
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertTrue(len(data["answer"]) > 50)
        self.assertTrue(len(data["legal_provisions"]) > 0)
        self.assertTrue(len(data["recommended_steps"]) > 0)
        self.assertEqual(data["model_used"], "kaushik-harsh-99/Qwen-IndianLegal-Instruct-v2")

    def test_chat_interaction(self):
        payload = {
            "message": "What should I do if the police refuse to register my FIR?",
            "predicted_crime": "THEFT",
            "session_id": "test_sess_unittest",
        }
        response = self.client.post("/api/chat", json=payload)
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertTrue(len(data["answer"]) > 50)
        self.assertTrue(len(data["suggested_questions"]) > 0)
        self.assertEqual(data["model_used"], "kaushik-harsh-99/Qwen-IndianLegal-Instruct-v2")

    def test_clear_chat(self):
        response = self.client.post("/api/chat/clear?session_id=test_sess_unittest")
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual(data["status"], "cleared")


if __name__ == "__main__":
    unittest.main()

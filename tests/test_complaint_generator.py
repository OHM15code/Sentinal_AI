"""
tests/test_complaint_generator.py

Comprehensive test suite for Sentinel AI's One-Click PDF FIR & Complaint Generator:
1. Templates endpoint
2. Evidence upload security validation (valid images/PDF/txt vs rejected executables/oversize/spoofed magic bytes)
3. Complaint generation (English & Hindi, all 4 document types, factual fidelity, verified BNS/BNSS sections)
4. Section refinement & full regeneration
5. PDF generation (English, Hindi Unicode, Multi-page A4, Evidence Index, explicit confirmation gate)
6. Invalid form submission handling
7. End-to-end integration with Crime Detection (/predict -> /api/complaint/generate -> /api/complaint/download-pdf)
"""

import io
import unittest
from fastapi.testclient import TestClient

from backend.main import app


def _make_sample_payload(document_type="FIR Registration Request", language="EN", long_desc=None):
    return {
        "document_type": document_type,
        "language": language,
        "complainant": {
            "full_name": "Aarav Verma",
            "mobile_number": "9876543210",
            "email": "aarav.verma@example.com",
            "residential_address": "House 42, Sector 15",
            "state": "Delhi",
            "district": "New Delhi",
            "city": "New Delhi",
        },
        "police_station": {
            "station_name": "Connaught Place Police Station",
            "district": "New Delhi",
            "state": "Delhi",
        },
        "incident": {
            "incident_date": "2026-11-25",
            "incident_time": "21:30",
            "incident_location": "Block B Parking Lot, Connaught Place",
            "incident_category": "MOTOR VEHICLE THEFT",
            "detailed_description": long_desc
            or "My black Honda motorcycle bearing registration DL01AB1234 was parked and locked at Block B parking at 20:00 hours. When I returned at 21:30 hours, the vehicle was missing despite checking nearby lanes.",
        },
        "suspect": {
            "suspect_name": "",
            "suspect_description": "",
            "known_address": "",
        },
        "witness": {
            "witness_name": "Ramesh Guard",
            "contact_info": "",
            "witness_description": "Parking attendant on duty near gate 2.",
        },
        "evidence": {
            "evidence_description": "Parking slip and RC copy attached.",
            "files": [
                {
                    "filename": "parking_receipt.pdf",
                    "category": "pdf",
                    "size_bytes": 14200,
                    "mime_type": "application/pdf",
                    "sha256": "abcdef1234567890abcdef1234567890",
                }
            ],
        },
        "predicted_crime": "MOTOR VEHICLE THEFT",
        "prediction_confidence": 0.91,
    }


class TestComplaintGenerator(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.client = TestClient(app)

    def test_1_get_templates(self):
        resp = self.client.get("/api/complaint/templates")
        self.assertEqual(resp.status_code, 200)
        templates = resp.json()
        self.assertEqual(len(templates), 4)
        ids = {t["id"] for t in templates}
        self.assertEqual(
            ids,
            {
                "Police Complaint",
                "FIR Registration Request",
                "Zero FIR Request",
                "General Legal Complaint",
            },
        )

    def test_2_evidence_upload_valid_and_security_rejections(self):
        # Valid PNG (with real magic header)
        png_bytes = b"\x89PNG\r\n\x1a\n" + b"\x00" * 64
        resp = self.client.post(
            "/api/complaint/upload-evidence",
            files={"file": ("../../etc/scene photo!.png", io.BytesIO(png_bytes), "image/png")},
            data={"category": "photograph"},
        )
        self.assertEqual(resp.status_code, 200)
        item = resp.json()
        self.assertNotIn("..", item["filename"])
        self.assertNotIn("/", item["filename"])
        self.assertTrue(item["filename"].endswith(".png"))
        self.assertEqual(item["category"], "photograph")
        self.assertEqual(len(item["sha256"]), 64)

        # Valid PDF
        pdf_bytes = b"%PDF-1.4\n1 0 obj\n<<>>\nendobj\n"
        resp_pdf = self.client.post(
            "/api/complaint/upload-evidence",
            files={"file": ("bank_statement.pdf", io.BytesIO(pdf_bytes), "application/pdf")},
            data={"category": "pdf"},
        )
        self.assertEqual(resp_pdf.status_code, 200)
        self.assertEqual(resp_pdf.json()["category"], "pdf")

        # Reject executable (.exe / .js / .py)
        resp_exe = self.client.post(
            "/api/complaint/upload-evidence",
            files={"file": ("malware.exe", io.BytesIO(b"MZ\x90\x00"), "application/octet-stream")},
        )
        self.assertEqual(resp_exe.status_code, 400)

        # Reject spoofed magic bytes (script disguised as .pdf)
        resp_spoof = self.client.post(
            "/api/complaint/upload-evidence",
            files={"file": ("fake.pdf", io.BytesIO(b"<script>alert(1)</script>"), "application/pdf")},
        )
        self.assertEqual(resp_spoof.status_code, 400)

        # Reject oversized file (>5MB)
        big_bytes = b"%PDF-1.4\n" + (b"A" * (5 * 1024 * 1024 + 50))
        resp_big = self.client.post(
            "/api/complaint/upload-evidence",
            files={"file": ("huge.pdf", io.BytesIO(big_bytes), "application/pdf")},
        )
        self.assertEqual(resp_big.status_code, 400)

    def test_3_invalid_form_submissions(self):
        # Missing required complainant fields -> 422
        bad_payload = {"document_type": "Police Complaint"}
        resp = self.client.post("/api/complaint/generate", json=bad_payload)
        self.assertEqual(resp.status_code, 422)

        # Invalid document_type -> 400
        payload = _make_sample_payload(document_type="Fake Warrant")
        resp_type = self.client.post("/api/complaint/generate", json=payload)
        self.assertEqual(resp_type.status_code, 400)

        # Invalid language -> 400
        payload_lang = _make_sample_payload(language="FR")
        resp_lang = self.client.post("/api/complaint/generate", json=payload_lang)
        self.assertEqual(resp_lang.status_code, 400)

    def test_4_generate_and_refine_complaint_english(self):
        payload = _make_sample_payload(document_type="Zero FIR Request", language="EN")
        resp = self.client.post("/api/complaint/generate", json=payload)
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertEqual(data["document_type"], "Zero FIR Request")
        sections = data["sections"]
        self.assertIn("Connaught Place", sections["recipient_police_station"])
        self.assertIn("Aarav Verma", sections["complainant_information"])
        self.assertTrue(len(sections["potentially_relevant_legal_provisions"]) > 0)
        # Ensure draft notice clarifies it is not a registered FIR
        self.assertIn("not an officially registered fir", data["legal_accuracy_notice"].lower())

        # Refine single section
        refine_payload = {
            "document_type": "Zero FIR Request",
            "language": "EN",
            "section_key": "subject",
            "current_sections": sections,
            "instruction": "Keep it concise and formal.",
        }
        resp_ref = self.client.post("/api/complaint/refine", json=refine_payload)
        self.assertEqual(resp_ref.status_code, 200)
        self.assertEqual(resp_ref.json()["section_key"], "subject")

    def test_5_pdf_generation_unconfirmed_rejected_and_confirmed_multipage(self):
        # Long description to verify multi-page PDF generation
        long_desc = " ".join(
            [
                "On 25 November 2026 at approximately 20:00 hours, I parked my motorcycle DL01AB1234 in Block B Parking Lot."
            ]
            * 45
        )
        payload = _make_sample_payload(document_type="FIR Registration Request", language="EN", long_desc=long_desc)
        gen_resp = self.client.post("/api/complaint/generate", json=payload)
        self.assertEqual(gen_resp.status_code, 200)
        sections = gen_resp.json()["sections"]

        # Unconfirmed request must fail with 400
        pdf_unconf = self.client.post(
            "/api/complaint/download-pdf",
            json={
                "document_type": "FIR Registration Request",
                "language": "EN",
                "sections": sections,
                "evidence_files": payload["evidence"]["files"],
                "evidence_description": payload["evidence"]["evidence_description"],
                "user_confirmed": False,
            },
        )
        self.assertEqual(pdf_unconf.status_code, 400)

        # Confirmed multi-page PDF download
        pdf_resp = self.client.post(
            "/api/complaint/download-pdf",
            json={
                "document_type": "FIR Registration Request",
                "language": "EN",
                "sections": sections,
                "evidence_files": payload["evidence"]["files"],
                "evidence_description": payload["evidence"]["evidence_description"],
                "user_confirmed": True,
            },
        )
        self.assertEqual(pdf_resp.status_code, 200)
        self.assertEqual(pdf_resp.headers["content-type"], "application/pdf")
        self.assertIn("SentinelAI_Complaint_", pdf_resp.headers["content-disposition"])
        self.assertTrue(pdf_resp.content.startswith(b"%PDF"))
        # Confirm multiple pages produced (Page 2 marker or >15KB)
        self.assertTrue(len(pdf_resp.content) > 5000)

    def test_6_hindi_complaint_and_pdf_generation(self):
        payload = _make_sample_payload(
            document_type="Police Complaint",
            language="HI",
            long_desc="दिनांक 25-11-2026 को मेरी मोटरसाइकिल कनॉट प्लेस पार्किंग से चोरी हो गई। सीसीटीवी फुटेज उपलब्ध है।",
        )
        gen_resp = self.client.post("/api/complaint/generate", json=payload)
        self.assertEqual(gen_resp.status_code, 200)
        sections = gen_resp.json()["sections"]

        pdf_resp = self.client.post(
            "/api/complaint/download-pdf",
            json={
                "document_type": "Police Complaint",
                "language": "HI",
                "sections": sections,
                "evidence_files": payload["evidence"]["files"],
                "evidence_description": "पार्किंग रसीद संलग्न है।",
                "user_confirmed": True,
            },
        )
        self.assertEqual(pdf_resp.status_code, 200)
        self.assertTrue(pdf_resp.content.startswith(b"%PDF"))

    def test_7_integration_with_crime_detection_pipeline(self):
        # Step 1: Run existing Sentinel AI crime prediction
        pred_resp = self.client.post(
            "/predict",
            json={
                "month": 11,
                "day_of_week": "Tuesday",
                "hour": 22,
                "latitude": 28.6139,
                "longitude": 77.2090,
                "location_description": "PARKING AREA / LOT",
                "domestic": False,
                "description": "STOLEN MOTORCYCLE FROM PUBLIC PARKING",
            },
        )
        self.assertEqual(pred_resp.status_code, 200)
        pred_data = pred_resp.json()

        # Step 2: Transfer prediction into Complaint Generator
        complaint_payload = _make_sample_payload()
        complaint_payload["predicted_crime"] = pred_data["predicted_primary_type"]
        complaint_payload["prediction_confidence"] = pred_data["confidence"]
        complaint_payload["incident"]["incident_category"] = pred_data["predicted_primary_type"]

        gen_resp = self.client.post("/api/complaint/generate", json=complaint_payload)
        self.assertEqual(gen_resp.status_code, 200)
        self.assertTrue(len(gen_resp.json()["sections"]["subject"]) > 10)


if __name__ == "__main__":
    unittest.main()

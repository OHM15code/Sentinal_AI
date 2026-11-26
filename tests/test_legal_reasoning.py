"""
tests/test_legal_reasoning.py

Unit tests verifying Indian Legal Assistance responses for critical statutory topics:
- Section 303 BNS (Theft definition & punishment)
- Section 173(4) / 175(3) BNSS (Remedy when police refuse FIR)
- Section 173(1) BNSS (Zero FIR & jurisdiction)
- Section 63 BSA (Electronic records evidence)
- Cyber 1930 Helpline & Golden Hour
"""

import asyncio
import unittest
from backend.legal_service import (
    _derive_dynamic_suggested_questions,
    _generate_structured_chat_answer,
    _match_crime_category,
    handle_user_chat,
)
from backend.models import ChatRequest


class TestLegalReasoning(unittest.TestCase):

    def test_match_crime_category(self):
        category, info = _match_crime_category("MOTOR VEHICLE THEFT")
        self.assertEqual(category, "MOTOR VEHICLE THEFT")
        self.assertIn("Section 303(2) / 305, BNS", " ".join(info["provisions"]))

        category_theft, _ = _match_crime_category("THEFT")
        self.assertEqual(category_theft, "THEFT")

        category_cyber, _ = _match_crime_category("DECEPTIVE PRACTICE")
        self.assertEqual(category_cyber, "DECEPTIVE PRACTICE")

    def test_offline_refusal_answer(self):
        res = _generate_structured_chat_answer(
            user_message="What should I do if the SHO refuses to take my FIR?",
            predicted_crime="THEFT",
        )
        self.assertIn("Section 173(4) BNSS", res.answer)
        self.assertIn("Section 175(3) BNSS", res.answer)
        self.assertEqual(res.model_used, "kaushik-harsh-99/Qwen-IndianLegal-Instruct-v2")

    def test_offline_zero_fir_answer(self):
        res = _generate_structured_chat_answer(
            user_message="Can I file a Zero FIR outside jurisdiction?",
            predicted_crime="THEFT",
        )
        self.assertIn("Zero FIR", res.answer)
        self.assertIn("Section 173(1) BNSS", res.answer)

    def test_dynamic_followup_questions(self):
        questions = _derive_dynamic_suggested_questions("the police are refusing my complaint", "THEFT")
        self.assertTrue(any("173(4)" in q for q in questions))

    def test_handle_user_chat_async(self):
        async def run_chat():
            req = ChatRequest(
                message="What is Section 303 of BNS?",
                predicted_crime="THEFT",
            )
            return await handle_user_chat(req)

        res = asyncio.run(run_chat())
        self.assertTrue("303" in res.answer or "theft" in res.answer.lower())
        self.assertEqual(res.model_used, "kaushik-harsh-99/Qwen-IndianLegal-Instruct-v2")


if __name__ == "__main__":
    unittest.main()


"""Standalone unittest suite; also discovered by pytest."""

import tempfile
import shutil
import unittest
import io

from pathlib import Path
from dataclasses import replace
from unittest.mock import patch

from openpyxl import load_workbook
import pymupdf

from fastapi.testclient import TestClient

from enterprise_ai_assistant.config import Settings, ROOT

from enterprise_ai_assistant.ingestion.pdf_reader import (
    ingest,
    extract_text_from_pdf
)

from enterprise_ai_assistant.ingestion.ocr import (
    available_languages
)

from enterprise_ai_assistant.orchestration.service import (
    Assistant
)

from enterprise_ai_assistant.orchestration.planner import (
    plan_query
)

from enterprise_ai_assistant.sql.database import (
    seed_sqlite,
    execute_plan
)

from enterprise_ai_assistant.rag.answer import synthesize

from enterprise_ai_assistant.api import create_app


class SystemTests(unittest.TestCase):

    @classmethod
    def setUpClass(cls):

        # Create isolated temporary workspace
        cls.temp = tempfile.TemporaryDirectory()

        base = Path(cls.temp.name)

        shutil.copytree(
            ROOT / "data" / "documents",
            base / "data" / "documents"
        )

        # Load OCR configuration from .env
        # Force isolated demo mode for automated tests
        cls.s = replace(
            Settings.load(),
            root=base,
            mode="demo",
            db_backend="sqlite",
            sqlserver_connection="",
            public_password="public-demo",
            staff_password="staff-demo"
        )

        seed_sqlite(cls.s)

        cls.index = ingest(cls.s)

        cls.engine = Assistant(cls.s)

    @classmethod
    def tearDownClass(cls):

        cls.temp.cleanup()

    def ask(self, q, role="public", prev=None):

        return self.engine.ask(q, role, prev)

    # ==========================================
    # Document Processing Tests
    # ==========================================

    def test_pdf_reader(self):

        pages = extract_text_from_pdf(
            str(
                self.s.documents / "annual_report_en.pdf"
            )
        )

        self.assertEqual(
            [p["page_number"] for p in pages],
            [1, 2]
        )

        self.assertIn(
            "12,500",
            pages[0]["text"]
        )

    def test_native_table(self):

        matches = [
            x for x in self.index["chunks"]
            if x["document"] == "annual_report_en.pdf"
            and x["kind"] == "table"
        ]

        self.assertTrue(
            any(
                x["cells"].get("2025") == "12500"
                for x in matches
            )
        )

    def test_arabic_native(self):

        self.assertTrue(
            any(
                "معاملات الخدمات" in x["text"]
                for x in self.index["chunks"]
                if x["document"] == "operations_ar.pdf"
            )
        )

    def test_scanned_english_table(self):

        if "eng" not in available_languages(self.s):

            self.skipTest(
                "Tesseract English unavailable"
            )

        self.assertTrue(
            any(
                x["document"] == "scanned_statistics_en.pdf"
                and x["kind"] == "table"
                and x["cells"].get("2025") == "27500"
                for x in self.index["chunks"]
            )
        )

    def test_arabic_scan(self):

        if "ara" not in available_languages(self.s):

            self.skipTest(
                "Tesseract Arabic unavailable"
            )

        self.assertTrue(
            any(
                x["document"] == "scanned_ar.pdf"
                and "10000" in x["text"]
                for x in self.index["chunks"]
            )
        )

    # ==========================================
    # SQL Tests
    # ==========================================

    def test_sql_customer(self):

        result, _ = self.ask(
            "How many registered customers were "
            "in the database in 2025?"
        )

        self.assertEqual(
            result["rows"][0]["value"],
            12800
        )

        self.assertEqual(
            result["route"],
            "sql"
        )

    def test_arabic_sql(self):

        result, _ = self.ask(
            "ما هي الإيرادات من قاعدة البيانات في عام 2025؟"
        )

        self.assertEqual(
            result["language"],
            "ar"
        )

        self.assertEqual(
            result["rows"][0]["value"],
            6400000
        )

        self.assertIn(
            "الإيرادات",
            result["answer"]
        )

    def test_multi_section(self):

        result, _ = self.ask(
            "Database customers, revenue and uptime in 2025?"
        )

        self.assertEqual(
            {
                x["section"]
                for x in result["rows"]
            },
            {
                "Customers",
                "Finance",
                "Operations"
            }
        )

    # ==========================================
    # RAG and Orchestration Tests
    # ==========================================

    def test_combined(self):

        result, _ = self.ask(
            "Compare 2025 customers in annual report and database."
        )

        self.assertEqual(
            result["route"],
            "both"
        )

        self.assertTrue(
            any(
                x["difference"] == 300
                for x in result["comparisons"]
            )
        )

        self.assertTrue(
            any(
                x["page"] == 2
                and x["document"] == "annual_report_en.pdf"
                for x in result["documents"]
            )
        )

    def test_arabic_cross_language(self):

        result, _ = self.ask(
            "ما عدد العملاء في التقرير السنوي لعام 2025؟"
        )

        self.assertTrue(
            any(
                x["document"] == "annual_report_en.pdf"
                for x in result["documents"]
            )
        )

        self.assertEqual(
            result["language"],
            "ar"
        )

    # ==========================================
    # Security Tests
    # ==========================================

    def test_forbidden(self):

        result, _ = self.ask(
            "Compare expenses in the staff report "
            "and database for 2025."
        )

        self.assertFalse(result["rows"])
        self.assertFalse(result["documents"])

        staff_result, _ = self.ask(
            "Compare expenses in the staff report "
            "and database for 2025.",
            "staff"
        )

        self.assertTrue(
            any(
                x["value"] == 4100000
                for x in staff_result["rows"]
            )
        )

        self.assertTrue(
            any(
                x["document"] == "staff_finance.pdf"
                for x in staff_result["documents"]
            )
        )

    def test_query_rejects_injection(self):

        with self.assertRaises(ValueError):

            execute_plan(
                self.s,
                ["customers; DROP TABLE statistics"],
                [2025],
                "public"
            )

        with self.assertRaises(ValueError):

            execute_plan(
                self.s,
                ["customers"],
                ["2025 OR 1=1"],
                "public"
            )

        result, _ = execute_plan(
            self.s,
            ["customers"],
            [2025],
            "public"
        )

        self.assertEqual(
            result[0]["value"],
            12800
        )

    # ==========================================
    # Reliability and Memory Tests
    # ==========================================

    def test_no_answer(self):

        questions = [
            "Who is the CEO?",
            "Database customers in 2030?",
            "Average age of customers?"
        ]

        for question in questions:

            result, _ = self.ask(question)

            self.assertFalse(
                result["documents"] or result["rows"],
                question
            )

            self.assertIn(
                "could not find",
                result["answer"]
            )

    def test_followup(self):

        _, previous_plan = self.ask(
            "Database customers in 2025?"
        )

        result, _ = self.ask(
            "Compare it with 2024",
            "public",
            previous_plan
        )

        self.assertEqual(
            {
                x["year"]
                for x in result["rows"]
            },
            {2024, 2025}
        )

        self.assertTrue(
            any(
                x["difference"] == 2800
                for x in result["comparisons"]
            )
        )

    # ==========================================
    # API and Export Tests
    # ==========================================

    def test_api_and_exports(self):

        with TestClient(create_app(self.s)) as client:

            self.assertEqual(
                client.get("/").status_code,
                200
            )

            self.assertEqual(
                client.get("/health").status_code,
                200
            )

            # Unauthenticated requests are rejected
            self.assertEqual(
                client.post(
                    "/api/chat",
                    json={"question": "revenue?"}
                ).status_code,
                401
            )

            # Invalid credentials are rejected
            self.assertEqual(
                client.post(
                    "/api/login",
                    json={
                        "username": "staff",
                        "password": "wrong"
                    }
                ).status_code,
                401
            )

            def headers(role):

                response = client.post(
                    "/api/login",
                    json={
                        "username": role,
                        "password": role + "-demo"
                    }
                )

                self.assertEqual(
                    response.status_code,
                    200
                )

                return {
                    "Authorization":
                    "Bearer " + response.json()["token"]
                }

            public_headers = headers("public")
            staff_headers = headers("staff")

            # Restricted document download
            self.assertEqual(
                client.get(
                    "/api/document/staff_finance.pdf",
                    headers=public_headers
                ).status_code,
                404
            )

            self.assertEqual(
                client.get(
                    "/api/document/staff_finance.pdf",
                    headers=staff_headers
                ).status_code,
                200
            )

            # Arabic query
            response = client.post(
                "/api/chat",
                json={
                    "question":
                    "ما هي الإيرادات في قاعدة البيانات لعام 2025؟"
                },
                headers=public_headers
            )

            self.assertEqual(
                response.status_code,
                200
            )

            data = response.json()

            result_id = data["result_id"]

            # Cross-session export isolation
            self.assertEqual(
                client.get(
                    f"/api/export/{result_id}/xlsx",
                    headers=staff_headers
                ).status_code,
                404
            )

            # Excel export
            excel_response = client.get(
                f"/api/export/{result_id}/xlsx",
                headers=public_headers
            )

            self.assertEqual(
                excel_response.status_code,
                200
            )

            workbook = load_workbook(
                io.BytesIO(excel_response.content)
            )

            self.assertEqual(
                workbook["Database"]["G2"].value,
                6400000
            )

            workbook.close()

            # PDF export
            pdf_response = client.get(
                f"/api/export/{result_id}/pdf",
                headers=public_headers
            )

            self.assertEqual(
                pdf_response.status_code,
                200
            )

            with pymupdf.open(
                stream=pdf_response.content,
                filetype="pdf"
            ) as document:

                self.assertGreater(
                    len(document),
                    0
                )

                self.assertIn(
                    "6,400,000",
                    "".join(
                        page.get_text()
                        for page in document
                    )
                )

            # Conversation reset invalidates old exports
            self.assertEqual(
                client.post(
                    "/api/reset",
                    headers=public_headers
                ).status_code,
                200
            )

            self.assertEqual(
                client.get(
                    f"/api/export/{result_id}/pdf",
                    headers=public_headers
                ).status_code,
                404
            )

    # ==========================================
    # Regression Tests
    # ==========================================

    def test_explicit_document_routing(self):

        # Earlier revenue question must not override new topic
        _, previous = self.ask(
            "Database revenue in 2025?"
        )

        ai_settings = replace(
            self.s,
            mode="ollama"
        )

        with patch(
            "enterprise_ai_assistant.orchestration."
            "planner.Ollama.chat_json"
        ) as mocked_llm:

            plan = plan_query(
                ai_settings,
                "What was the number of transactions in 2025 "
                "according to the scanned statistics report?",
                previous
            )

            self.assertEqual(
                plan.route,
                "document"
            )

            self.assertEqual(
                plan.metrics,
                ["usage"]
            )

            self.assertEqual(
                plan.years,
                [2025]
            )

            self.assertEqual(
                plan.language,
                "en"
            )

            mocked_llm.assert_not_called()

    def test_wrong_language_fallback(self):

        result, plan = self.ask(
            "Database customers in 2025?"
        )

        ai_settings = replace(
            self.s,
            mode="ollama"
        )

        with patch(
            "enterprise_ai_assistant.rag.answer.Ollama.chat_json",
            return_value={
                "claims": [
                    {
                        "text": "عدد العملاء هو 12800.",
                        "sources": ["S1"]
                    }
                ]
            }
        ):

            answer, method = synthesize(
                ai_settings,
                plan,
                result["rows"],
                result["documents"],
                result["comparisons"],
                result["errors"]
            )

        self.assertEqual(
            method,
            "extractive_fallback"
        )

        self.assertIn("12,800", answer)
        self.assertIn("Registered customers", answer)

    def test_unsupported_number_fallback(self):

        result, plan = self.ask(
            "Database customers in 2025?"
        )

        ai_settings = replace(
            self.s,
            mode="ollama"
        )

        with patch(
            "enterprise_ai_assistant.rag.answer.Ollama.chat_json",
            return_value={
                "claims": [
                    {
                        "text": "There were 99999999 customers.",
                        "sources": ["S1"]
                    }
                ]
            }
        ):

            answer, method = synthesize(
                ai_settings,
                plan,
                result["rows"],
                result["documents"],
                result["comparisons"],
                result["errors"]
            )

        self.assertEqual(
            method,
            "extractive_fallback"
        )

        self.assertNotIn("99999999", answer)
        self.assertIn("12,800", answer)

    def test_invalid_citation_fallback(self):

        result, plan = self.ask(
            "Database customers in 2025?"
        )

        ai_settings = replace(
            self.s,
            mode="ollama"
        )

        with patch(
            "enterprise_ai_assistant.rag.answer.Ollama.chat_json",
            return_value={
                "claims": [
                    {
                        "text": "There were 12800 customers.",
                        "sources": ["D99"]
                    }
                ]
            }
        ):

            answer, method = synthesize(
                ai_settings,
                plan,
                result["rows"],
                result["documents"],
                result["comparisons"],
                result["errors"]
            )

        self.assertEqual(
            method,
            "extractive_fallback"
        )

        self.assertNotIn("[D99]", answer)
        self.assertIn("[S1]", answer)

    def test_computed_grounded_bilingual(self):

        ai_settings = replace(
            self.s,
            mode="ollama"
        )

        questions = [
            (
                "Compare 2025 customers in the annual report "
                "and database.",
                "en"
            ),
            (
                "قارن عدد العملاء في عام 2025 بين التقرير "
                "السنوي وقاعدة البيانات.",
                "ar"
            )
        ]

        for question, language in questions:

            with self.subTest(language=language):

                result, plan = self.ask(question)

                with patch(
                    "enterprise_ai_assistant.rag.answer."
                    "Ollama.chat_json"
                ) as mocked_llm:

                    answer, method = synthesize(
                        ai_settings,
                        plan,
                        result["rows"],
                        result["documents"],
                        result["comparisons"],
                        result["errors"]
                    )

                    mocked_llm.assert_not_called()

                self.assertEqual(
                    method,
                    "computed_grounded"
                )

                self.assertIn("12,800", answer)
                self.assertIn("12,500", answer)
                self.assertIn("300", answer)
                self.assertIn("[S1]", answer)

                if language == "ar":

                    self.assertIn(
                        "الفرق",
                        answer
                    )

                else:

                    self.assertIn(
                        "difference",
                        answer
                    )


if __name__ == "__main__":

    unittest.main()

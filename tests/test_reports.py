"""Regression fixtures and bilingual report checks for fictional excerpts."""
import csv
import io
import json
import os
import sys
import unittest
from dataclasses import replace
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "mvp"))

from checker import (Rule, creator_rows, csv_bytes, deadline_type, filter_rows,
                     manual_details, parse, report, suggestion)
from extraction import extract

DEMO = json.loads((ROOT / "mvp/admissions-demo.json").read_text(encoding="utf-8"))
RULE = Rule("fall 2027", "2027-03-15", "2027-03-01")
ARABIC = [
    "نود تذكير جميع الطلبة الجدد الراغبين في الالتحاق ببرامج البكالوريوس للفصل الدراسي خريف ٢٠٢٧ بأن باب التقديم سيُغلق في العاشر من مارس ٢٠٢٧.",
    "نود تذكير جميع طلبة السنة الأولى الراغبين في الالتحاق ببرامج البكالوريوس للفصل الدراسي خريف ٢٠٢٧ بأن باب التقديم سيُغلق في العاشر من مارس ٢٠٢٧.",
    "نود تذكير جميع طلبة السنة الأولى الراغبين في الالتحاق ببرامج البكالوريوس للفصل الدراسي خريف ٢٠٢٧ بأن باب التقديم سيُغلق في الخامس عشر من مارس ٢٠٢٧.",
]


def review(texts, facts, mode="Rules only", confirmed=()):
    pages = [dict(page, text=t) for page, t in zip(DEMO["pages"], texts)]
    return report(pages, facts, RULE, confirmed, mode, DEMO["reference"]["url"])


def read_csv(rows):
    data = csv_bytes(rows)
    assert data.startswith(b"\xef\xbb\xbf")
    return list(csv.DictReader(io.StringIO(data.decode("utf-8-sig"))))


class ReportTests(unittest.TestCase):
    def check_arabic(self, mode):
        facts = extract(ARABIC, mode)
        rows = review(ARABIC, facts, mode)
        self.assertEqual([r["status"] for r in rows], ["Manual review", "Outdated", "Correct"])
        self.assertEqual([r["date"] for r in rows], ["2027-03-10", "2027-03-10", "2027-03-15"])
        self.assertEqual([r["quote"] for r in rows], ARABIC)
        manual, outdated, correct = rows
        self.assertEqual(manual["audience"], "unknown")
        self.assertEqual(deadline_type(manual), "Undergraduate admission · Fall 2027")
        self.assertEqual(manual_details(manual), ("Applicant category", RULE.admission))
        self.assertFalse(manual["approved"])
        self.assertIn("Confirm whether", manual["action"])
        self.assertNotIn("Change to", manual["action"])
        self.assertFalse(suggestion(manual))
        self.assertIn("١٥ مارس ٢٠٢٧", suggestion(outdated))
        self.assertFalse(suggestion(correct))
        for row in (read_csv(rows)[0], read_csv(creator_rows(rows))[0]):
            self.assertIn("2027-03-10", row.values())
            self.assertIn(ARABIC[0], row.values())
            self.assertNotIn("2027-03-15", [row.get("Approved date"), row.get("approved")])

    def test_arabic_examples(self):
        self.check_arabic("Rules only")

    @unittest.skipUnless(os.getenv("TEST_LOCAL_AI") == "1", "Optional MLX Arabic examples")
    def test_local_arabic_examples(self):
        self.check_arabic("Local AI")

    def test_do_not_invent_audience_or_approve_a_date(self):
        for t in [ARABIC[0], ARABIC[0].replace("الجدد", "المستجدين")]:
            claim = replace(parse(t), audience="first-year")
            row, = review([t], [claim], "OpenAI")
            self.assertEqual((row["status"], row["audience"], row["approved"]),
                             ("Manual review", "unknown", ""))
            self.assertEqual(row["date"], "2027-03-10")

    def test_independent_fields_and_invalid_claims(self):
        t = ARABIC[1]
        f = parse(t)
        for bad in (replace(f, date="2027-03-11"), replace(f, quote="طلبة السنة الأولى")):
            row, = review([t], [bad])
            self.assertEqual((row["date"], row["audience"], row["term"]), ("", "first-year", RULE.term))
            self.assertEqual(manual_details(row), ("Deadline", ""))
        row, = review([t], [replace(f, term="spring 2027")])
        self.assertEqual((row["date"], row["term"], row["approved"]), (f.date, "", ""))
        self.assertEqual(manual_details(row), ("Entry term", ""))
        row, = review([t], [replace(f, event="scholarship")])
        self.assertEqual((row["event"], row["term"], row["date"]), ("unknown", RULE.term, f.date))
        self.assertEqual(manual_details(row), ("Application type", ""))
        for bad in (None, replace(f, quote="invented")):
            row, = review([t], [bad])
            self.assertEqual((row["date"], row["quote"], row["term"]), ("", "", ""))
            self.assertEqual(manual_details(row), ("Source evidence", ""))

    def test_contradiction_or_other_audience(self):
        for t in [ARABIC[0] + " أو في ١٥ مارس ٢٠٢٧.", ARABIC[0].replace("العاشر من مارس ٢٠٢٧", "٤/٥/٢٠٢٧")]:
            row, = review([t], [replace(parse(t), date="2027-03-10", kind="deadline")])
            self.assertFalse(row["date"])
            self.assertFalse(manual_details(row)[1])
        t = "Transfer applications for fall 2027 are due by 10 March 2027."
        row, = review([t], [replace(parse(t), audience="other")])
        self.assertEqual(row["date"], "2027-03-10")
        self.assertFalse(manual_details(row)[1])

    def test_two_schemas_and_confirmation(self):
        texts = [p["text"] for p in DEMO["pages"]]
        facts = list(map(parse, texts))
        pending = review(texts, facts)
        self.assertEqual(len(filter_rows(pending, action_only=True)), 4)
        rows = review(texts, facts, confirmed={"E"})
        self.assertEqual([r["id"] for r in filter_rows(rows, action_only=True)], ["B", "C", "D"])
        self.assertEqual(len(filter_rows(rows, "Outdated", "ENGINEER")), 1)
        self.assertEqual(filter_rows(rows, query="1 مارس")[0]["id"], "C")
        self.assertEqual(len(filter_rows(rows, "Missing", "admission")), 1)
        audit = read_csv(rows)
        editor = read_csv(creator_rows(rows))
        self.assertEqual(list(audit[0]), "id title url text event audience term date quote kind approved status action mode calendar rule_term admission scholarship required".split())
        self.assertEqual(list(editor[0]), ["Page title", "Review status", "Action for editor",
                         "Deadline type", "Date on page", "Approved date", "Page URL",
                         "Reviewed excerpt", "Approved calendar"])
        self.assertEqual(editor[4]["Review status"], "Exception confirmed")
        self.assertEqual(editor[4]["Deadline type"], "First-year scholarship · Fall 2027")
        self.assertEqual(editor[4]["Date on page"], "2027-03-01")
        self.assertEqual(audit[4]["status"], "Confirmed")
        self.assertEqual(editor[2]["Reviewed excerpt"], audit[2]["quote"])
        self.assertEqual(editor[3]["Date on page"], "")
        self.assertIn("15 March 2027", suggestion(rows[1]))

    def test_both_files_escape_spreadsheet_formulas(self):
        row, = review([ARABIC[2]], [parse(ARABIC[2])])
        row.update(title="\t=1+2", url="   +sample", text="@formula", quote="-formula")
        for record in (read_csv([row])[0], read_csv(creator_rows([row]))[0]):
            for key in ("title", "url", "text", "quote", "Page title", "Page URL", "Reviewed excerpt"):
                if key in record:
                    self.assertTrue(record[key].startswith("'"))


class ExportSessionTests(unittest.TestCase):
    def test_no_requests_for_reporting_actions(self):
        from dataclasses import asdict
        from unittest.mock import patch

        from streamlit.testing.v1 import AppTest

        # Simulate completed extractions without any network calls.
        def fixture(text, key):
            return json.dumps(asdict(parse(text)), ensure_ascii=False)

        with patch.dict(os.environ, OPENAI_API_KEY="test-only"), \
                patch("extraction.cloud_answer", side_effect=fixture) as cloud:
            app = AppTest.from_file(str(ROOT / "mvp/app.py")).run()
            app.button[0].click().run()
            self.assertEqual(cloud.call_count, 5)
            self.assertEqual(len(app.get("download_button")), 2)
            app.button[2].click().run()
            self.assertEqual(app.session_state["confirmed"], {"E"})
            stamp = app.session_state["reviewed_at"]
            app.selectbox[1].select("Outdated").run()
            app.text_input[-1].set_value("مارس").run()
            app.checkbox[-1].check().run()
            self.assertEqual(len(app.get("download_button")), 2)
            self.assertEqual(app.session_state["reviewed_at"], stamp)
            self.assertEqual(app.session_state["cloud_runs"], 1)
            self.assertEqual(cloud.call_count, 5)
            self.assertFalse(app.exception)

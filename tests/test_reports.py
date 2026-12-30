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
                     manual_details, parse, proposed_edit, report, suggestion)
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
        self.assertEqual(suggestion(outdated), ARABIC[2])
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
        self.assertIn("the fifteenth of March 2027", suggestion(rows[1]))

    def test_both_files_escape_spreadsheet_formulas(self):
        row, = review([ARABIC[2]], [parse(ARABIC[2])])
        row.update(title="\t=1+2", url="   +sample", text="@formula", quote="-formula")
        for record in (read_csv([row])[0], read_csv(creator_rows([row]))[0]):
            for key in ("title", "url", "text", "quote", "Page title", "Page URL", "Reviewed excerpt"):
                if key in record:
                    self.assertTrue(record[key].startswith("'"))


class WordingTests(unittest.TestCase):
    def row(self, text, quote=None):
        fact = parse(text)
        if quote is not None:
            fact = replace(fact, quote=quote)
        return review([text], [fact])[0]

    def test_exact_demo_edits_and_recheck(self):
        texts = [p["text"] for p in DEMO["pages"]]
        rows = review(texts, list(map(parse, texts)), confirmed={"E"})
        expected = [
            "Applying to Engineering as a first-year student for fall 2027? Submit your application by the fifteenth of March 2027.",
            "آخر موعد لتقديم طلبات القبول في السنة الأولى من مرحلة البكالوريوس لفصل الخريف ٢٠٢٧ هو ١٥ مارس ٢٠٢٧.",
            "To apply for first-year admission in fall 2027, complete the application form and upload your official transcript. The application deadline is March 15, 2027.",
        ]
        before = csv_bytes(rows), csv_bytes(creator_rows(rows))
        edits = [proposed_edit(r) for r in rows[1:4]]
        self.assertEqual([e.corrected for e in edits], expected)
        self.assertEqual([e.original for e in edits], ["first", "١", ""])
        self.assertEqual([e.prefix + e.original + e.suffix for e in edits], texts[1:4])
        self.assertEqual(before, (csv_bytes(rows), csv_bytes(creator_rows(rows))))
        texts[1:4] = expected
        checked = review(texts, list(map(parse, texts)), confirmed={"E"})
        self.assertEqual([r["status"] for r in checked], ["Correct"] * 4 + ["Confirmed"])
        self.assertFalse(any(map(suggestion, checked)))

    def test_short_quote_replaces_only_the_verified_occurrence(self):
        heading = "Fall 2027 · First-year admission — Design & Engineering\nBriefing on 1 March 2027.\n"
        quote = "Submit the application by 1 March 2027."
        footer = " Keep a copy of form 1."
        row = self.row(heading + quote + footer, quote)
        self.assertEqual(suggestion(row), heading + "Submit the application by 15 March 2027." + footer)
        # With no unique evidence for which occurrence to update, leave both alone.
        self.assertIsNone(proposed_edit(self.row(row["text"])))
        self.assertIsNone(proposed_edit(self.row(row["text"], "1 March 2027")))
        different = self.row(heading.replace("1 March", "2 March") + quote, quote)
        self.assertEqual(different["status"], "Manual review")
        self.assertFalse(suggestion(different))

    def test_style_spacing_and_digits(self):
        prefix = "Fall 2027 · First-year applications due by "
        for original, target in [
            ("MARCH 1ST, 2027", "MARCH 15TH, 2027"),
            ("Mar. 2nd, 2027", "Mar. 15th, 2027"),
            ("the FIRST of March 2027", "the FIFTEENTH of March 2027"),
            ("2027-03-01", "2027-03-15"), ("03/20/2027", "03/15/2027"),
            ("20.03.2027", "15.03.2027"), ("۱ March ۲۰۲۷", "۱۵ March ۲۰۲۷"),
        ]:
            with self.subTest(original=original):
                self.assertEqual(suggestion(self.row(prefix + original)), prefix + target)
        text = "آخِر موعد لتقديم طلبات القبول في السنة الأولى لفصل الخريف ٢٠٢٧\nهو ١\u00a0  مارس ٢٠٢٧م."
        self.assertEqual(suggestion(self.row(text)), text.replace("١", "١٥"))
        row = self.row(prefix + "the Eighth of April 2026.")
        self.assertEqual(suggestion(row), prefix + "the Fifteenth of March 2027.")
        row = self.row(prefix + "2027-11-20")
        self.assertEqual(suggestion(dict(row, approved="2027-02-03")), prefix + "2027-02-03")

    def test_arabic_instructions_and_mixed_language(self):
        text = "للتقديم للقبول في السنة الأولى لفصل الخريف ٢٠٢٧، أكمل طلب القبول وأرفق كشف الدرجات."
        self.assertEqual(suggestion(self.row(text)), text + " آخر موعد لتقديم طلبات القبول هو ١٥ مارس ٢٠٢٧.")
        mixed = self.row(text + " Keep your receipt.")
        self.assertEqual(mixed["status"], "Missing")
        self.assertFalse(suggestion(mixed))

    def test_uncertain_or_inapplicable_edits(self):
        for date_text in ("Monday, 1 March 2027", "1 March 2027 (Monday)", "1–5 March 2027",
                          "03/04/2027", "04/04/2027"):
            row = self.row("First-year applications for fall 2027 are due by " + date_text)
            self.assertFalse(suggestion(row), date_text)
        for text in (ARABIC[0], DEMO["pages"][4]["text"]):
            self.assertFalse(suggestion(self.row(text)))
        row = self.row(DEMO["pages"][1]["text"])
        self.assertFalse(suggestion(dict(row, quote="not in the excerpt")))
        self.assertFalse(suggestion(dict(row, date="2027-03-02")))


class ExportSessionTests(unittest.TestCase):
    def test_manual_edit_instructions_keep_original_without_copyable_guess(self):
        from streamlit.testing.v1 import AppTest

        app = AppTest.from_file(str(ROOT / "mvp/workspace.py"))
        app.run().switch_page("deadlines.py")
        app.run()
        if app.radio:
            app.radio[0].set_value("Rules only").run()
        text = "First-year applications for fall 2027 are due Monday, 1 March 2027."
        app.text_area[0].set_value(text).run()
        app.button[0].click().run()
        self.assertFalse(app.exception)
        pane = next(e for e in app.expander if e.label == "Suggested wording · A")
        self.assertIn(text, pane.get("html")[0].proto.body)
        self.assertIn("Manual edit needed", pane.info[0].value)
        self.assertIn("15 Mar 2027", pane.info[0].value)
        self.assertFalse(pane.get("bidi_component"))

    def test_no_requests_for_reporting_actions(self):
        from dataclasses import asdict
        from unittest.mock import patch

        from streamlit.testing.v1 import AppTest

        # Simulate completed extractions without any network calls.
        def fixture(text, key):
            return json.dumps(asdict(parse(text)), ensure_ascii=False)

        with patch.dict(os.environ, OPENAI_API_KEY="test-only"), \
                patch("extraction.cloud_answer", side_effect=fixture) as cloud:
            app = AppTest.from_file(str(ROOT / "mvp/workspace.py"))
            app.run().switch_page("deadlines.py")
            app.run()
            app.button[0].click().run()
            self.assertEqual(cloud.call_count, 5)
            self.assertEqual(len(app.get("download_button")), 2)
            self.assertEqual([e.label for e in app.expander if e.label.startswith("Suggested wording")],
                             ["Suggested wording · B", "Suggested wording · C", "Suggested wording · D"])
            copy_buttons = [el for el in app.get("bidi_component") if el.proto.component_name == "mizan_copy"]
            self.assertEqual(len(copy_buttons), 3)
            self.assertEqual(app.session_state["cloud_runs"], 1)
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

"""Offline by default. Live API smoke test requires explicit opt-in."""
import json
import os
import sys
import unittest
from dataclasses import asdict, replace
from datetime import date
from pathlib import Path
from unittest.mock import Mock, patch

import requests
from streamlit.testing.v1 import AppTest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "mvp"))

from checker import Fact, Rule, calendar_term, compare, parse
from extraction import CLOUD_RUN_LIMIT, decode, extract

RULE = Rule("fall 2027", "2027-03-15", "2027-03-01")
EN = "Autumn semester 2027 • Freshman admissions\nForms must reach us by Mar. 15, 2027."
AR = "لطلاب السَّنة الأولى، خريف ٢٠٢٧\nتُقبل طلبات القبول حتى الخامس عشر من مارس ٢٠٢٧."
FACT = Fact("admission", "first-year", RULE.term, RULE.admission, EN, "deadline")


def response(text):
    data = json.dumps(asdict(replace(FACT, quote=text)), ensure_ascii=False)
    return {"status": "completed", "error": None, "output": [
        {"type": "reasoning", "summary": []},
        {"type": "message", "role": "assistant", "status": "completed",
         "content": [{"type": "output_text", "text": data}]}
    ]}


class SourceTests(unittest.TestCase):
    def test_calendar_input(self):
        for term in ("Fall 2027", "autumn 2027", "الخريف ۲۰۲۷", "خريف ٢٠٢٧"):
            self.assertEqual(calendar_term(term), "fall 2027")
        self.assertEqual(calendar_term("fall or spring 2027"), "")

    def test_exact_local_quote(self):
        line = " ".join(EN.split())
        data = json.dumps(asdict(replace(FACT, quote=line)))
        self.assertIsNone(decode(data, EN))
        self.assertEqual(decode(data, EN, local=True).quote, EN)
        self.assertIsNone(decode(data.replace("Forms", "Files"), EN, local=True))

    @unittest.skipUnless(os.getenv("TEST_LOCAL_AI") == "1", "Optional MLX wording test")
    def test_local_variations(self):
        texts = [EN, AR,
                 "Fall 2027 freshman admissions\nWe stop accepting forms after 15 March 2027.",
                 "القبول للسنة الأولى لفصل خريف ٢٠٢٧\nلن ننظر في أي طلب بعد ١٥ مارس ٢٠٢٧.",
                 "لطلبة السنة الأولى، الفصل الخريفي لعام ۲۰۲۷\nيُغلق باب التقديم في ١٥ آذار ٢٠٢٧م.",
                 "على طلاب السنة الأولى لخريف ٢٠٢٧ إرفاق نسخة من الشهادة مع طلب القبول."]
        facts = extract(texts, "Local AI")
        self.assertEqual([f.quote if f else None for f in facts], texts)
        self.assertEqual([compare(t, f, RULE)[0] for t, f in zip(texts, facts)],
                         ["Correct"] * 5 + ["Missing"])

    @unittest.skipUnless(os.getenv("TEST_LUNA_LIVE") == "1", "Optional billed Luna smoke test")
    def test_live_luna(self):
        key = os.getenv("OPENAI_API_KEY")
        self.assertTrue(bool(key), "The live test needs OPENAI_API_KEY in the environment.")
        issues = []
        facts = extract([EN, AR], "OpenAI", key, warn=issues.append)
        self.assertFalse(issues, str(issues))
        for t, f in zip([EN, AR], facts, strict=True):
            self.assertIsNotNone(f)
            self.assertIn(f.quote, t)
            self.assertEqual(compare(t, f, RULE)[0], "Correct")

    def test_named_dates_and_headings(self):
        for text in [EN, AR, "2027 Fall • 1st-year applicants\nFiles accepted through 15/03/2027.",
                     "لطلبة السنة الأولى، الفصل الخريفي لعام ۲۰۲۷\nيُغلق باب التقديم في ١٥ آذار ٢٠٢٧م.",
                     "First-year admissions – autumn intake 2027\nApply on or before March 15th, 2027."]:
            with self.subTest(text=text):
                self.assertEqual(compare(text, parse(text), RULE)[0], "Correct")
                fact = replace(FACT, quote=text.splitlines()[1])
                self.assertEqual(compare(text, fact, RULE)[0], "Correct")

    def test_ai_does_not_need_rules_only_verb(self):
        for text in ["Fall 2027 freshman admissions\nWe stop accepting forms after 15 March 2027.",
                     "القبول للسنة الأولى لفصل خريف ٢٠٢٧\nلن ننظر في أي طلب بعد ١٥ مارس ٢٠٢٧."]:
            self.assertEqual(parse(text).kind, "uncertain")
            fact = replace(FACT, quote=text.splitlines()[1])
            self.assertEqual(compare(text, fact, RULE)[0], "Correct")

    def test_evidence_and_conflicts(self):
        for text in [EN.replace("Freshman", "Graduate"), EN.replace("Autumn", "Spring"),
                     EN.replace("2027 •", "2028 •"), EN.replace("Freshman", "Transfer or freshman"),
                     EN + " Also due on 10 April 2027.", EN.replace("Mar. 15, 2027", "03/04/2027"),
                     EN.replace("Mar. 15, 2027", "31 February 2027"), EN.replace("admissions", "scholarships"),
                     EN.replace("admissions", "housing"), EN.replace("Mar. 15, 2027", "March 15"),
                     EN.replace("Mar. 15, 2027", "around 15 March 2027")]:
            with self.subTest(text=text):
                self.assertEqual(compare(text, replace(FACT, quote=text), RULE)[0], "Manual review")
        self.assertEqual(compare(EN, replace(FACT, quote="Forms"), RULE)[0], "Manual review")
        self.assertEqual(compare(EN, replace(FACT, date="", kind="instructions"), RULE)[0], "Manual review")

    def test_method_is_not_a_deadline(self):
        t = "First-year applicants for fall 2027 must submit a transcript through the portal."
        self.assertEqual(compare(t, parse(t), RULE)[0], "Missing")
        for extra in [" Deadline pending.", " Applications close in March.", " Due on 4/5."]:
            self.assertEqual(compare(t + extra, parse(t + extra), RULE)[0], "Manual review")

    def test_spelled_and_numeric_dates(self):
        for value, expected in [("the twenty-first of April 2027", "2027-04-21"),
                                ("١٧/٤/٢٠٢٧", "2027-04-17"), ("4/17/2027", "2027-04-17"),
                                ("۲۱ أغسطس ۲۰۲۷", "2027-08-21"), ("04.05.2027", "")]:
            self.assertEqual(parse(EN.replace("Mar. 15, 2027", value)).date, expected)


class LunaTests(unittest.TestCase):
    @patch("extraction.requests.post")
    def test_responses_payload_and_quotes(self, post):
        post.side_effect = [Mock(status_code=200, json=lambda: response(EN)),
                            Mock(status_code=200, json=lambda: response(AR))]
        facts = extract([EN, AR], "OpenAI", "test-only")
        for call, text, fact in zip(post.call_args_list, [EN, AR], facts, strict=True):
            self.assertEqual(call.args, ("https://api.openai.com/v1/responses",))
            self.assertFalse(call.kwargs["allow_redirects"])
            self.assertEqual(call.kwargs["headers"]["Authorization"], "Bearer test-only")
            body = call.kwargs["json"]
            self.assertEqual(body["model"], "gpt-6-luna")
            self.assertEqual(body["input"], text)
            self.assertEqual(body["reasoning"], {"effort": "low"})
            self.assertFalse(body["store"])
            self.assertNotIn("temperature", body)
            self.assertNotIn("response_format", body)
            self.assertNotIn(RULE.admission, body["instructions"])
            self.assertLessEqual(body["max_output_tokens"], 1536)
            fmt = body["text"]["format"]
            self.assertTrue(fmt["strict"])
            self.assertEqual(fmt["type"], "json_schema")
            self.assertFalse(fmt["schema"]["additionalProperties"])
            self.assertEqual(set(fmt["schema"]["required"]), set(asdict(FACT)))
            self.assertEqual(fact.quote, text)
            self.assertEqual(compare(text, fact, RULE)[0], "Correct")

    @patch("extraction.requests.post")
    def test_incomplete_refusal_or_bad_shape(self, post):
        for body in [None, {}, dict(response(AR), status="incomplete"),
                     dict(response(AR), output=[None]), dict(response(AR), output=[]),
                     dict(response(AR), output=response(AR)["output"] * 2),
                     dict(response(AR), output=[{"type": "message", "role": "assistant",
                                                 "content": [{"type": "refusal"}]}])]:
            post.return_value = Mock(status_code=200, json=lambda: body)
            self.assertEqual(extract([AR], "OpenAI", "test-only"), [None])
        for fields in [dict(asdict(FACT), kind="certain"), dict(asdict(FACT), extra=""),
                       dict(asdict(FACT), date="2027-02-30"), {"quote": EN}]:
            self.assertIsNone(decode(json.dumps(fields), EN))

    @patch("extraction.requests.post")
    def test_budget_errors_timeouts_no_retry_or_leak(self, post):
        for status, code, expected in [(429, "project_spend_limit_exceeded", "spending"),
                                       (429, "rate_limit_exceeded", "limiting"),
                                       (403, "forbidden", "access"), (500, "internal", "complete")]:
            post.reset_mock()
            post.return_value = Mock(status_code=status,
                                     json=lambda: {"error": {"code": code, "message": EN}})
            errors = []
            self.assertEqual(extract([EN, AR], "OpenAI", "test-only", warn=errors.append), [None, None])
            self.assertEqual(post.call_count, 1)
            self.assertIn(expected, errors[0])
            self.assertNotIn(EN, errors[0])
        post.side_effect = requests.Timeout(EN)
        errors = []
        self.assertEqual(extract([AR], "OpenAI", "test-only", warn=errors.append), [None])
        self.assertNotIn(EN, errors[0])

    @patch.dict(os.environ, OPENAI_API_KEY="test-only")
    @patch("extraction.requests.post")
    def test_budget_message_and_manual_review(self, post):
        post.return_value = Mock(status_code=429, json=lambda: {
            "error": {"code": "project_spend_limit_exceeded", "message": "private-upstream-details"}
        })
        app = AppTest.from_file(str(ROOT / "mvp/workspace.py"))
        app.query_params["view"] = "deadlines"
        app.run()
        app.button[0].click().run()
        self.assertEqual(post.call_count, 1)
        self.assertIn("spending", app.warning[0].value)
        self.assertNotIn("private-upstream-details", app.warning[0].value)
        self.assertEqual(app.session_state["facts"], [None] * 5)
        self.assertFalse(app.exception)

    @patch.dict(os.environ, OPENAI_API_KEY="test-only")
    @patch("extraction.requests.post")
    def test_session_reuse_limit_and_reset(self, post):
        def answer(url, **kwargs):
            return Mock(status_code=200, json=lambda: response(kwargs["json"]["input"]))

        post.side_effect = answer
        app = AppTest.from_file(str(ROOT / "mvp/workspace.py"))
        app.query_params["view"] = "deadlines"
        app.run()
        self.assertEqual(app.radio[0].value, "OpenAI")
        self.assertEqual(post.call_count, 0)
        app.button[0].click().run()
        self.assertEqual(post.call_count, 5)
        app.date_input[0].set_value(date(2027, 4, 3)).run()
        app.button[0].click().run()
        self.assertEqual(post.call_count, 5)
        app.text_area[0].set_value(EN).run()
        app.button[0].click().run()
        self.assertEqual(post.call_count, 6)
        app.session_state["cloud_runs"] = CLOUD_RUN_LIMIT
        app.button[1].click().run()
        app.button[0].click().run()
        self.assertEqual(post.call_count, 6)
        self.assertIn("limit reached", app.warning[0].value)
        self.assertFalse(app.exception)

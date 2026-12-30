"""Run from the project root with python -m unittest discover -s tests -v."""
import csv
import io
import json
import os
import sys
import unittest
from dataclasses import replace
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "mvp"))

from checker import Rule, compare, csv_bytes, parse, report
from extraction import LIMIT, decode, extract, messages

demo = json.loads((ROOT / "mvp/admissions-demo.json").read_text(encoding="utf-8"))
pages = demo["pages"]
texts = [p["text"] for p in pages]
rule = Rule("fall 2027", "2027-03-15", "2027-03-01")
fresh = "For fall 2027, first-year applications are due on 10 March 2027."
ambiguous = "Applications close on 04/05/2027"


def review(inputs, mode="Rules only", confirmed=()):
    facts = extract(inputs, mode)
    return [compare(t, f, rule, i in confirmed)[0] for i, (t, f) in enumerate(zip(inputs, facts))]


class ReviewTests(unittest.TestCase):
    def test_acceptance(self, mode="Rules only"):
        self.assertEqual(review(texts, mode),
                         ["Correct", "Outdated", "Outdated", "Missing", "Exception"])
        changes = texts.copy()
        changes[1] = changes[1].replace("the first of March", "15 March")
        self.assertEqual(review(changes, mode, [4]),
                         ["Correct", "Correct", "Outdated", "Missing", "Confirmed"])
        changes[2] = changes[2].replace("١ مارس", "١٥ مارس")
        changes[3] += " Submit your application by 15 March 2027."
        self.assertEqual(review(changes, mode, [4]), ["Correct"] * 4 + ["Confirmed"])
        f, a = extract([fresh, ambiguous], mode)
        self.assertEqual((f.date, f.quote), ("2027-03-10", fresh))
        self.assertEqual(compare(ambiguous, a, rule)[0], "Manual review")

    @unittest.skipUnless(os.getenv("TEST_LOCAL_AI") == "1", "Optional MLX test")
    def test_local_extraction(self):
        self.test_acceptance("Local AI")

    def test_fresh_formats(self):
        for value in ("21 April 2027", "April 21, 2027", "2027-04-21", "٢١ أبريل ٢٠٢٧"):
            f = parse(fresh.replace("10 March 2027", value))
            self.assertEqual(f.date, "2027-04-21")
        self.assertEqual(parse(texts[2]).date, "2027-03-01")

    def test_review_uncertainty_and_scope(self):
        for t in [ambiguous, fresh.replace("fall", "spring"), fresh.replace("first-year", "transfer"),
                  fresh.replace("10 March 2027", "04/05/2027"), fresh.replace("10 March", "31 February"),
                  fresh.replace("10 March", "around 10 March"), fresh + " Or by 3 May 2027.",
                  "First-year applications open in fall 2027.", texts[4].replace("1 March", "2 March"),
                  fresh.replace("fall 2027", "fall 2028"), fresh.replace("10 March 2027", "10 March")]:
            with self.subTest(t=t):
                self.assertEqual(compare(t, parse(t), rule)[0], "Manual review")

    def test_missing_optional_and_rule_edit(self):
        self.assertEqual(compare(texts[3], parse(texts[3]), replace(rule, required=False))[0], "Optional")
        self.assertEqual(compare(fresh, parse(fresh), replace(rule, admission="2027-03-10"))[0], "Correct")

    def test_fail_closed(self):
        fact = parse(fresh)
        for f in (None, replace(fact, quote="invented"), replace(fact, date=rule.admission),
                  replace(fact, kind="uncertain"), replace(fact, event="scholarship")):
            self.assertEqual(compare(fresh, f, rule)[0], "Manual review")
        for bad in ("{}", "[]", "broken", '{"quote":"invented"}', '{"date":99}'):
            self.assertIsNone(decode(bad, fresh))
        with patch("extraction.requests.post", side_effect=TimeoutError) as post:
            self.assertEqual(extract(texts, "OpenAI"), [None] * len(texts))
            post.assert_not_called()
        with patch("extraction.cloud_answer", side_effect=ValueError) as answer:
            self.assertEqual(extract(texts, "OpenAI", "dummy"), [None] * len(texts))
            self.assertEqual(answer.call_count, 1)

    def test_no_speculation_in_export(self):
        guessed = replace(parse(fresh), quote=ambiguous, term="spring 2027")
        row, = report([dict(pages[0], text=ambiguous)], [guessed], rule, set(), "Local AI", "example")
        self.assertEqual(row["quote"], ambiguous)
        self.assertEqual((row["term"], row["date"], row["kind"]), ("", "", "uncertain"))

    def test_limits_and_isolation(self):
        for bad in ([], [""], ["a" * (LIMIT + 1)], ["x"] * 7):
            with self.assertRaises(ValueError):
                extract(bad, "Rules only")
        payload = json.dumps(messages(fresh))
        self.assertNotIn(rule.admission, payload)
        self.assertNotIn(texts[0], payload)

    def test_export(self):
        rows = report(pages, list(map(parse, texts)), rule, {"E"}, "Rules only", "example")
        rows[0]["url"] = "  =1+1"
        data = list(csv.DictReader(io.StringIO(csv_bytes(rows).decode("utf-8-sig"))))
        self.assertTrue(data[0]["url"].startswith("'"))
        self.assertEqual(data[2]["quote"], texts[2])
        self.assertEqual(data[3]["date"], "")
        self.assertEqual((data[4]["status"], data[4]["approved"]), ("Confirmed", "2027-03-01"))

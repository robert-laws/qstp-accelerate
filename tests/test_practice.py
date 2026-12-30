"""The practice workspaces must not overwrite a demo review or call AI."""
import sys
import unittest
from datetime import date
from pathlib import Path
from unittest.mock import patch

from streamlit.testing.v1 import AppTest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "mvp"))
from practice import SAMPLES, compare_date


class PracticeTests(unittest.TestCase):
    def test_samples_and_manual_review(self):
        for sample in SAMPLES.values():
            for text in (sample.source, sample.comparison):
                self.assertEqual(compare_date(text, sample.reference)[0], "Dates match")
        ref = date(2027, 1, 21)
        self.assertEqual(compare_date("٢٠ يناير ٢٠٢٧", ref)[0], "Dates differ")
        for text in ("no date", "03/01/2027", "31 February 2027",
                     "21 January 2027 and 3 March 2027"):
            self.assertEqual(compare_date(text, ref)[0], "Check manually")

    def test_step_between_workspaces(self):
        app = AppTest.from_file(str(ROOT / "mvp/workspace.py"))
        app.run().switch_page("deadlines.py")
        app.run()
        if app.radio:
            app.radio[0].set_value("Rules only").run()
        app.button[0].click().run()
        app.button[2].click().run()
        stamp = app.session_state["reviewed_at"]
        with patch("extraction.cloud_answer", side_effect=AssertionError("unexpected AI request")):
            app.segmented_control[0].set_value("Real examples").run()
            self.assertFalse(app.exception)
            app.button[0].click().run()
            self.assertEqual(len(app.download_button), 1)
            app.text_area[0].set_value("20 January 2027").run()
            self.assertFalse(app.download_button)
            app.button[0].click().run()
            self.assertIn("Dates differ", " ".join(el.proto.body for el in app.get("html")))
            app.segmented_control[0].set_value("Start fresh").run()
            self.assertIsNone(app.date_input[0].value)
            self.assertEqual(app.text_area[0].value, "")
            app.date_input[0].set_value(date(2027, 1, 22)).run()
            app.text_area[0].set_value("٢٢ يناير ٢٠٢٧").run()
            app.button[0].click().run()
            self.assertIn("Dates match", " ".join(el.proto.body for el in app.get("html")))
            app.button[1].click().run()
            self.assertEqual(app.text_area[0].value, "")
            self.assertIsNone(app.date_input[0].value)
            self.assertFalse(app.download_button)
            app.segmented_control[0].set_value("Real examples").run()
            self.assertEqual(app.text_area[0].value, "20 January 2027")
            app.button[1].click().run()
            self.assertEqual(app.text_area[0].value, next(iter(SAMPLES.values())).comparison)
            app.segmented_control[0].set_value("University demo").run()
            self.assertFalse(app.exception)
            self.assertEqual(app.session_state["confirmed"], {"E"})
            self.assertEqual(app.session_state["reviewed_at"], stamp)
            self.assertEqual(len(app.download_button), 2)

"""Exercise the Streamlit editor without contacting a model provider."""
from datetime import date
from pathlib import Path
import unittest

from streamlit.testing.v1 import AppTest

APP = Path(__file__).resolve().parents[1] / "mvp/workspace.py"


class EditorTests(unittest.TestCase):
    def setUp(self):
        self.app = AppTest.from_file(str(APP))
        self.app.query_params["view"] = "deadlines"
        self.app.run()
        if self.app.radio:
            self.app.radio[0].set_value("Rules only").run()
        self.assertEqual(self.app.session_state["snapshot"][0], "Rules only")

    def confirm(self):
        self.app.button[0].click().run()
        self.assertEqual(self.app.button[2].label, "Confirm exception · E")
        self.app.button[2].click().run()
        self.assertEqual(self.app.session_state["confirmed"], {"E"})

    def test_decisions_expire(self):
        app = self.app
        self.confirm()
        app.selectbox[0].select_index(1).run()
        app.text_area[0].set_value("A new excerpt").run()
        self.assertEqual(app.session_state["confirmed"], {"E"})
        self.assertNotIn("facts", app.session_state)
        app.selectbox[0].select_index(4).run()
        app.text_area[0].set_value(app.text_area[0].value + " More information.").run()
        self.assertFalse(app.session_state["confirmed"])
        self.confirm()
        app.date_input[0].set_value(date(2027, 4, 12)).run()
        self.assertFalse(app.session_state["confirmed"])
        self.assertNotIn("facts", app.session_state)
        self.assertFalse(app.exception)

    def test_reload(self):
        app = self.app
        app.checkbox[0].uncheck().run()
        app.selectbox[0].select_index(5).run()
        app.text_area[0].set_value("New text").run()
        self.assertEqual(len(app.session_state["snapshot"][2]), 6)
        app.button[1].click().run()
        self.assertTrue(app.checkbox[0].value)
        self.assertEqual(len(app.session_state["snapshot"][2]), 5)
        self.assertEqual(app.selectbox[0].value, 0)
        self.assertFalse(app.exception)

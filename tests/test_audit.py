"""Exercise the public audit without issuing live requests."""
import json
import socket
import sys
import unittest
from datetime import date
from pathlib import Path
from unittest.mock import patch

from streamlit.testing.v1 import AppTest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "mvp"))
from public_pages import Page, Unavailable, crawl, parse_page, public_ip, public_url
from audit_engine import facts, inventory, sample_pages, semantic_review


class PublicPagesTests(unittest.TestCase):
    def test_address_policy(self):
        self.assertEqual(public_url("example.org/page#abc"),"https://example.org/page")
        self.assertEqual(public_url("http://example.org/"),"https://example.org/")
        for bad in ["127.0.0.1", "localhost", "http://0x7f000001", "https://[::1]",
                    "https://site.test:8080", "https://user@example.org/",
                    "ftp://example.org/", "example.org/?key=123", "example.org/logout",
                    "https://foo.local", "example.org/%2e%2e/private"]:
            with self.subTest(url=bad), self.assertRaises(Unavailable):
                public_url(bad)

    @patch("public_pages.socket.getaddrinfo")
    def test_all_dns_results_are_validated(self,resolver):
        def addr(ip):
            return (socket.AF_INET,socket.SOCK_STREAM,6,"",(ip,443))
        for ip in ["0.0.0.0","127.0.0.1","::1","10.1.1.4","192.168.1.2","169.254.169.254","224.0.0.1","::ffff:127.0.0.1"]:
            resolver.return_value=[addr("8.8.8.8"),addr(ip)]
            with self.subTest(ip=ip), self.assertRaises(Unavailable):
                public_ip("example.org")

    @patch("public_pages.time.sleep")
    @patch("public_pages.fetch")
    def test_restrictions_redirects_and_page_limit(self,fetch,_):
        def reply(url,*args):
            if url.endswith("robots.txt"):
                return 200,{},b"User-agent: *\nDisallow: /private\n"
            if url.endswith("/bounce"):
                return 302,{"Location":"https://private.invalid/path"},b""
            return 200,{"Content-Type":"text/html"},b"""<p>Information about our regular museum opening hours</p>
            <a href="/private">private</a><a href="/bounce">redirect</a><a href="https://other.org/">off site</a>
            <a href="/next">public</a><a href="/extra">extra</a>"""
        fetch.side_effect=reply
        pages,skipped=crawl("example.org",2)
        self.assertEqual([p.url for p in pages],["https://example.org/","https://example.org/next"])
        self.assertEqual(len(skipped),2)
        self.assertEqual([call.args[0].split(".org")[-1] for call in fetch.call_args_list],
                         ["/robots.txt","/","/bounce","/next"])

    def test_public_text_only(self):
        content=b'<script>ignored</script><form>ignored</form><p hidden>ignored</p><p>Entry fee: 35 QAR for visitors on weekends</p>'
        self.assertEqual(parse_page("https://example.org",content).lines,["Entry fee: 35 QAR for visitors on weekends"])


class InventoryTests(unittest.TestCase):
    def test_sample(self):
        result=inventory(sample_pages(),today=date(2026,12,1))
        self.assertEqual(len(result),15)
        self.assertEqual(len([e for e in result if e.status=="Possible conflict"]),2)
        self.assertEqual(len([e for e in result if e.status!="Inventory"]),5)
        self.assertTrue(any(e.related and "٤٠" in e.evidence for e in result))
        self.assertEqual(len(inventory(sample_pages(),["Fees"])),2)

    def test_comparable_prices_and_distinct_audiences(self):
        pages=[Page("a","A",["Entry fee: 50.00 QAR","Children: 10 QAR"],[]),
               Page("b","B",["رسوم الدخول: ٥٠ ريال قطري","Adults: 20 QAR"],[])]
        self.assertEqual([e.status for e in inventory(pages)],["Inventory"]*4)
        self.assertIn("Hours",dict(facts("ساعات العمل: ٠٩:٠٠–١٨:٠٠")))
        self.assertIn("Contact details",dict(facts("اتصل بنا: +974 4401 1111")))

    @patch("extraction.cloud_answer")
    def test_model_ids_must_point_to_matching_categories(self,answer):
        items=inventory([Page("a","A",["Visitors must check in before entry."],[]),
                         Page("b","B",["Visitors must skip check in."],[])])
        answer.return_value=json.dumps({"pairs":[{"first":0,"second":100},{"first":1,"second":0}]})
        semantic_review(items,"unused")
        self.assertEqual([e.status for e in items],["AI review","AI review"])
        self.assertEqual(items[0].evidence,items[1].text)


class AuditAppTests(unittest.TestCase):
    def test_root_displays_homepage_instead_of_audit(self):
        app = AppTest.from_file(str(ROOT / "mvp/workspace.py")).run()
        self.assertFalse(app.exception)
        self.assertTrue(any("./index.html" in el.proto.body for el in app.get("html")))
        self.assertFalse(app.pills)

    @patch("audit_ui.crawl")
    def test_live_search_review_exports(self,reader):
        reader.return_value=(sample_pages(),[])
        app=AppTest.from_file(str(ROOT/"mvp/workspace.py"))
        app.run().switch_page("audit.py")
        app.run()
        self.assertFalse(app.exception)
        self.assertFalse(app.pills)
        header = next(el.proto.body for el in app.get("html") if 'class="mizan-nav"' in el.proto.body)
        self.assertIn('aria-label="Mizan AI home"', header)
        self.assertIn('data-route="audit" aria-current="page"', header)
        self.assertEqual(header.count('href="./"'), 2)
        app.text_input[0].set_value("https://www.example.org").run()
        app.button[0].click().run()
        self.assertFalse(app.exception)
        self.assertEqual(len(app.download_button),2)
        app.text_input[1].set_value("40").run()
        self.assertTrue(any("رسوم" in e.proto.body for e in app.get("html") if not e.proto.unsafe_allow_javascript))
        next(b for b in app.button if b.label=="Mark reviewed").click().run()
        self.assertEqual(sum(e.reviewed for e in app.session_state["web_report"]["items"]),1)
        self.assertEqual(reader.call_count,1)
        self.assertFalse(app.exception)

    @patch("audit_ui.crawl")
    def test_navigation_preserves_audit_without_refetching(self, reader):
        reader.return_value = (sample_pages(), [])
        app = AppTest.from_file(str(ROOT / "mvp/workspace.py")).run()
        app.switch_page("audit.py").run()
        url = "https://www.example.org/visit"
        app.text_input[0].set_value(url).run()
        app.button[0].click().run()
        app.text_input[1].set_value("40").run()
        for page in ("sample", "deadlines", "home", "audit"):
            app.switch_page(page + ".py").run()
            self.assertFalse(app.exception)
            if page != "home":
                body = " ".join(el.proto.body for el in app.get("html"))
                self.assertIn(f'data-route="{page}" aria-current="page"', body)
        self.assertEqual(app.text_input[0].value, url)
        self.assertEqual(app.text_input[1].value, "40")
        self.assertEqual(len(app.download_button), 2)
        reader.assert_called_once()

    @patch("audit_ui.crawl")
    def test_scope_matches_settings_before_audit(self, reader):
        app = AppTest.from_file(str(ROOT / "mvp/workspace.py")).run()
        app.switch_page("audit.py").run()
        app.slider[0].set_value(1)
        app.multiselect[0].set_value(["Fees"]).run()
        self.assertFalse(app.exception)
        panel = next(el.proto.body for el in app.get("html") if "scope-count" in el.proto.body
                     and not el.proto.unsafe_allow_javascript)
        self.assertIn("Up to 1 page · 1 category", panel)
        self.assertEqual(panel.count('class="excluded"'), 7)
        self.assertEqual(panel.count('class="included"'), 1)
        reader.assert_not_called()

    def test_sample_deep_link(self):
        app=AppTest.from_file(str(ROOT/"mvp/workspace.py"))
        app.run().switch_page("sample.py")
        app.run()
        self.assertFalse(app.exception)
        self.assertTrue(any('data-route="sample" aria-current="page"' in e.proto.body for e in app.get("html")))
        self.assertEqual(len(app.download_button),2)

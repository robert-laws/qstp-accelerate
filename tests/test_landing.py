"""Check routing on the shared Streamlit and landing page server."""
import sys
import unittest
from pathlib import Path
from unittest.mock import AsyncMock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "mvp"))
from landing import LandingPage


class LandingTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.streamlit = AsyncMock()
        self.server = LandingPage(self.streamlit)

    async def request(self, path="/", query=b"", kind="http"):
        send = AsyncMock()
        scope = {"asgi": {"spec_version": "2.4"}, "type": kind, "path": path, "method": "GET", "query_string": query, "headers": []}
        await self.server(scope, AsyncMock(), send)
        return [call.args[0] for call in send.await_args_list]

    async def test_home_keeps_tools_on_same_origin(self):
        for path, query in [("/index.html", b""), ("/index.html", b"lang=ar")]:
            start, body = await self.request(path, query)
            self.assertEqual(start["status"], 200)
            for tool in ["audit", "sample", "deadlines"]:
                self.assertIn(f'href="./{tool}"'.encode(), body["body"])
        self.streamlit.assert_not_awaited()

    async def test_tool_and_internal_requests_reach_streamlit(self):
        await self.request("/")
        for view in [b"audit", b"sample", b"deadlines"]:
            await self.request("/" + view.decode())
        await self.request("/_stcore/health")
        await self.request("/_stcore/stream", kind="websocket")
        self.assertEqual(self.streamlit.await_count, 6)

    async def test_old_bookmarks_redirect_to_their_page(self):
        for view in [b"audit", b"sample", b"deadlines"]:
            start, _ = await self.request("/", b"view=" + view)
            self.assertEqual(start["status"], 307)
            self.assertEqual(dict(start["headers"])[b"location"], b"./" + view)
        await self.request("/", b"view=invalid")
        self.streamlit.assert_awaited_once()

    async def test_only_public_assets(self):
        for path in ["/style.css", "/site.js", "/assets/mark.svg"]:
            self.assertEqual((await self.request(path))[0]["status"], 200)
        self.assertEqual((await self.request("/assets/../../mvp/app.py"))[0]["status"], 404)
        self.streamlit.assert_not_awaited()

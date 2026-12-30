"""Register separate pages and route direct visits through Streamlit."""
from pathlib import Path

import streamlit as st

import audit
import deadlines
import home
import sample
from page_layout import tool_header

renderers = {
    "home": home.render, "audit": audit.render,
    "sample": sample.render, "deadlines": deadlines.render,
}
pages = {
    "home": st.Page("home.py", title="Home", default=True),
    "audit": st.Page("audit.py", title="Website audit", url_path="audit"),
    "sample": st.Page("sample.py", title="Sample audit", url_path="sample"),
    "deadlines": st.Page("deadlines.py", title="Deadline tools", url_path="deadlines"),
}
current = st.navigation(list(pages.values()), position="hidden")
direct = current.url_path or "home"

# Native page links handle standalone sessions. Community Cloud owns a
# second, outer address bar, so a component reports its history changes.
cloud_navigation = st.components.v2.component(
    "mizan_navigation", js=Path(__file__).with_name("cloud_navigation.js").read_text()
)
st.html("<style>.st-key-mizanRoutes{display:none}</style>")
with st.container(key="mizanRoutes"):
    for page in pages.values():
        st.page_link(page, label=page.title)
    navigation = cloud_navigation(key="site_history", on_route_change=lambda: None)

requested = navigation.get("route")
route = requested if isinstance(requested, str) and requested in pages else direct
title = pages[route].title
st.set_page_config(page_title="Mizan AI | Website content audits" if route == "home"
                   else f"{title} · Mizan AI", layout="wide")
if route != "home":
    tool_header(route, title)
if route == direct:
    current.run()
else:
    renderers[route]()

"""Streamlit owns route selection and browser history for all four pages."""
import streamlit as st

from page_layout import tool_header

pages = [
    st.Page("home.py", title="Home", default=True),
    st.Page("audit.py", title="Website audit", url_path="audit"),
    st.Page("sample.py", title="Sample audit", url_path="sample"),
    st.Page("deadlines.py", title="Deadline tools", url_path="deadlines"),
]
current = st.navigation(pages, position="hidden")
title = f"{current.title} · Mizan AI" if current.url_path else "Mizan AI | Website content audits"
st.set_page_config(page_title=title, layout="wide")
# The shared site header delegates plain clicks to these native page links.
# Streamlit can keep its session, browser history and Cloud host in sync.
st.html("<style>.st-key-mizanRoutes{display:none}</style>")
with st.container(key="mizanRoutes"):
    for page in pages:
        st.page_link(page, label=page.title)

if current.url_path:
    tool_header(current.url_path, current.title)
current.run()

"""Shared layout for the three tools. Only bundled markup is executable."""
import os
from pathlib import Path
from html import escape

import streamlit as st

from landing import DOCS, HOSTED_APP

HERE = Path(__file__).resolve().parent
DESCRIPTIONS = {
    "audit": "Check English and Arabic pages for conflicting facts, repeated text and outdated information.",
    "sample": "Compare ticket prices in English and Arabic, check the booking deadline and review repeated instructions.",
    "deadlines": "Check published dates against an approved calendar or compare a single notice.",
}


def api_key():
    try:
        key = os.getenv("OPENAI_API_KEY") or st.secrets.get("OPENAI_API_KEY")
    except FileNotFoundError:
        return None
    return key.strip() if isinstance(key, str) and key.strip() else None


def tool_header(route, title):
    # Use exactly the same brand, links and styling as the static homepage.
    html = (DOCS / "index.html").read_text(encoding="utf-8")
    header = html.split('<header class="mizan-nav">', 1)[1].split('<div class="bar-action">', 1)[0]
    header = header[header.index('<a class="mizan-brand"'):]
    header = header.replace(HOSTED_APP, "./").replace('href="#top"', 'href="./"')
    header = header.replace(' aria-current="page"', '').replace(
        f'data-route="{route}"', f'data-route="{route}" aria-current="page"'
    )
    css = (DOCS / "assets/header.css").read_text().replace("url(fonts/", "url(assets/fonts/")
    styles = (HERE / "tools.css").read_text(encoding="utf-8")
    leading, accent = title.rsplit(" ", 1)
    # Only trusted, bundled code executes. The current page label is text.
    st.html(f"""
    <style>{css}{styles}</style>
    <header class="mizan-nav"><div class="bar-inner">{header}
      <div class="bar-action"><button id="mz-guide-open" type="button"
        aria-haspopup="dialog">Take a tour</button></div>
    </div></header>
    <div class="mz title">
      <h1>{escape(leading)} <em>{escape(accent)}</em></h1>
      <p>{escape(DESCRIPTIONS[route])}</p>
    </div>
    """ + (HERE / "navigation.html").read_text() + (HERE / "walkthrough.html").read_text(),
    unsafe_allow_javascript=True)

"""Shared layout for the three tools. Only bundled markup is executable."""
import os
from pathlib import Path

import streamlit as st

from landing import DOCS, HOSTED_APP

HERE = Path(__file__).resolve().parent
DESCRIPTIONS = {
    "audit": "Find repeated, conflicting and outdated information on English and Arabic pages.",
    "sample": "Explore the findings from five fictional museum pages in English and Arabic.",
    "deadlines": "Compare published dates with an approved calendar or check a single notice.",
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
    st.html("""<style>
[data-testid="stMainBlockContainer"]{padding:calc(var(--mizan-bar) + 26px) max(5.6vw, (100% - 1280px)/2) 3rem;max-width:none}
[data-testid="stHeader"]{display:none}
[data-testid="stVerticalBlock"]{gap:.52rem}
[data-testid="stBaseButton-primary"]{background:#00695e;border-color:#00695e;color:white;font-weight:600}
[data-testid="stBaseButton-primary"]:hover{background:#084e49;border-color:#084e49}
textarea{unicode-bidi:plaintext;line-height:1.5!important}
.mz{--deep:#112f3b;--sub:#546868;--line:#dce5e3;color:var(--deep);overflow-wrap:anywhere}
.mz small,.mz .src{color:var(--sub);font-size:13px}
.st-key-auditFilters [role=radio]{min-height:40px}
.st-key-auditFilters [role=radio][aria-checked=true]{
 background:#e6f7f2 !important;color:#00685c!important;border-color:#409b8e!important;font-weight:650}
.st-key-auditFilters [role=radio]:hover{color:#00695e;border-color:#409b8e}
.mz .line,.mz .facts{display:flex;align-items:center;justify-content:space-between;gap:10px;flex-wrap:wrap}
.mz h1,.mz h2{color:inherit;font-family:inherit;letter-spacing:-.04em;padding:0;margin:0;line-height:1.18}
.mz h1{font-size:34px}.mz h2{font-size:21px}
.mz.title{padding:0 0 8px}.mz.title div{margin-top:6px;color:var(--sub)}
.mz .summary{background:#112f3b;color:white;display:flex;align-items:center;border-radius:12px;padding:12px 0}
.mz .stat{flex:1;padding:0 20px;border-left:1px solid #ffffff33;font-size:14px;color:#dfedeb}
.mz .stat:first-child{border:0}.mz .stat b{display:block;font-size:28px;line-height:1.2;color:white}
.mz .stat:nth-child(2) b{color:#ffd49e}
.mz.row{border-bottom:1px solid var(--line);padding:4px 0 10px}
.mz.row:last-child{margin:0}
.mz .pill{font-size:13px;font-weight:650;border-radius:6px;padding:3px 10px;background:#eef2f4;color:#35516b}
.mz .good{background:#e0f4ec;color:#07624c}.mz .bad{background:#ffebe2;color:#a33716}
.mz .check{background:#fff1ce;color:#815100}
.mz .quote{font-size:16px;line-height:1.38;margin:5px 0;white-space:pre-wrap}
.mz.comparison b{font-size:13px;color:var(--sub)}
.mz.comparison .quote{line-height:1.6;text-align:start}
.mz .original{padding-bottom:10px;border-bottom:1px solid var(--line)}
.mz mark{border-radius:3px;padding:1px 2px;font-weight:600}
.mz mark.removed{background:#ffebe2;color:#943812;text-decoration:line-through}
.mz mark.added{background:#cdf2e3;color:#075c46}
.mz .facts{font-size:13px;color:var(--sub)}.mz .facts b{color:var(--deep)}
.mz .uncertainty{background:#fff5da;color:#694200;border-left:3px solid #c78614;margin-top:9px;padding:8px 12px;font-size:14px}
.mz .letter{color:var(--sub);font-weight:500;margin-right:10px}
.mz .src{display:block;line-height:1.3}
@media(prefers-color-scheme:dark){.mz{--deep:inherit;--sub:inherit;--line:#88999877}}
@media(max-width:800px){[data-testid="stMainBlockContainer"]{padding:calc(var(--mizan-bar) + 22px) 4vw 2rem}.mz .stat{padding:0 8px;font-size:12px}}
</style>
<style>""" + css + """</style>
    <header class="mizan-nav"><div class="bar-inner">""" + header + """
      <div class="bar-action"><button id="mz-guide-open" type="button"
        aria-haspopup="dialog">Take a tour</button></div>
    </div></header>
    <div class="mz title"><h1>""" + title + """</h1>
    <div>""" + DESCRIPTIONS[route] + """</div></div>
    """ + (HERE / "navigation.html").read_text() + (HERE / "walkthrough.html").read_text(),
    unsafe_allow_javascript=True)

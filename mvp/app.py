"""Mizan AI • run with python -m streamlit run mvp/app.py"""
import base64
import json
import os
from datetime import date, datetime, timezone
from html import escape
from pathlib import Path

import streamlit as st

from checker import (Rule, calendar_term, creator_rows, csv_bytes, deadline_type,
                     filter_rows, manual_details, pretty, report, suggestion)
from extraction import CLOUD_RUN_LIMIT, LIMIT, MODEL, extract

HERE = Path(__file__).resolve().parent
demo = json.loads((HERE / "admissions-demo.json").read_text(encoding="utf-8"))
reference = demo["reference"]
st.set_page_config(page_title="Admissions review · Mizan AI", layout="wide")
state = st.session_state


def api_key():
    try:
        key = os.getenv("OPENAI_API_KEY") or st.secrets.get("OPENAI_API_KEY")
    except FileNotFoundError:
        return None
    return key.strip() if isinstance(key, str) and key.strip() else None


def run_cloud(texts):
    # Reuse only this session's current excerpts. Never cache failures.
    reused = state.cloud_facts
    pending = list(dict.fromkeys(t for t in texts if t not in reused))
    if pending:
        if state.cloud_runs >= CLOUD_RUN_LIMIT:
            st.warning("Cloud review limit reached for this session. Choose another extraction mode.")
            return
        state.cloud_runs += 1
        progress = st.empty()

        def update(i, count):
            progress.progress(i / count, text=f"GPT-6 Luna · Checking excerpt {i + 1} of {count}…")

        issues = []
        results = extract(pending, "OpenAI", key, progress=update, warn=issues.append)
        progress.empty()
        for text, fact in zip(pending, results, strict=True):
            if fact is not None:
                reused[text] = fact
        if issues:
            state.problem = issues[0]
        elif None in results:
            state.problem = "GPT-6 Luna returned an incomplete or unverifiable result."
    state.facts = [reused.get(text) for text in texts]
    state.reviewed_at = datetime.now(timezone.utc)


def reset():
    # Keep the cloud quota across demo resets.
    state.generation = state.get("generation", 0) + 1
    for k in ("pages", "facts", "snapshot", "confirmed", "problem", "cloud_facts", "reviewed_at"):
        state.pop(k, None)


def widget(name):
    return f"{state.get('generation', 0)}_{name}"


def save_page(i):
    state.pages[i]["text"] = state[widget(f"text_{i}")]


def confirm(page_id):
    state.confirmed.add(page_id)
    state.reviewed_at = datetime.now(timezone.utc)


if "pages" not in state:
    state.pages = demo["pages"] + [
        dict(id="F", title="New excerpt", url="Pasted text", text="")
    ]
    state.confirmed = set()
    state.setdefault("cloud_runs", 0)

key = api_key()
local = ((HERE / ".model-env/bin/python").exists()
         and (HERE / ".qwen/model.safetensors").is_file())
modes = (["OpenAI"] if key else []) + (["Local AI"] if local else []) + ["Rules only"]
mode_labels = {"OpenAI": "GPT-6 Luna", "Local AI": "Local AI", "Rules only": "Rules only"}

# Embed the logo so the app also runs without the separate website.
mark = base64.b64encode(b'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 40 40" fill="none" stroke-linecap="round" stroke-linejoin="round" stroke-width="3.6">
  <path d="M33 21v9a5 5 0 0 1-5 5H10a5 5 0 0 1-5-5V10a5 5 0 0 1 5-5h15" stroke="#112f3b"/>
  <path d="m13 18 7 7L36 8" stroke="#008472"/>
</svg>''').decode()
st.html("""
<style>
[data-testid="stMainBlockContainer"]{max-width:1420px;padding:1.4rem 3.5rem 3rem}
[data-testid="stHeader"]{background:transparent;height:0}
[data-testid="stVerticalBlock"]{gap:.52rem}
[data-testid="stBaseButton-primary"]{background:#00695e;border-color:#00695e;color:white;font-weight:600}
[data-testid="stBaseButton-primary"]:hover{background:#084e49;border-color:#084e49}
textarea{unicode-bidi:plaintext;line-height:1.5!important}
.mz{--deep:#112f3b;--sub:#546868;--line:#dce5e3;color:var(--deep);overflow-wrap:anywhere}
.mz small,.mz .src{color:var(--sub);font-size:13px}
.mz .name{font: bold 25px Georgia,serif;letter-spacing:-.8px}
.mz .logo{display:inline-block;vertical-align:middle;margin-right:10px;line-height:0}
.mz.top,.mz .line,.mz .facts{display:flex;align-items:center;justify-content:space-between;gap:10px;flex-wrap:wrap}
.mz.top{border-bottom:1px solid var(--line);padding:0 116px 10px 0;margin-bottom:6px}
.mz .tag{font-size:12px;letter-spacing:1.3px;text-transform:uppercase;font-weight:650;color:var(--sub)}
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
.mz .facts{font-size:13px;color:var(--sub)}.mz .facts b{color:var(--deep)}
.mz .uncertainty{background:#fff5da;color:#694200;border-left:3px solid #c78614;margin-top:9px;padding:8px 12px;font-size:14px}
.mz .letter{color:var(--sub);font-weight:500;margin-right:10px}
.mz .src{display:block;line-height:1.3}
@media(prefers-color-scheme:dark){.mz{--deep:inherit;--sub:inherit;--line:#88999877}}
@media(max-width:800px){[data-testid="stMainBlockContainer"]{padding:3.6rem 1rem}.mz .stat{padding:0 8px;font-size:12px}}
</style>
<div class="mz top">
<div class="name"><span class="logo"><img width="34" height="34" alt="" src="data:image/svg+xml;base64,""" + mark + """"></span>Mizan AI</div>
<span class="tag">Fictional university &nbsp; / &nbsp; English &amp; Arabic</span></div>
<div class="mz title"><h1>Admissions review</h1>
<div>Check application deadlines against the approved calendar. Confirm exceptions before sharing the report.</div></div>
""")

left, right = st.columns([.35, .65], gap="large")
with left:
    with st.container(border=True):
        st.html(f'<div class="mz"><h2>Approved calendar</h2><small>{escape(reference["url"])}</small></div>')
        term = st.text_input("First-year entry term", reference["term"], max_chars=30, key=widget("term"))
        a, b = st.columns(2)
        admission = a.date_input("Admission", date.fromisoformat(reference["deadline"]),
                                 format="DD/MM/YYYY", key=widget("admission"))
        scholarship = b.date_input("Scholarship", date.fromisoformat(reference["scholarship"]),
                                   format="DD/MM/YYYY", key=widget("scholarship"))
        required = st.checkbox("Require a date on instructions and checklists", True, key=widget("required"))
    with st.container(border=True):
        st.html('<div class="mz"><h2>Page editor</h2></div>')
        labels = [f'{p["id"]}  ·  {p["title"]}' for p in state.pages[:-1]] + ["＋ Paste new text"]
        selected = st.selectbox("Choose a page", range(len(labels)), key=widget("selection"),
                                format_func=labels.__getitem__, label_visibility="collapsed")
        page = state.pages[selected]
        if selected == 5:
            page["url"] = st.text_input("Source label", page["url"], max_chars=160, key=widget("url"))
        else:
            st.html(f'<div class="mz"><span class="src">{escape(page["url"])}</span></div>')
        st.text_area("Page excerpt", page["text"], key=widget(f"text_{selected}"),
                     on_change=save_page, args=(selected,), max_chars=LIMIT,
                     height=112, placeholder="Paste a fictional excerpt here…",
                     label_visibility="collapsed")
        if len(modes) > 1:
            mode = st.radio("Extraction", modes, horizontal=True, format_func=mode_labels.__getitem__,
                            label_visibility="collapsed")
        else:
            mode = "Rules only"
        st.caption({
            "Local AI": "Qwen runs on this Mac when you review. Use fictional text only.",
            "OpenAI": "Run review sends new or changed excerpts to OpenAI. Use fictional text only.",
            "Rules only": "Rules only · No AI calls. Use fictional text." + (
                "" if key else " Cloud AI requires a server key."),
        }[mode])
        if mode == "OpenAI":
            quota = st.empty()
        run = st.button("Run review", type="primary", icon=":material/play_arrow:", width="stretch")
    st.button("Reload fictional example", icon=":material/refresh:", on_click=reset, width="stretch")

pages = [p for p in state.pages if p["text"].strip()]
rule = Rule(calendar_term(term), str(admission), str(scholarship), required)
snapshot = (mode, rule, tuple((p["id"], p["text"], p["url"]) for p in pages))
if snapshot != state.get("snapshot"):
    previous = state.get("snapshot")
    if previous and previous[:2] == snapshot[:2]:
        state.confirmed.intersection_update(item[0] for item in snapshot[2] if item in previous[2])
    else:
        state.confirmed.clear()
    state.snapshot = snapshot
    state.pop("facts", None)
    state.pop("problem", None)

texts = [p["text"] for p in pages]
if mode == "OpenAI":
    current = state.get("cloud_facts", {})
    state.cloud_facts = {t: current[t] for t in texts if t in current}
else:
    state.pop("cloud_facts", None)

with right:
    valid = (admission and scholarship and rule.term
             and all(p["text"].strip() for p in state.pages[:5]))
    if not valid:
        st.warning("Enter a term such as fall 2027 or خريف ٢٠٢٧, both calendar dates and five nonempty excerpts.")
    elif run:
        state.pop("problem", None)
        if mode == "OpenAI":
            run_cloud(texts)
        else:
            with st.spinner(f"Checking {len(pages)} excerpts · {mode}…"):
                issues = []
                state.facts = extract(texts, mode, warn=issues.append)
                state.reviewed_at = datetime.now(timezone.utc)
                if issues:
                    state.problem = issues[0]

    if state.get("problem"):
        st.warning(state.problem + " Review unverified pages manually or select another mode.")

    if "facts" not in state and valid:
        st.html(f'<div class="mz"><h2>{len(pages)} excerpts ready for review</h2>'
                '<small>Run review to check the current text. Source labels are never fetched.</small></div>')
        for p in pages:
            st.html(f"""<div class="mz row"><b><span class="letter">{p['id']}</span>{escape(p['title'])}</b>
                <span class="src">{escape(p['url'])}</span>
                <div class="quote" dir="auto">{escape(p['text'])}</div></div>""")
    elif "facts" in state:
        label = f"OpenAI · {MODEL}" if mode == "OpenAI" else mode
        rows = report(pages, state.facts, rule, state.confirmed, label, reference["url"])
        edits = sum(r["status"] in ("Outdated", "Missing") for r in rows)
        pending = sum(r["status"] in ("Exception", "Manual review") for r in rows)
        page_label = "Pages supplied" if None in state.facts else "Pages checked"
        counts = [(len(rows), page_label), (edits, "Need edits"), (pending, "To review"),
                  (len(rows) - edits - pending, "No change")]
        stats = "".join(f'<div class="stat"><b>{n}</b>{label}</div>' for n, label in counts)
        st.html(f'<div class="mz"><div class="summary">{stats}</div></div>')
        with st.expander("Filter findings", icon=":material/filter_list:"):
            status_col, search_col = st.columns([2, 3])
            selected_status = status_col.selectbox(
                "Review status", [""] + sorted({r["status"] for r in rows}),
                format_func=lambda item: item or "All statuses", key=widget("status_filter")
            )
            query = search_col.text_input("Search title or content", max_chars=120,
                                          key=widget("search"))
        visible = filter_rows(rows, selected_status, query)
        if selected_status or query:
            st.caption(f"Showing {len(visible)} of {len(rows)} pages · Clear filters to see all findings.")
        for row in visible:
            status = row["status"]
            color = {"Correct": "good", "Confirmed": "good", "Missing": "check",
                     "Outdated": "bad", "Manual review": "check"}.get(status, "")
            manual = status == "Manual review"
            scope = deadline_type(row)
            issues, potential = manual_details(row) if manual else ("", "")
            observed = pretty(row["date"])
            approved = f'Approved <b>{pretty(row["approved"])}</b>'
            if potential:
                approved = f'Potentially applicable <b>{pretty(potential)}</b>'
            elif manual and not row["approved"]:
                approved = "Applicable deadline unverified"
            details = f'<span>Observed <b>{observed}</b> &nbsp; / &nbsp; {approved}</span>'
            action = escape(row["action"])
            if manual:
                if potential:
                    action = action.split(". ", 1)[0] + "."
                details += (f'</div><div class="uncertainty"><b>Verify · {escape(issues)}</b>'
                            f'<div>{action}</div>')
            else:
                details += f'<b>{action}</b>'
            st.html(f"""<div class="mz row">
                <div class="line"><b><span class="letter">{row['id']}</span><bdi>{escape(row['title'])}</bdi></b>
                <span class="pill {color}">{status}</span></div>
                <span class="src">{escape(row['url'])} &nbsp; · &nbsp; {escape(scope)}</span>
                <div class="quote" dir="auto">{escape(row['quote'] or row['text'])}</div>
                <div class="facts">{details}</div></div>""")
            if status == "Exception":
                st.button(f"Confirm exception · {row['id']}", on_click=confirm, args=(row["id"],))
            wording = suggestion(row)
            if wording:
                with st.expander(f"Suggested wording · {row['id']}"):
                    st.html(f'<div class="mz" dir="auto">{escape(wording)}</div>')
                    st.caption("Review this sentence in context before updating the excerpt.")

        st.html('<div class="mz"><h2>Reports</h2></div>')
        action_only = st.checkbox("Export only items requiring action", key=widget("action_only"),
                                  help="Include edits, manual checks and exceptions awaiting confirmation.")
        export_rows = filter_rows(rows, action_only=action_only)
        stamp = state.setdefault("reviewed_at", datetime.now(timezone.utc))
        st.caption(f"{len(export_rows)} of {len(rows)} pages in both reports · "
                   f"Reviewed {stamp:%d %b %Y, %H:%M:%S} UTC · Display filters do not affect downloads.")
        if export_rows:
            suffix = "action" if action_only else "all"
            filename = f"{suffix}-{stamp:%Y%m%dT%H%M%SZ}.csv"
            creator, audit = st.columns(2)
            creator.download_button("Download content creator report", csv_bytes(creator_rows(export_rows)),
                                    f"mizan-creator-{filename}", "text/csv", width="stretch",
                                    icon=":material/download:", on_click="ignore")
            audit.download_button("Download full audit report", csv_bytes(export_rows),
                                  f"mizan-audit-{filename}", "text/csv", width="stretch",
                                  icon=":material/download:", on_click="ignore")
        else:
            st.info("No items require action. Clear the checkbox to download the completed review.")
        st.caption(f"{label} · Review changes before publishing. This tool never edits a live page.")


if mode == "OpenAI":
    remaining = CLOUD_RUN_LIMIT - state.cloud_runs
    quota.caption(f"Cloud reviews left this session · {remaining} of {CLOUD_RUN_LIMIT}")

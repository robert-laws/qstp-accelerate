"""Interactive tools served by the Mizan AI launcher in app.py."""
import base64
import json
import os
from datetime import date, datetime, timezone
from html import escape
from pathlib import Path

import streamlit as st

if st.query_params.get("view") not in {"audit", "sample", "deadlines"}:
    st.set_page_config(page_title="Mizan AI | Website content audits", layout="wide")
    # Sync the public address through Streamlit's host, including after a
    # visitor selects the logo inside the Community Cloud frame.
    if st.query_params.get("lang") == "ar":
        st.query_params["lang"] = "ar"
    else:
        st.query_params.clear()
    # Start a real Streamlit session for Community Cloud, then display the
    # same static document served by GitHub Pages, with its CSS isolated.
    st.html("""
    <style>
      [data-testid="stHeader"]{display:none}
      [data-testid="stMainBlockContainer"]{padding:0;max-width:none}
      .mizan-home{display:block;width:100%;height:100dvh;border:0}
    </style>
    <script>
    (() => {
      const frame = document.createElement('iframe');
      frame.className = 'mizan-home';
      frame.title = 'Mizan AI homepage';
      // Navigate the Streamlit frame itself. Cloud restricts top-level
      // navigation, and only Streamlit can keep its outer address in sync.
      frame.addEventListener('load', () => {
        for (const link of frame.contentDocument.querySelectorAll('a[href^="./?view="]')) {
          link.addEventListener('click', event => {
            if (event.ctrlKey || event.metaKey || event.shiftKey || event.altKey) return;
            event.preventDefault();
            location.assign('./' + link.search);
          });
        }
      });
      const arabic = new URLSearchParams(location.search).get('lang') === 'ar';
      frame.src = arabic ? './index.html?lang=ar' : './index.html';
      document.currentScript.parentElement.append(frame);
    })();
    </script>
    """, unsafe_allow_javascript=True)
    st.stop()

from checker import (Rule, calendar_term, creator_rows, csv_bytes, deadline_type,
                     filter_rows, manual_details, pretty, proposed_edit, report)
from extraction import CLOUD_RUN_LIMIT, LIMIT, MODEL, extract
from practice import show_practice
from audit_ui import show_audit

HERE = Path(__file__).resolve().parent
demo = json.loads((HERE / "admissions-demo.json").read_text(encoding="utf-8"))
reference = demo["reference"]
st.set_page_config(page_title="Website audit · Mizan AI", layout="wide")
state = st.session_state


# Static client code only. Excerpts travel as data, never as executable markup.
copy_text = st.components.v2.component(
    "mizan_copy",
    html="""<button type="button">Copy corrected text</button>
            <span role="status" aria-live="polite"></span>""",
    css="""
    button {font:inherit;font-weight:600;font-size:14px;cursor:pointer;padding:8px 15px;
            background:#00695e;color:white;border:0;border-radius:7px}
    button:hover {background:#084e49}
    button:focus-visible {outline:2px solid currentColor;outline-offset:-4px}
    span {font-size:14px;margin-inline-start:10px}
    """,
    js="""
    export default function({parentElement, data}) {
        const button = parentElement.querySelector("button");
        const feedback = parentElement.querySelector("span");
        feedback.textContent = "";
        button.onclick = async () => {
            try {
                await navigator.clipboard.writeText(data.text);
                feedback.textContent = "Copied";
            } catch {
                feedback.textContent = "Clipboard unavailable. Select the proposed text above and copy it manually.";
            }
        };
    }
    """,
)


def show_suggestion(row):
    if row["status"] not in ("Outdated", "Missing"):
        return
    with st.expander(f"Suggested wording · {row['id']}"):
        edit = proposed_edit(row)
        if not edit:
            st.html(f'<div class="mz"><b>Original text</b>'
                    f'<div class="quote" dir="auto">{escape(row["text"])}</div></div>')
            approved = pretty(row["approved"])
            instruction = (f"Add a separate sentence giving the application deadline of {approved}."
                           if row["status"] == "Missing" else
                           f"Identify the application deadline and change only that date to {approved}.")
            st.info(f"Manual edit needed. {instruction} Keep all other dates and instructions "
                    "unchanged. Recheck the text before publication.")
            return
        prefix, suffix = escape(edit.prefix), escape(edit.suffix)
        old = f'<mark class="removed">{escape(edit.original)}</mark>' if edit.original else ""
        new = f'<mark class="added">{escape(edit.replacement)}</mark>'
        st.html(f"""<div class="mz comparison">
            <b>Original text</b>
            <div class="quote original" dir="auto">{prefix}{old}{suffix}</div>
            <b>Proposed corrected text</b>
            <div class="quote proposed" dir="auto">{prefix}{new}{suffix}</div>
            </div>""")
        copy_text(data={"text": edit.corrected}, key=widget(f"copy_{row['id']}"))
        st.caption("Review the proposed wording before publication. Copying does not change the page.")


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

# Routes entered from the public landing page. No URL triggers a crawl.
views={"audit":"Website audit","sample":"Sample audit","deadlines":"Deadline tools"}
route=st.query_params.get("view","audit")
# The only executable HTML contains the bundled walkthrough and a constant logo.
# Keep all user-entered text in separate, escaped, script-free calls.
mark = base64.b64encode(b'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 40 40" fill="none" stroke-linecap="round" stroke-linejoin="round" stroke-width="3.6">
  <path d="M33 21v9a5 5 0 0 1-5 5H10a5 5 0 0 1-5-5V10a5 5 0 0 1 5-5h15" stroke="#112f3b"/>
  <path d="m13 18 7 7L36 8" stroke="#008472"/>
</svg>''').decode()
st.html("""
<style>
[data-testid="stMainBlockContainer"]{max-width:1420px;padding:3.65rem 3.5rem 3rem}
[data-testid="stHeader"]{background:transparent;height:0}
[data-testid="stVerticalBlock"]{gap:.52rem}
[data-testid="stBaseButton-primary"]{background:#00695e;border-color:#00695e;color:white;font-weight:600}
[data-testid="stBaseButton-primary"]:hover{background:#084e49;border-color:#084e49}
textarea{unicode-bidi:plaintext;line-height:1.5!important}
.mz{--deep:#112f3b;--sub:#546868;--line:#dce5e3;color:var(--deep);overflow-wrap:anywhere}
.mz small,.mz .src{color:var(--sub);font-size:13px}
.mz a.name{font:750 26px/1.3 system-ui,sans-serif;letter-spacing:-1.3px;text-decoration:none;color:var(--deep)}
.mz .name b{color:#008472}
.mz a.tag:hover{background:#def4ef;color:#005649}
.mz.top a:focus-visible{outline:3px solid #008472;outline-offset:3px}
.st-key-auditNav [role=radio],.st-key-auditFilters [role=radio]{min-height:40px}
.st-key-auditNav [role=radio][aria-checked=true],.st-key-auditFilters [role=radio][aria-checked=true]{
 background:#e6f7f2 !important;color:#00685c!important;border-color:#409b8e!important;font-weight:650}
.st-key-auditNav [role=radio]:hover,.st-key-auditFilters [role=radio]:hover{color:#00695e;border-color:#409b8e}
.mz .logo{display:inline-block;vertical-align:middle;margin-right:10px;line-height:0}
.mz.top,.mz .line,.mz .facts{display:flex;align-items:center;justify-content:space-between;gap:10px;flex-wrap:wrap}
.mz.top{border-bottom:1px solid var(--line);padding:0 116px 10px 0;margin-bottom:6px}
.mz a.tag{display:inline-flex;align-items:center;min-height:42px;padding:0 14px;border:1px solid #97c6bb;border-radius:9px;font-size:14px;font-weight:650;color:var(--deep);text-decoration:none}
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
@media(max-width:800px){[data-testid="stMainBlockContainer"]{padding:3.6rem 1rem}.mz.top{padding-right:0}.mz .stat{padding:0 8px;font-size:12px}}
</style>
<div class="mz top">
<a href="./" target="_self" class="name" aria-label="Mizan AI home"><span class="logo"><img width="34" height="34" alt="" src="data:image/svg+xml;base64,""" + mark + """"></span>Mizan <b>AI</b></a>
<a href="./" target="_self" class="tag">← Back to home</a></div>
<div class="mz title"><div class="line"><h1>Website content audit</h1>
<button id="mz-guide-open" type="button" aria-haspopup="dialog">Take a tour</button></div>
<div>Find repeated, conflicting and outdated information on English and Arabic pages.</div></div>
""" + (HERE / "walkthrough.html").read_text(encoding="utf-8"), unsafe_allow_javascript=True)

view=st.pills("Tools", list(views.values()), default=views.get(route,views["audit"]),
              required=True, key="auditNav", label_visibility="collapsed", width="stretch")
active_route = next(slug for slug, label in views.items() if label == view)
if state.get("public_route") != active_route:
    st.query_params["view"] = active_route
    state.public_route = active_route
if view!="Deadline tools":
    show_audit(key,sample=view=="Sample audit")
    st.stop()

st.html('<div class="mz"><h2>Deadline tools</h2></div>')
st.caption("Use a fictional calendar for AI review, compare saved school examples or paste a single public notice.")
# Keep the three workspaces independent across Streamlit widget clean-up.
workspace = st.segmented_control(
    "Workspace", ["University demo", "Real examples", "Start fresh"],
    default="University demo", required=True, key="guideWorkspace",
    label_visibility="collapsed", width="stretch",
)
if workspace != "University demo":
    show_practice(blank=workspace == "Start fresh")
    st.stop()

left, right = st.columns([.35, .65], gap="large")
with left:
    with st.container(border=True, key="guideCalendar"):
        st.html(f'<div class="mz"><h2>Approved calendar</h2><small>Fictional university · {escape(reference["url"])}</small></div>')
        term = st.text_input("First-year entry term", reference["term"], max_chars=30, key=widget("term"), persist_state="page")
        a, b = st.columns(2)
        admission = a.date_input("Admission", date.fromisoformat(reference["deadline"]),
                                 format="DD/MM/YYYY", key=widget("admission"), persist_state="page")
        scholarship = b.date_input("Scholarship", date.fromisoformat(reference["scholarship"]),
                                   format="DD/MM/YYYY", key=widget("scholarship"), persist_state="page")
        required = st.checkbox("Require a date on instructions and checklists", True, key=widget("required"), persist_state="page")
    with st.container(border=True, key="guideEditor"):
        st.html('<div class="mz"><h2>Page editor</h2></div>')
        labels = [f'{p["id"]}  ·  {p["title"]}' for p in state.pages[:-1]] + ["＋ Paste new text"]
        selected = st.selectbox("Choose a page", range(len(labels)), key=widget("selection"), persist_state="page",
                                format_func=labels.__getitem__, label_visibility="collapsed")
        page = state.pages[selected]
        if selected == 5:
            page["url"] = st.text_input("Source label", page["url"], max_chars=160, key=widget("url"), persist_state="page")
        else:
            st.html(f'<div class="mz"><span class="src">{escape(page["url"])}</span></div>')
        st.text_area("Page excerpt", page["text"], key=widget(f"text_{selected}"), persist_state="page",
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
        run = st.button("Run review", type="primary", icon=":material/play_arrow:",
                        key="guideRun", width="stretch")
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
                format_func=lambda item: item or "All statuses", key=widget("status_filter"), persist_state="page"
            )
            query = search_col.text_input("Search title or content", max_chars=120,
                                          key=widget("search"), persist_state="page")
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
            show_suggestion(row)

        with st.container(key="guideDownloads"):
            st.html('<div class="mz guide-reports"><h2>Reports</h2></div>')
            action_only = st.checkbox("Export only items requiring action", key=widget("action_only"), persist_state="page",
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

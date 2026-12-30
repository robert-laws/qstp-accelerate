"""Live and sample audits use the same inventory, review and export controls."""
import time
from collections import Counter
from datetime import datetime, timezone
from html import escape as h
from urllib.parse import urlsplit

import requests
import streamlit as st

from audit_engine import CATEGORIES, LEVELS, inventory, sample_pages, semantic_review
from checker import csv_bytes, normalize
from extraction import CLOUD_RUN_LIMIT, CloudError
from public_pages import LIMIT, Unavailable, crawl, public_url

EXAMPLE = "https://www.lu.edu.qa/undergraduate.php"
CSS = """
<style>
.mz.audit-intro {padding:24px;border:1px solid #bbded7;border-radius:15px;background:linear-gradient(115deg,#effaf8,#d5f4ed);color:#103b43;margin-top:8px}
.mz.audit-intro h2{font-size:26px;margin-bottom:7px}
.mz .audit-note{font-size:15px;line-height:1.5;color:#365966}
.mz .audit-label{color:#00695e;font-size:13px;font-weight:650;margin-bottom:9px}
.mz .audit-badge{display:inline-block;font-size:13px;padding:4px 9px;border-radius:6px;background:#e6f6f3;color:#00675c;font-weight:600}
.mz .audit-badge.warn{background:#ffecdf;color:#95441c}
.mz .source-link{overflow-wrap:anywhere;color:inherit;font-size:14px;text-underline-offset:3px}
.mz .audit-quote{border-inline-start:3px solid #7ac3b5;margin:12px 0;padding:4px 12px;white-space:pre-wrap;font-size:17px}
.mz .audit-meta{font-size:13px;font-weight:600;color:var(--sub);margin-top:8px}
.mz .audit-compare{padding:12px 14px;background:#eff7f7;color:#153843;border-radius:8px;margin-bottom:12px}
.mz .audit-action{font-size:15px;line-height:1.55;margin:6px 0}
.mz .meter{display:flex;gap:4px;height:7px;margin:16px 0 8px}
.mz .meter span{background:#008472;border-radius:4px}
.mz .meter span:nth-child(2n){background:#59b9a7}
.mz .meter span:nth-child(3n){background:#2b657d}
.mz .meter span:nth-child(4n){background:#a2d0d4}
.mz .breakdown{font-size:14px;color:var(--sub);display:flex;gap:6px 16px;flex-wrap:wrap}
.mz .breakdown b{color:var(--deep)}
.st-key-auditInput,.st-key-auditOverview{margin-top:6px}
.st-key-auditInput [data-testid="stTextInput"] input{font-size:17px}
@media(max-width:580px){.mz.audit-intro{padding:17px}.mz.audit-intro h2{font-size:23px}.mz .summary{display:grid;grid-template-columns:1fr 1fr;gap:12px}.mz .stat:nth-child(3){border:0}}
</style>
"""


def new_report(pages, skipped, categories, origin):
    items=inventory(pages,categories)
    return dict(pages=pages, skipped=skipped, items=items, origin=origin,
                categories=list(categories), stamp=datetime.now(timezone.utc),
                ident=time.time_ns(), ai="")


def source_link(url, sample):
    label=h(url)
    return label if sample else f'<a class="source-link" href="{label}" target="_blank" rel="noopener noreferrer">{label} ↗</a>'


def render_entry(item, sample):
    badge="Reviewed" if item.reviewed else item.status
    tag="warn" if not item.reviewed and item.status!="Inventory" else ""
    related=""
    if item.related:
        related=f"""<div class="audit-compare"><b>Compare with</b> · {source_link(item.related,sample)}
          <div dir="auto">{h(item.evidence)}</div></div>"""
    st.html(f"""<div class="mz">
        <div class="line"><b>{h(item.category)} · {h(item.language)}</b>
        <span class="audit-badge {tag}">{h(badge)}</span></div>
        <div class="audit-meta" dir="auto">{h(item.title)}</div>{source_link(item.url,sample)}
        <div dir="auto" class="audit-quote">{h(item.text)}</div>{related}
        <div class="audit-action">{h(item.action)}</div></div>""")


def toggle(item):
    item.reviewed=not item.reviewed


def creator(item):
    return {"Category":item.category,"Page":item.url,"Language":item.language,"Finding":item.status,
            "Excerpt":item.text,"Compare with":item.related,"Related passage":item.evidence,"Suggested action":item.action}


def show_report(report, sample=False):
    items=report["items"]
    pages=report["pages"]
    uid="report_"+str(report["ident"])+"_"
    open_items=[e for e in items if e.status!="Inventory" and not e.reviewed]
    counts=Counter(e.category for e in items)
    heading="Sample audit · Fictional museum" if sample else "Results · "+urlsplit(report["origin"]).hostname
    with st.container(key="auditOverview"):
        st.html(f'<div class="mz"><h2>{h(heading)}</h2></div>')
        st.caption(f'{report["stamp"]:%d %b %Y · %H:%M UTC} · '+("Five fictional English and Arabic pages. No requests to a website or model." if sample else report["origin"]))
        stats=[(len(pages),"Pages read"),(len(items),"Inventory entries"),(len(open_items),"To review"),(len(counts),"Categories found")]
        cards="".join(f'<div class="stat"><b>{n}</b>{label}</div>' for n,label in stats)
        bars="".join(f'<span style="flex:{n}"></span>' for n in counts.values())
        labels="".join(f'<span>{cat} <b>{n}</b></span>' for cat,n in counts.items())
        st.html(f'<div class="mz"><div class="summary">{cards}</div><div class="meter">{bars}</div><div class="breakdown">{labels}</div></div>')
        if report["ai"]:
            st.info(report["ai"])
    with st.expander(f'Page coverage · {len(pages)} read · {len(report["skipped"])} skipped',expanded=bool(report["skipped"])):
        st.caption("Selected categories · "+", ".join(report["categories"]))
        for page in pages:
            st.html(f'<div class="mz"><b dir="auto">{h(page.title)}</b> · {len(page.lines)} text blocks<br>{source_link(page.url,sample)}</div>')
        for url,reason in report["skipped"]:
            st.text(f"{url} — {reason}")
        st.caption("First 600 readable blocks per page, up to 2,400 characters per block. A passage may appear under several categories. Repeated content includes shared templates.")
    if not items:
        st.info("No matching passages found. Check the page coverage or try a different section or category.")
        return
    with st.container(key="auditFilters"):
        mode=st.segmented_control("View",["Findings","Inventory","Reviewed"],
            default="Findings" if open_items else "Inventory",required=True,key=uid+"view",persist_state="session",label_visibility="collapsed")
        search,cat,lang,order=st.columns([3,2,1.35,1.65])
        query=normalize(search.text_input("Search",placeholder="Text, title or URL",max_chars=120,key=uid+"query",persist_state="session"))
        kind=cat.selectbox("Category",["All categories",*sorted(counts)],key=uid+"kind",persist_state="session")
        language=lang.selectbox("Language",["All",*sorted({e.language for e in items})],key=uid+"lang",persist_state="session")
        sort=order.selectbox("Sort by",["Priority","Category","Page"],key=uid+"sort",persist_state="session")
    visible=[(i,e) for i,e in enumerate(items) if
             (mode=="Inventory" or (mode=="Reviewed" and e.reviewed) or
              (mode=="Findings" and not e.reviewed and e.status!="Inventory"))
             and (kind=="All categories" or e.category==kind)
             and (language=="All" or e.language==language)
             and query in normalize(" ".join([e.text,e.title,e.url,e.value,e.category,e.status,e.evidence]))]
    visible.sort(key=lambda pair: {"Priority":LEVELS[pair[1].status],"Category":pair[1].category,"Page":pair[1].url}[sort])
    start=0
    if len(visible)>6:
        page=st.selectbox("Results page",range(1,(len(visible)+5)//6+1),key=uid+str((mode,kind,language,query,sort)),width=150)
        start=(page-1)*6
    st.caption(f"{len(visible)} matching entries · Each flagged passage counts once per category. Verify the source before editing.")
    if not visible:
        st.info("No entries in this view. Try Inventory or clear the filters.")
    for idx,item in visible[start:start+6]:
        with st.container(border=True):
            render_entry(item,sample)
            if item.status!="Inventory":
                st.button("Reopen finding" if item.reviewed else "Mark reviewed",key=f"{uid}review{idx}",
                          on_click=toggle,args=(item,),icon=":material/undo:" if item.reviewed else ":material/done:")
    with st.container(key="auditExports"):
        st.html('<div class="mz"><h2>Export reports</h2></div>')
        st.caption("The editor report includes all open findings. The inventory contains every entry, including reviewed items. Filters only affect the on-screen list.")
        a,b=st.columns(2)
        stamp=report["stamp"].strftime("%Y%m%dT%H%M%SZ")
        if open_items:
            a.download_button("Open findings CSV",csv_bytes([creator(e) for e in open_items]),
                              f"mizan-findings-{stamp}.csv","text/csv",on_click="ignore",width="stretch")
        else:
            a.caption("No open findings to export.")
        b.download_button("Full inventory CSV",csv_bytes([{**creator(e),"Page title":e.title,"Extracted value":e.value,
                          "Reviewed":"Yes" if e.reviewed else "No","Run UTC":stamp,"Audit":report["origin"]} for e in items]),
                          f"mizan-inventory-{stamp}.csv","text/csv",on_click="ignore",width="stretch")


def clear_audit():
    st.session_state.pop("web_report",None)
    st.session_state.pop("web_error",None)
    st.session_state["web_url"]=""


def try_example():
    clear_audit()
    st.session_state["web_url"]=EXAMPLE


def show_audit(key, sample=False):
    st.html(CSS)
    state=st.session_state
    if sample:
        if "sample_report" not in state:
            state.sample_report=new_report(sample_pages(),[],CATEGORIES,"Fictional museum")
        st.caption("Try comparing entry fees in English and Arabic. Review the expired booking notice and check whether repeated access instructions are intentional.")
        show_report(state.sample_report,True)
        st.button("Reset sample audit",on_click=lambda:state.pop("sample_report",None))
        return
    with st.container(border=True,key="auditInput"):
        raw=st.text_input("Public website URL",placeholder="https://www.example.org/visit",
                          key="web_url",max_chars=1800,persist_state="session")
        st.caption("Start with a public HTML page. Mizan follows links on the same site over HTTPS. Use a clean URL without query parameters.")
        with st.expander("Audit settings · pages and categories"):
            limit=st.slider("Maximum pages",1,LIMIT,LIMIT,key="web_limit",persist_state="session")
            categories=st.multiselect("Information to find",list(CATEGORIES),default=list(CATEGORIES),
                                      key="web_categories",persist_state="session")
            st.caption("English and Arabic are detected automatically. This preview skips sign-in areas, documents and content loaded by JavaScript.")
        ai=False
        if key:
            ai=st.checkbox("Add a GPT-6 Luna comparison of selected passages",value=False,key="web_ai")
            st.caption("Optional AI sends up to 24 short public passages to OpenAI. Leave off for rules only. Never submit private information.")
        else:
            st.caption("Rules only · AI comparison is unavailable on this server. No content goes to OpenAI.")
        a,b,c=st.columns([2,2,1])
        run=a.button("Run audit",type="primary",icon=":material/search:",width="stretch",key="auditRun")
        b.button("Use Lusail University URL",on_click=try_example,width="stretch")
        c.button("Clear",on_click=clear_audit,width="stretch")
    if run:
        state.pop("web_error",None)
        try:
            start=public_url(raw)
            if not categories:
                raise Unavailable("Select at least one category in Audit settings.")
            if time.monotonic()-state.get("web_last",-100)<8:
                raise Unavailable("Please wait a few seconds between live audits.")
            state.web_last=time.monotonic()
            loader=st.empty()
            def progress(n,url):
                loader.progress(n/limit,text=f"Reading page {n+1} of up to {limit}…")
            try:
                pages,skipped=crawl(start,limit,progress)
            finally:
                loader.empty()
            if not pages:
                raise Unavailable(skipped[0][1] if skipped else "No readable pages found.")
            report=new_report(pages,skipped,categories,start)
            report["limit"]=limit
            state.web_report=report
            if ai and key:
                if state.cloud_runs>=CLOUD_RUN_LIMIT:
                    report["ai"]="Session AI limit reached. Showing rule-based results."
                else:
                    state.cloud_runs+=1
                    with st.spinner("Comparing selected passages with GPT-6 Luna…"):
                        try:
                            report["ai"]=semantic_review(report["items"],key)
                        except (CloudError,requests.RequestException,ValueError,TypeError,KeyError):
                            report["ai"]="AI comparison unavailable. Showing rule-based results."
        except Unavailable as exc:
            state.web_error=str(exc)
    if "web_error" in state:
        st.warning(state.web_error+" Try a different public page or open Sample audit.")
    if "web_report" in state:
        saved=state.web_report
        try:
            changed=public_url(raw)!=saved["origin"]
        except Unavailable:
            changed=True
        if changed or categories!=saved["categories"] or limit!=saved.get("limit",limit):
            st.info("Showing the previous audit. Run again to apply your new URL or settings.")
        show_report(state.web_report)
    elif "web_error" not in state:
        st.html("""<div class="mz audit-intro"><div class="audit-label">WHAT THE AUDIT CHECKS</div>
        <h2>Find the facts visitors rely on</h2>
        <div class="audit-note">Search fees, opening hours, contacts, addresses, dates, requirements and services across up to five pages.
        Review possible conflicts, past deadlines and repeated passages with links to the source.</div></div>""")

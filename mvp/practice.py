"""Separate, rule-based date comparison for short public excerpts."""
from dataclasses import dataclass
from datetime import date
from html import escape

import streamlit as st

from checker import csv_bytes, dates, normalize, pretty


@dataclass(frozen=True)
class Sample:
    url: str
    reference: date
    source: str
    comparison: str
    label: str


DOHA = "https://www.dohacollege.com/admissions"
SAMPLES = {
    "Lusail University · Spring 2027 Fast Track": Sample(
        "https://www.lu.edu.qa/undergraduate.php", date(2027, 1, 21),
        "January 21, 2027 | Last day for Fast Track Admission",
        "٢١ يناير ٢٠٢٧ | آخر موعد للقبول السريع (Fast Track)",
        "Arabic version · digits localized",
    ),
    "Doha College · FS1 entry 2027–28": Sample(
        DOHA, date(2027, 1, 5), "Applications for FS1 will close on 5 January 2027.",
        "ينتهي التقديم لمرحلة FS1 في ٥ يناير ٢٠٢٧.", "Illustrative Arabic draft by Mizan",
    ),
    "Doha College · FS2 entry 2027–28": Sample(
        DOHA, date(2027, 1, 17), "Applications for FS2 will close on 17 January 2027.",
        "ينتهي التقديم لمرحلة FS2 في ١٧ يناير ٢٠٢٧.", "Illustrative Arabic draft by Mizan",
    ),
}


def compare_date(text, reference):
    candidates = dates(normalize(text))
    if len(candidates) != 1 or not candidates[0]:
        return "Check manually", "", "Use one clear date with a day, month and year."
    observed = candidates[0]
    if observed == reference.isoformat():
        return "Dates match", observed, "Confirm both excerpts refer to the same group and intake."
    return "Dates differ", observed, "Check the group and intake before changing the draft."


def clear_fields(prefix):
    for field in list(st.session_state):
        if field.startswith(prefix):
            del st.session_state[field]


def show_practice(*, blank):
    st.html('<div class="mz practice"><h2>' + (
        "Check your own deadline" if blank else "Compare published admissions dates"
    ) + '</h2></div>')
    if blank:
        st.caption("Copy a short, public deadline notice. Do not paste personal or confidential information.")
        title, sample, prefix = "", None, "practice_blank_"
    else:
        title = st.selectbox("Choose an admissions example", list(SAMPLES), key="practiceChoice", persist_state="session")
        sample = SAMPLES[title]
        prefix = f"practice_sample{list(SAMPLES).index(title)}_"
        st.caption("Saved public excerpts · 29 December 2026. Check the school’s site for current dates. "
                   "Draft changes here do not describe an error on the published site.")
    left, right = st.columns([.43, .57], gap="large")
    with left, st.container(border=True, key="guideSource"):
        st.html('<div class="mz"><h2>Reference deadline</h2></div>')
        if sample:
            st.markdown(f"[Open the original admissions page ↗]({sample.url})")
            st.write(sample.source)
            st.caption("This date is fixed for the example. Edit the comparison text to test a change.")
            reference, source = sample.reference, sample.url
            st.subheader(pretty(reference.isoformat()))
            if sample.url == DOHA:
                st.caption("FS1 and FS2 have different deadlines. Switch the example above to compare them.")
        else:
            source = st.text_input("Source name or URL (optional)", max_chars=200, key=prefix+"source", persist_state="session",
                                   placeholder="Public admissions calendar")
            reference = st.date_input("Approved deadline", value=None, format="DD/MM/YYYY", key=prefix+"date", persist_state="session")
            st.caption("Copy the date from an authoritative source. A URL is a label only.")
    with right, st.container(border=True, key="guideDraft"):
        st.html('<div class="mz"><h2>Text to check</h2></div>')
        text = st.text_area(sample.label if sample else "English or Arabic excerpt",
                            value=sample.comparison if sample else "", key=prefix+"text", persist_state="session",
                            height=108, max_chars=1000, placeholder="Paste one deadline, including the year.")
        if sample:
            st.caption("Try changing the day in this draft, then compare again.")
        run = st.button("Compare dates", type="primary", key="guideCompare", width="stretch")
        st.caption("Rules only. This check compares one written date. It does not crawl a site or send text to OpenAI.")
    snapshot = (text, reference, source)
    if st.session_state.get(prefix+"result") != snapshot:
        st.session_state.pop(prefix+"result", None)
    if run:
        if not reference or not text.strip():
            st.warning("Enter both the approved deadline and a short excerpt.")
        else:
            st.session_state[prefix+"result"] = snapshot
    if prefix+"result" in st.session_state:
        status, observed, advice = compare_date(text, reference)
        with st.container(border=True, key="guideComparison"):
            icon = "good" if status == "Dates match" else "check"
            st.html(f'<div class="mz"><div class="line"><h2>Comparison</h2>'
                    f'<span class="pill {icon}">{escape(status)}</span></div>'
                    f'<div class="quote" dir="auto">{escape(text)}</div>'
                    f'<div class="facts">Reference <b>{pretty(reference.isoformat())}</b> '
                    f'In the text <b>{pretty(observed) if observed else "Unverified"}</b></div></div>')
            st.write(advice)
            row = {"Example": title or "Custom", "Source label": source, "Reference": str(reference),
                   "Comparison text": text, "Observed": observed, "Finding": status, "Next step": advice}
            st.download_button("Download comparison CSV", csv_bytes([row]), "mizan-comparison.csv",
                               "text/csv", on_click="ignore")
    st.button("Clear this workspace" if blank else "Restore saved example", on_click=clear_fields,
              args=(prefix,), icon=":material/refresh:")

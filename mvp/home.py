"""Show the public landing page with its styles isolated from Streamlit."""
from pathlib import Path

import streamlit as st


def render():
    st.html("""
    <style>
      [data-testid="stHeader"]{display:none}
      [data-testid="stMainBlockContainer"]{padding:0;max-width:none}
      [data-testid="stVerticalBlock"]{gap:0}
      .mizan-home{display:block;width:100%;height:100dvh;border:0}
    </style>
    """ + Path(__file__).with_name("navigation.html").read_text(), unsafe_allow_javascript=True)


if __name__ == "__main__":
    render()

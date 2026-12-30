"""Review public pages only when the visitor requests an audit."""
import streamlit as st

from audit_ui import show_audit
from page_layout import api_key

st.session_state.setdefault("cloud_runs", 0)
show_audit(api_key())

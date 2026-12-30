"""Serve the Mizan landing page and interactive tools on one Streamlit origin."""
from pathlib import Path

import streamlit as st
from starlette.middleware import Middleware

from landing import LandingPage

app = st.App(
    Path(__file__).with_name("workspace.py").resolve(),
    middleware=[Middleware(LandingPage)],
)

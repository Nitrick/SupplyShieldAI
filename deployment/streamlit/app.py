from __future__ import annotations

import os
from urllib.parse import urlencode

import streamlit as st


def configured_api_base_url() -> str:
    try:
        secret_value = st.secrets.get("API_BASE_URL", "")
    except Exception:
        secret_value = ""

    value = str(secret_value or os.environ.get("API_BASE_URL", "")).strip()
    return value.rstrip("/")


st.set_page_config(
    page_title="SupplyShield AI",
    layout="wide",
    initial_sidebar_state="collapsed",
)
st.markdown(
    """
    <style>
      [data-testid="stHeader"], footer, #MainMenu { display: none; }
      .stApp, [data-testid="stAppViewContainer"] { background: #080f1c; }
      [data-testid="stMainBlockContainer"] {
        max-width: none;
        padding: 0;
      }
      iframe { border: 0; }
    </style>
    """,
    unsafe_allow_html=True,
)

api_base_url = configured_api_base_url()
if not api_base_url:
    st.error(
        "The demo API has not been configured. Add API_BASE_URL to this "
        "Streamlit app's protected secrets. It must be the public HTTPS API "
        "address ending in /api."
    )
    st.stop()

if not (
    api_base_url.startswith("https://")
    or api_base_url.startswith("http://localhost")
    or api_base_url.startswith("http://127.0.0.1")
):
    st.error("API_BASE_URL must use HTTPS for a hosted demo.")
    st.stop()

if not api_base_url.endswith("/api"):
    st.error("API_BASE_URL must end with /api.")
    st.stop()

api_origin = api_base_url[: -len("/api")]
query = urlencode({"api": api_base_url})
frontend_url = f"{api_origin}/frontend/index.html?{query}#/login"

st.iframe(frontend_url, height=980, scrolling=True, width="stretch")

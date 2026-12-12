"""LEADLIFT interface tokens: quiet canvas, high-contrast text and restrained blue."""
import streamlit as st


def apply_theme():
    st.markdown("""
    <style>
    :root { --ink:#17233b; --muted:#62718a; --canvas:#f5f7fb; --line:#e3e9f2; --brand:#174fc6; }
    .stApp { background:var(--canvas); color:var(--ink); }
    [data-testid="stHeader"] { background:rgba(245,247,251,.96); }
    [data-testid="stSidebar"] { background:#101b30; }
    [data-testid="stSidebar"] * { color:#edf3ff !important; }
    [data-testid="stSidebar"] [data-testid="stRadio"] label { padding:.4rem .55rem; border-radius:5px; }
    [data-testid="stSidebar"] [data-testid="stRadio"] label:hover { background:#263654; }
    h1,h2,h3 { color:var(--ink); letter-spacing:normal; }
    [data-testid="stMetric"] { padding:.45rem 0; }
    [data-testid="stMetricValue"] { color:var(--brand); font-weight:650; }
    [data-testid="stForm"], [data-testid="stExpander"] { background:transparent; border:0; }
    div.stButton > button[kind="primary"], div.stDownloadButton > button { background:var(--brand); border:0; border-radius:5px; font-weight:600; }
    div.stButton > button { border-radius:5px; }
    input, textarea, [data-baseweb="select"] > div { border-radius:5px !important; }
    [data-testid="stDataFrame"] { overflow:hidden; }
    [data-testid="stAlert"] { border-radius:5px; }
    @media(max-width:700px) { .block-container { padding:1rem .85rem 2rem; } [data-testid="stMetric"] { padding:.3rem 0; } h1 {font-size:1.8rem;} }
    </style>""",unsafe_allow_html=True)

"""LEADLIFT interface design tokens and responsive visual system."""
import streamlit as st


def apply_theme():
    st.markdown("""
    <style>
    :root { --ink:#17233b; --muted:#62718a; --surface:#fff; --canvas:#f5f7fb; --line:#e3e9f2; --brand:#174fc6; --brand-soft:#eaf0ff; --mint:#dff6ee; --coral:#fff0e9; }
    .stApp { background:var(--canvas); color:var(--ink); }
    [data-testid="stHeader"] { background:rgba(245,247,251,.9); }
    [data-testid="stSidebar"] { background:#101b30; }
    [data-testid="stSidebar"] * { color:#edf3ff !important; }
    [data-testid="stSidebar"] [data-testid="stRadio"] label { padding:.42rem .6rem; border-radius:.6rem; }
    [data-testid="stSidebar"] [data-testid="stRadio"] label:hover { background:#263654; }
    h1,h2,h3 { color:var(--ink); letter-spacing:-.025em; }
    [data-testid="stMetric"] { background:var(--surface); padding:1rem 1.15rem; border:1px solid var(--line); border-radius:14px; box-shadow:0 5px 16px rgba(31,53,91,.045); }
    [data-testid="stMetricValue"] { color:var(--brand); font-weight:720; }
    [data-testid="stForm"], [data-testid="stExpander"] { background:var(--surface); border:1px solid var(--line); border-radius:14px; }
    div.stButton > button[kind="primary"], div.stDownloadButton > button { background:var(--brand); border:0; border-radius:9px; font-weight:650; }
    div.stButton > button { border-radius:9px; }
    input, textarea, [data-baseweb="select"] > div { border-radius:9px !important; }
    [data-testid="stDataFrame"] { border:1px solid var(--line); border-radius:12px; overflow:hidden; }
    [data-testid="stAlert"] { border-radius:10px; }
    @media(max-width:700px) { .block-container { padding:1rem .85rem 2rem; } [data-testid="stMetric"] { padding:.7rem; } h1 {font-size:1.8rem;} }
    </style>""",unsafe_allow_html=True)

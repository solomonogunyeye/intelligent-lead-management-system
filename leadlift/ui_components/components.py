"""LEADLIFT — Reusable UI components.

Thin wrappers around Streamlit widgets with consistent Executive Blue styling.
No business logic — presentation only.
"""
from __future__ import annotations

import streamlit as st
from leadlift.models import InquiryStatus, InquirySource


def page_header(title: str, subtitle: str = "", action=None, action_label: str = "") -> None:
    """Render a consistent page header with optional primary action."""
    col1, col2 = st.columns([1, 1])
    with col1:
        st.title(title)
        if subtitle:
            st.caption(subtitle)
    with col2:
        if action and action_label:
            st.write("")
            if st.button(action_label, type="primary", key=f"page_header_action_{title.lower().replace(' ', '_')}"):
                action()


def empty_state(message: str, icon_svg: str | None = None) -> None:
    """Render an empty-state message with optional icon."""
    default_icon = """
<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round">
    <circle cx="12" cy="12" r="10"/>
    <line x1="12" y1="8" x2="12" y2="12"/>
    <line x1="12" y1="16" x2="12.01" y2="16"/>
</svg>
"""
    icon = icon_svg or default_icon
    st.markdown(
        f"""
<div class="leadlift-empty-state">
    {icon}
    <p>{message}</p>
</div>
""",
        unsafe_allow_html=True,
    )


def error_banner(message: str) -> None:
    """Render an error banner."""
    st.error(message)


def success_banner(message: str) -> None:
    """Render a success banner."""
    st.success(message)


def warning_banner(message: str) -> None:
    """Render a warning banner."""
    st.warning(message)


def info_banner(message: str) -> None:
    """Render an info banner."""
    st.info(message)


def status_badge(status: str) -> str:
    """Return a colored status badge HTML string."""
    status_lower = status.lower()
    if status_lower in ("new", "pending"):
        cls = "info"
    elif status_lower in ("contacted", "qualified", "proposal_sent", "in_progress"):
        cls = "warning"
    elif status_lower in ("won", "completed", "closed", "success"):
        cls = "success"
    elif status_lower in ("lost", "failed", "error", "rejected"):
        cls = "error"
    else:
        cls = "neutral"

    return f'<span class="leadlift-badge leadlift-badge-{cls}">{status}</span>'


def priority_indicator(score: float) -> str:
    """Return a priority indicator string with badge."""
    bounded = max(0.0, min(1.0, float(score)))
    if bounded >= 0.7:
        return f'<span class="leadlift-badge leadlift-badge-warning">High priority ({bounded:.2f})</span>'
    if bounded >= 0.4:
        return f'<span class="leadlift-badge leadlift-badge-info">Medium priority ({bounded:.2f})</span>'
    return f'<span class="leadlift-badge leadlift-badge-neutral">Low priority ({bounded:.2f})</span>'


def inquiry_summary_card(
    inquiry_id: str,
    customer_name: str | None,
    requested_service: str | None,
    source: str,
    status: str,
    priority: float,
) -> None:
    """Render a compact inquiry summary card."""
    st.markdown(
        f"""
<div style="
    background: var(--card-bg);
    border: 1px solid var(--card-border);
    border-radius: var(--radius-xl);
    padding: var(--card-padding);
    box-shadow: var(--shadow-xs);
">
    <div style="font-weight: 600; color: var(--text-primary); margin-bottom: var(--space-1);">
        {customer_name or 'Unknown'}
    </div>
    <div style="font-size: var(--size-sm); color: var(--text-secondary); margin-bottom: var(--space-2);">
        {requested_service or 'No service specified'}
    </div>
    <div style="display: flex; flex-wrap: wrap; gap: var(--space-2); align-items: center; font-size: var(--size-xs);">
        <span style="color: var(--text-muted);">Source: {source}</span>
        {status_badge(status)}
        {priority_indicator(priority)}
    </div>
</div>
""",
        unsafe_allow_html=True,
    )


def render_sign_in_page(auth) -> None:
    """Render the redesigned professional sign-in page."""
    theme_mode = st.session_state.get("leadlift_theme", "light")
    is_dark = theme_mode == "dark"

    st.markdown("""
<style>
/* Sign-in page specific styles */
.stApp:has(#leadlift-signin-title) [data-testid="stMainBlockContainer"] {
    max-width: 100% !important;
    padding: 0 !important;
}

.stApp:has(#leadlift-signin-title) [data-testid="stSidebar"] {
    display: none !important;
}

.stApp:has(#leadlift-signin-title) [data-testid="stHeader"] {
    display: none !important;
}

/* Split screen layout */
.leadlift-signin-split {
    display: grid;
    grid-template-columns: 1fr 1fr;
    min-height: 100vh;
}

.leadlift-signin-brand {
    background: var(--sidebar-bg);
    color: var(--sidebar-text);
    display: flex;
    flex-direction: column;
    justify-content: center;
    padding: var(--space-12) var(--space-10);
    position: relative;
    overflow: hidden;
}

.leadlift-signin-brand::before {
    content: "";
    position: absolute;
    top: -50%;
    right: -50%;
    width: 100%;
    height: 200%;
    background: radial-gradient(ellipse at center, var(--brand-light-blue) 0%, transparent 70%);
    opacity: 0.15;
    pointer-events: none;
}

.leadlift-signin-brand::after {
    content: "";
    position: absolute;
    bottom: -30%;
    left: -30%;
    width: 80%;
    height: 80%;
    border: 1px solid var(--brand-blue-border);
    border-radius: 50%;
    opacity: 0.08;
    pointer-events: none;
}

.leadlift-signin-logo {
    position: relative;
    z-index: 1;
    margin-bottom: var(--space-8);
}

.leadlift-signin-logo svg {
    width: 48px;
    height: 48px;
}

.leadlift-signin-headline {
    position: relative;
    z-index: 1;
    font-size: var(--size-3xl);
    font-weight: var(--weight-bold);
    line-height: var(--line-tight);
    margin: 0 0 var(--space-4);
    color: #FFFFFF;
}

.leadlift-signin-subtext {
    position: relative;
    z-index: 1;
    font-size: var(--size-md);
    line-height: var(--line-relaxed);
    color: var(--sidebar-text-muted);
    max-width: 400px;
    margin: 0;
}

.leadlift-signin-form-wrapper {
    background: var(--surface-app-bg);
    display: flex;
    align-items: center;
    justify-content: center;
    padding: var(--space-10);
}

.leadlift-signin-card {
    width: 100%;
    max-width: 420px;
    background: var(--surface-primary);
    border: 1px solid var(--card-border);
    border-radius: var(--radius-2xl);
    padding: var(--space-10);
    box-shadow: var(--shadow-lg);
}

.leadlift-signin-card h2 {
    margin: 0 0 var(--space-1);
    font-size: var(--size-2xl);
    color: var(--text-primary);
}

.leadlift-signin-card .subtitle {
    margin: 0 0 var(--space-8);
    color: var(--text-secondary);
    font-size: var(--size-md);
}

.leadlift-signin-card .stForm {
    border: none !important;
    background: transparent !important;
    padding: 0 !important;
    box-shadow: none !important;
}

.leadlift-signin-card .stTextInput > div > div > input {
    height: 48px !important;
    font-size: var(--size-md) !important;
}

.leadlift-signin-card .stCheckbox {
    margin-bottom: var(--space-4);
}

.leadlift-signin-card .stCheckbox label {
    font-size: var(--size-sm) !important;
    color: var(--text-secondary) !important;
}

.leadlift-signin-card button[kind="primaryFormSubmit"] {
    height: 48px !important;
    font-size: var(--size-md) !important;
    font-weight: var(--weight-semibold) !important;
    border-radius: var(--radius-md) !important;
    margin-top: var(--space-2);
}

.leadlift-signin-footer {
    margin-top: var(--space-6);
    text-align: center;
    font-size: var(--size-sm);
    color: var(--text-muted);
}

@media (max-width: 1023px) {
    .leadlift-signin-split {
        grid-template-columns: 1fr;
    }
    .leadlift-signin-brand {
        min-height: 300px;
        padding: var(--space-8) var(--space-6);
    }
    .leadlift-signin-form-wrapper {
        padding: var(--space-6) var(--space-4);
    }
    .leadlift-signin-card {
        padding: var(--space-6);
    }
}
</style>
""", unsafe_allow_html=True)

    # Brand side SVG logo
    logo_svg = """
<svg viewBox="0 0 48 48" fill="none" xmlns="http://www.w3.org/2000/svg">
    <rect width="48" height="48" rx="10" fill="var(--brand-professional-blue)"/>
    <path d="M14 28V16C14 14.3431 15.3431 13 17 13H31C32.6569 13 34 14.3431 34 16V28C34 29.6569 32.6569 31 31 31H17C15.3431 31 14 29.6569 14 28Z" stroke="white" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round"/>
    <path d="M14 22H34" stroke="white" stroke-width="2" stroke-linecap="round"/>
    <circle cx="24" cy="36" r="2" fill="white"/>
</svg>
"""

    st.markdown(
        f"""
<div class="leadlift-signin-split">
    <div class="leadlift-signin-brand">
        <div class="leadlift-signin-logo">{logo_svg}</div>
        <h1 class="leadlift-signin-headline">LEADLIFT</h1>
        <p class="leadlift-signin-subtext">Intelligent lead management for your business. Capture, qualify, and convert inquiries with confidence.</p>
    </div>
    <div class="leadlift-signin-form-wrapper">
        <div class="leadlift-signin-card" id="leadlift-signin-title">
            <h2>Welcome back</h2>
            <p class="subtitle">Sign in to your local LEADLIFT workspace. Your credentials are verified using the operating-system credential store.</p>
""",
        unsafe_allow_html=True,
    )

    show_password = st.checkbox("Show password", key="leadlift_show_password")
    with st.form("leadlift_login_form", clear_on_submit=False):
        username = st.text_input("Username", max_chars=128, autocomplete="username")
        password = st.text_input(
            "Password",
            type="default" if show_password else "password",
            max_chars=1024,
            autocomplete="current-password",
        )
        submitted = st.form_submit_button("Sign in", type="primary", width="stretch")

    if submitted and not st.session_state.get("leadlift_authenticating", False):
        st.session_state["leadlift_authenticating"] = True
        try:
            with st.spinner("Verifying sign-in…"):
                accepted = auth.login(username, password) is True
        except Exception:
            accepted = False
        finally:
            st.session_state["leadlift_authenticating"] = False
        if accepted:
            st.rerun()
        st.error("Sign-in failed. Check the credentials and OS keyring availability.", icon="⚠️")

    st.markdown(
        '<div class="leadlift-signin-footer">First time here? Provision the local administrator from PowerShell with <code>python run.py create-admin</code>.</div>',
        unsafe_allow_html=True,
    )

    st.markdown(
        "<div style='text-align:center;color:var(--text-muted);font-size:var(--size-sm);margin-top:var(--space-4)'>LEADLIFT · Local client workspace</div>",
        unsafe_allow_html=True,
    )

    st.markdown("</div></div></div>", unsafe_allow_html=True)
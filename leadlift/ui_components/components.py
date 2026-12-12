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
    """Render the redesigned professional sign-in page using st.form for proper button placement."""
    theme_mode = st.session_state.get("leadlift_theme", "light")
    is_dark = theme_mode == "dark"

    st.markdown("""
<style>
/* Sign-in page specific styles */
.stApp:has(#leadlift-signin-root) [data-testid="stMainBlockContainer"] {
    max-width: 100% !important;
    padding: 0 !important;
}

.stApp:has(#leadlift-signin-root) [data-testid="stSidebar"] {
    display: none !important;
}

.stApp:has(#leadlift-signin-root) [data-testid="stHeader"] {
    display: none !important;
}

/* Aggressively remove all padding for login page */
.stApp:has(#leadlift-signin-root) .main {
    padding: 0 !important;
    max-width: 100% !important;
}

.stApp:has(#leadlift-signin-root) .block-container {
    padding: 0 !important;
    max-width: 100% !important;
}

.stApp:has(#leadlift-signin-root) .stApp > div:first-child {
    padding: 0 !important;
}

/* Sign-in page layout - flex column to push form to top */
.leadlift-signin-page {
    min-height: 100vh;
    background: var(--surface-app-bg);
    padding: 0;
    display: flex;
    flex-direction: column;
    align-items: center;
    justify-content: flex-start;
    padding-top: 10vh;
    padding-bottom: var(--space-8);
    padding-left: var(--space-4);
    padding-right: var(--space-4);
}

/* Style the stForm as the card */
.stApp:has(#leadlift-signin-root) .stForm {
    width: 100%;
    max-width: 440px;
    background: var(--surface-primary);
    border: 1px solid var(--card-border);
    border-radius: var(--radius-2xl);
    padding: var(--space-8);
    box-shadow: var(--shadow-lg);
    margin-top: 0;
    flex-shrink: 0;
}

/* Style form submit button */
.stApp:has(#leadlift-signin-root) .stForm button[data-testid="stBaseButton-primary"] {
    width: 100%;
    height: 44px !important;
    font-size: var(--size-md) !important;
    font-weight: var(--weight-semibold) !important;
    border-radius: var(--radius-md) !important;
    background: var(--btn-primary-bg) !important;
    color: var(--btn-primary-text) !important;
    border: 1px solid var(--btn-primary-bg) !important;
    margin-top: var(--space-2) !important;
    transition: background-color var(--transition-fast), border-color var(--transition-fast) !important;
}
.stApp:has(#leadlift-signin-root) .stForm button[data-testid="stBaseButton-primary"]:hover {
    background: var(--btn-primary-hover) !important;
    border-color: var(--btn-primary-hover) !important;
}
.stApp:has(#leadlift-signin-root) .stForm button[data-testid="stBaseButton-primary"]:focus-visible {
    outline: none;
    box-shadow: 0 0 0 3px var(--btn-primary-focus-ring);
}

/* Form elements inside stForm */
.stApp:has(#leadlift-signin-root) .stForm .stTextInput > div > div > input {
    height: 44px !important;
    font-size: var(--size-md) !important;
    padding: 0 var(--space-3) !important;
    border-radius: var(--radius-md) !important;
    border: 1px solid var(--input-border) !important;
    background: var(--input-bg) !important;
    color: var(--input-text) !important;
    transition: border-color var(--transition-fast), box-shadow var(--transition-fast) !important;
}
.stApp:has(#leadlift-signin-root) .stForm .stTextInput > div > div > input:focus {
    border-color: var(--input-focus-border) !important;
    box-shadow: 0 0 0 3px var(--input-focus-ring) !important;
    outline: none !important;
}
.stApp:has(#leadlift-signin-root) .stForm .stTextInput label {
    font-size: var(--size-sm) !important;
    font-weight: var(--weight-semibold) !important;
    color: var(--text-primary) !important;
    margin-bottom: var(--space-1) !important;
}
.stApp:has(#leadlift-signin-root) .stForm .stCheckbox {
    margin: var(--space-1) 0 var(--space-2) !important;
}
.stApp:has(#leadlift-signin-root) .stForm .stCheckbox label {
    font-size: var(--size-sm) !important;
    color: var(--text-secondary) !important;
}

/* Brand and text styles */
.leadlift-signin-brand {
    text-align: center;
    margin-bottom: var(--space-5);
}

.leadlift-signin-logo {
    display: inline-flex;
    align-items: center;
    justify-content: center;
    width: 48px;
    height: 48px;
    background: var(--brand-professional-blue);
    border-radius: var(--radius-xl);
    margin: 0 auto var(--space-4);
    box-shadow: var(--shadow-md);
}

.leadlift-signin-logo svg {
    width: 28px;
    height: 28px;
}

.leadlift-signin-title {
    font-size: var(--size-xl);
    font-weight: var(--weight-bold);
    line-height: var(--line-tight);
    color: var(--text-primary);
    margin: 0 0 var(--space-1);
    letter-spacing: -0.01em;
}

.leadlift-signin-welcome {
    font-size: var(--size-lg);
    font-weight: var(--weight-semibold);
    line-height: var(--line-tight);
    color: var(--text-primary);
    margin: 0 0 var(--space-1);
    text-align: center;
}

.leadlift-signin-subtitle {
    font-size: var(--size-sm);
    line-height: var(--line-normal);
    color: var(--text-secondary);
    margin: 0 0 var(--space-5);
}

/* Footer and security */
.leadlift-signin-footer {
    margin-top: var(--space-4);
    text-align: center;
    font-size: var(--size-sm);
    color: var(--text-muted);
}

.leadlift-signin-security {
    margin-top: var(--space-5);
    text-align: center;
    font-size: var(--size-xs);
    color: var(--text-muted);
    padding-top: var(--space-3);
    border-top: 1px solid var(--border-divider);
}

.leadlift-signin-copyright {
    margin-top: var(--space-3);
    text-align: center;
    font-size: var(--size-xs);
    color: var(--text-muted);
    opacity: 0.7;
}

/* Responsive */
@media (max-width: 639px) {
    .leadlift-signin-page {
        padding: var(--space-4) var(--space-3);
        align-items: flex-start;
        min-height: auto;
        padding-top: 5vh;
    }
    .stApp:has(#leadlift-signin-root) .stForm {
        padding: var(--space-5);
        border-radius: var(--radius-xl);
        width: 100%;
        max-width: none;
    }
    .leadlift-signin-title {
        font-size: var(--size-xl);
    }
    .leadlift-signin-welcome {
        font-size: var(--size-lg);
        margin: 0 0 var(--space-1);
    }
    .leadlift-signin-subtitle {
        margin: 0 0 var(--space-5);
        font-size: var(--size-sm);
    }
    .stApp:has(#leadlift-signin-root) .stForm .stTextInput > div > div > input {
        height: 44px !important;
    }
    .stApp:has(#leadlift-signin-root) .stForm .stCheckbox {
        margin: var(--space-1) 0 !important;
    }
    .stApp:has(#leadlift-signin-root) .stForm button[data-testid="stBaseButton-primary"] {
        height: 44px !important;
        margin-top: var(--space-1) !important;
    }
    .leadlift-signin-footer {
        margin-top: var(--space-4);
        font-size: var(--size-xs);
    }
    .leadlift-signin-security {
        margin-top: var(--space-4);
        padding-top: var(--space-3);
        font-size: var(--size-xs);
    }
    .leadlift-signin-copyright {
        margin-top: var(--space-2);
        font-size: var(--size-xs);
    }
}

@media (max-height: 700px) {
    .leadlift-signin-page {
        padding: var(--space-4) var(--space-3);
        align-items: flex-start;
        min-height: auto;
        padding-top: 5vh;
    }
    .stApp:has(#leadlift-signin-root) .stForm {
        padding: var(--space-5);
    }
    .leadlift-signin-brand {
        margin-bottom: var(--space-3);
    }
    .leadlift-signin-welcome {
        margin: 0 0 var(--space-1);
    }
    .leadlift-signin-subtitle {
        margin: 0 0 var(--space-4);
    }
    .stApp:has(#leadlift-signin-root) .stForm .stTextInput > div > div > input {
        height: 44px !important;
    }
    .stApp:has(#leadlift-signin-root) .stForm button[data-testid="stBaseButton-primary"] {
        height: 44px !important;
        margin-top: var(--space-1) !important;
    }
    .leadlift-signin-footer {
        margin-top: var(--space-3);
    }
    .leadlift-signin-security {
        margin-top: var(--space-4);
        padding-top: var(--space-3);
    }
    .leadlift-signin-copyright {
        margin-top: var(--space-2);
    }
}
</style>
""", unsafe_allow_html=True)

    # Brand logo SVG
    logo_svg = """
<svg viewBox="0 0 32 32" fill="none" xmlns="http://www.w3.org/2000/svg">
    <rect width="32" height="32" rx="6" fill="white"/>
    <path d="M9 20V11C9 9.89543 9.89543 9 11 9H21C22.1046 9 23 9.89543 23 11V20C23 21.1046 22.1046 22 21 22H11C9.89543 22 9 21.1046 9 20Z" stroke="var(--brand-professional-blue)" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round"/>
    <path d="M9 15H21" stroke="var(--brand-professional-blue)" stroke-width="2" stroke-linecap="round"/>
    <circle cx="16" cy="25" r="1.5" fill="var(--brand-professional-blue)"/>
</svg>
"""

    st.markdown(
        f"""
<div class="leadlift-signin-page" id="leadlift-signin-root">
""",
        unsafe_allow_html=True,
    )

    show_password = st.checkbox("Show password", key="leadlift_show_password")
    with st.form("leadlift_login_form", clear_on_submit=False):
        st.markdown('<div class="leadlift-signin-card">', unsafe_allow_html=True)
        st.markdown(
            f"""
            <div class="leadlift-signin-brand">
                <div class="leadlift-signin-logo">{logo_svg}</div>
                <h1 class="leadlift-signin-title">LEADLIFT</h1>
            </div>
            <h2 class="leadlift-signin-welcome">Welcome back</h2>
            <p class="leadlift-signin-subtitle">Sign in to your LEADLIFT workspace to continue managing your business.</p>
""",
            unsafe_allow_html=True,
        )
        username = st.text_input("Username", max_chars=128, autocomplete="username")
        password = st.text_input(
            "Password",
            type="default" if show_password else "password",
            max_chars=1024,
            autocomplete="current-password",
        )
        submitted = st.form_submit_button("Sign in", type="primary", width="stretch")
        st.markdown('</div>', unsafe_allow_html=True)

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
        '<div class="leadlift-signin-security">Protected local workspace · Secure authentication</div>',
        unsafe_allow_html=True,
    )

    st.markdown(
        '<div class="leadlift-signin-copyright">LEADLIFT · Intelligent lead management</div>',
        unsafe_allow_html=True,
    )

    st.markdown("</div>", unsafe_allow_html=True)
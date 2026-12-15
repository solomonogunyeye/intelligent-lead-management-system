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
    """Render the redesigned professional sign-in page with viewport-centered form."""

    st.markdown("""
<style>
/* Center the block-container when login form is present */
.stApp.leadlift-login-page .block-container {
    min-height: 100vh !important;
    display: flex !important;
    flex-direction: column !important;
    justify-content: center !important;
    align-items: center !important;
    padding: var(--space-4) !important;
    box-sizing: border-box !important;
    max-width: 100% !important;
    padding: 0 !important;
}

/* Also center the direct child (stVerticalBlock) - target the first one which is the main content */
.stApp.leadlift-login-page .block-container > .stVerticalBlock:first-child {
    display: flex !important;
    flex-direction: column !important;
    justify-content: center !important;
    align-items: center !important;
    width: 100% !important;
    min-height: 100% !important;
}

/* Hide sidebar and header on login page */
.stApp.leadlift-login-page [data-testid="stSidebar"] {
    display: none !important;
}
.stApp.leadlift-login-page [data-testid="stHeader"] {
    display: none !important;
}
.stApp.leadlift-login-page .main {
    padding: 0 !important;
    max-width: 100% !important;
}
.stApp.leadlift-login-page .stApp > div:first-child {
    padding: 0 !important;
}

/* Hide the external Streamlit checkbox (we use native eye icon) */
.stCheckbox[data-testid="stCheckbox-leadlift_show_password"] {
    display: none !important;
}

/* Sign-in page styles for form with username input */
.stForm:has(input[autocomplete="username"]) {
    width: 100%;
    max-width: 440px;
    background: var(--surface-primary);
    border: 1px solid var(--card-border);
    border-radius: var(--radius-2xl);
    padding: var(--space-6);
    box-shadow: var(--shadow-lg);
    margin: 0 auto !important;
    flex-shrink: 0;
}

/* Style form submit button */
.stForm:has(input[autocomplete="username"]) button[data-testid="stBaseButton-primaryFormSubmit"] {
    width: 100%;
    height: 44px !important;
    font-size: var(--size-md) !important;
    font-weight: var(--weight-semibold) !important;
    border-radius: var(--radius-md) !important;
    background: var(--btn-primary-bg) !important;
    color: var(--btn-primary-text) !important;
    border: 1px solid var(--btn-primary-bg) !important;
    margin-top: var(--space-3) !important;
    transition: background-color var(--transition-fast), border-color var(--transition-fast) !important;
}
.stForm:has(input[autocomplete="username"]) button[data-testid="stBaseButton-primaryFormSubmit"]:hover {
    background: var(--btn-primary-hover) !important;
    border-color: var(--btn-primary-hover) !important;
}
.stForm:has(input[autocomplete="username"]) button[data-testid="stBaseButton-primaryFormSubmit"]:focus-visible {
    outline: none;
    box-shadow: 0 0 0 3px var(--btn-primary-focus-ring);
}

/* Form elements inside stForm */
.stForm:has(input[autocomplete="username"]) .stTextInput > div > div > input {
    height: 42px !important;
    font-size: var(--size-md) !important;
    padding: 0 var(--space-3) !important;
    border-radius: var(--radius-md) !important;
    border: 1px solid var(--input-border) !important;
    background: var(--input-bg) !important;
    color: var(--input-text) !important;
    transition: border-color var(--transition-fast), box-shadow var(--transition-fast) !important;
}
.stForm:has(input[autocomplete="username"]) .stTextInput > div > div > input:focus {
    border-color: var(--input-focus-border) !important;
    box-shadow: 0 0 0 3px var(--input-focus-ring) !important;
    outline: none !important;
}
.stForm:has(input[autocomplete="username"]) .stTextInput label {
    font-size: var(--size-sm) !important;
    font-weight: var(--weight-semibold) !important;
    color: var(--text-primary) !important;
    margin-bottom: var(--space-1) !important;
}
.stForm:has(input[autocomplete="username"]) .stCheckbox {
    margin: var(--space-2) 0 !important;
}
.stForm:has(input[autocomplete="username"]) .stCheckbox label {
    font-size: var(--size-sm) !important;
    color: var(--text-secondary) !important;
}

/* Reduce spacing inside form */
.stForm:has(input[autocomplete="username"]) {
    padding: var(--space-6) !important;
}

.stForm:has(input[autocomplete="username"]) .stTextInput {
    margin-bottom: var(--space-2) !important;
}

.stForm:has(input[autocomplete="username"]) .stTextInput > div {
    margin-bottom: 0 !important;
}

/* Hide the external Streamlit checkbox (we use native eye icon) */
.stCheckbox[data-testid="stCheckbox-leadlift_show_password"] {
    display: none !important;
}

/* Brand and text styles */
.leadlift-signin-brand {
    text-align: center;
    margin-bottom: var(--space-4);
}

.leadlift-signin-logo {
    display: inline-flex;
    align-items: center;
    justify-content: center;
    width: 44px;
    height: 44px;
    background: var(--brand-professional-blue);
    border-radius: var(--radius-xl);
    margin: 0 auto var(--space-3);
    box-shadow: var(--shadow-md);
}

.leadlift-signin-logo svg {
    width: 26px;
    height: 26px;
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
    margin: 0 0 var(--space-4);
}

/* Footer and security */
.leadlift-signin-security {
    margin-top: var(--space-4);
    text-align: center;
    font-size: var(--size-xs);
    color: var(--text-muted);
    padding-top: var(--space-3);
    border-top: 1px solid var(--border-divider);
}

.leadlift-signin-copyright {
    margin-top: var(--space-2);
    text-align: center;
    font-size: var(--size-xs);
    color: var(--text-muted);
    opacity: 0.7;
}

/* Responsive */
@media (max-width: 639px) {
    .stForm:has(input[autocomplete="username"]) {
        padding: var(--space-4) !important;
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
        margin: 0 0 var(--space-4);
        font-size: var(--size-sm);
    }
    .stForm:has(input[autocomplete="username"]) .stTextInput > div > div > input {
        height: 42px !important;
    }
    .stForm:has(input[autocomplete="username"]) button[data-testid="stBaseButton-primaryFormSubmit"] {
        height: 42px !important;
        margin-top: var(--space-2) !important;
    }
    .leadlift-signin-security {
        margin-top: var(--space-3);
        padding-top: var(--space-2);
        font-size: var(--size-xs);
    }
    .leadlift-signin-copyright {
        margin-top: var(--space-1);
        font-size: var(--size-xs);
    }
}

@media (max-height: 700px) {
    .stForm:has(input[autocomplete="username"]) {
        padding: var(--space-4) !important;
    }
    .leadlift-signin-brand {
        margin-bottom: var(--space-3);
    }
    .leadlift-signin-welcome {
        margin: 0 0 var(--space-1);
    }
    .leadlift-signin-subtitle {
        margin: 0 0 var(--space-3);
    }
    .stForm:has(input[autocomplete="username"]) button[data-testid="stBaseButton-primaryFormSubmit"] {
        height: 42px !important;
        margin-top: var(--space-2) !important;
    }
    .leadlift-signin-security {
        margin-top: var(--space-3);
        padding-top: var(--space-2);
    }
    .leadlift-signin-copyright {
        margin-top: var(--space-1);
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

    with st.form("leadlift_login_form", clear_on_submit=False):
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
        username = st.text_input("Username", max_chars=128, autocomplete="username", key="leadlift_username_input")
        password = st.text_input(
            "Password",
            type="password",
            max_chars=1024,
            autocomplete="current-password",
            key="leadlift_password_input",
        )
        
        # Use form_submit_button but capture values via JS before submit
        submitted = st.form_submit_button("Sign in", type="primary", width="stretch", key="leadlift_signin_submit")

    # Handle form submission (using regular button instead of form_submit_button)
    if submitted and not st.session_state.get("leadlift_authenticating", False):
        st.session_state["leadlift_authenticating"] = True
        try:
            with st.spinner("Verifying sign-in…"):
                # Get password from the form input (session state)
                username_value = st.session_state.get("leadlift_username_input", "")
                password_value = st.session_state.get("leadlift_password_input", "")
                st.write(f"DEBUG: username='{username_value}', password_len={len(password_value)}")
                st.write(f"DEBUG: session_state keys: {list(st.session_state.keys())}")
                st.write(f"DEBUG: password in session_state: {'leadlift_password_input' in st.session_state}")
                accepted = auth.login(username_value, password_value) is True
                st.write(f"DEBUG: auth result={accepted}")
        except Exception:
            accepted = False
        finally:
            st.session_state["leadlift_authenticating"] = False
        if accepted:
            st.rerun()
        st.error("Sign-in failed. Check the credentials and OS keyring availability.", icon="⚠️")

    st.markdown(
        '<div class="leadlift-signin-security">Protected local workspace · Secure authentication</div>',
        unsafe_allow_html=True,
    )

    st.markdown(
        '<div class="leadlift-signin-copyright">LEADLIFT · Intelligent lead management</div>',
        unsafe_allow_html=True,
    )


# JavaScript to apply login page layout - adds leadlift-login-page class to .stApp
import streamlit.components.v1 as components
components.html("""
<script>
console.log('LEADLIFT login script: START');
(function() {
    function applyLoginLayout() {
        console.log('LEADLIFT login script: applyLoginLayout called');
        const forms = window.parent.document.querySelectorAll('.stForm');
        console.log('LEADLIFT login script: found forms:', forms.length);
        let found = false;
        forms.forEach(function(form) {
            if (form.querySelector('input[autocomplete="username"]')) {
                found = true;
                console.log('LEADLIFT login script: found login form');
                // Add class to .stApp for CSS targeting
                const stApp = window.parent.document.querySelector('.stApp');
                if (stApp) {
                    stApp.classList.add('leadlift-login-page');
                    console.log('LEADLIFT login script: added leadlift-login-page class to .stApp');
                }
                
                // Hide sidebar and header
                const sidebar = window.parent.document.querySelector('[data-testid="stSidebar"]');
                if (sidebar) { sidebar.style.display = 'none'; console.log('LEADLIFT login script: hid sidebar'); }
                const header = window.parent.document.querySelector('[data-testid="stHeader"]');
                if (header) { header.style.display = 'none'; console.log('LEADLIFT login script: hid header'); }
                const mainBlock = window.parent.document.querySelector('[data-testid="stMainBlockContainer"]');
                if (mainBlock) {
                    mainBlock.style.maxWidth = '100%';
                    mainBlock.style.padding = '0';
                    console.log('LEADLIFT login script: styled mainBlock');
                }
                const main = window.parent.document.querySelector('.main');
                if (main) {
                    main.style.padding = '0';
                    main.style.maxWidth = '100%';
                    console.log('LEADLIFT login script: styled main');
                }
                const appFirstDiv = window.parent.document.querySelector('.stApp > div:first-child');
                if (appFirstDiv) { appFirstDiv.style.padding = '0'; console.log('LEADLIFT login script: styled appFirstDiv'); }
                
                // CRITICAL: Directly set styles on block-container with !important
                const blockContainer = window.parent.document.querySelector('.block-container');
                if (blockContainer) {
                    blockContainer.style.setProperty('min-height', '100vh', 'important');
                    blockContainer.style.setProperty('display', 'flex', 'important');
                    blockContainer.style.setProperty('flex-direction', 'column', 'important');
                    blockContainer.style.setProperty('justify-content', 'center', 'important');
                    blockContainer.style.setProperty('align-items', 'center', 'important');
                    blockContainer.style.setProperty('padding', '0', 'important');
                    blockContainer.style.setProperty('box-sizing', 'border-box', 'important');
                    blockContainer.style.setProperty('max-width', '100%', 'important');
                    console.log('LEADLIFT login script: styled blockContainer');
                }
                
                // Also center the direct child (stVerticalBlock)
                const stVerticalBlocks = window.parent.document.querySelectorAll('.block-container > .stVerticalBlock');
                console.log('LEADLIFT login script: found stVerticalBlocks:', stVerticalBlocks.length);
                if (stVerticalBlocks.length > 0) {
                    const firstVerticalBlock = stVerticalBlocks[0];
                    firstVerticalBlock.style.setProperty('display', 'flex', 'important');
                    firstVerticalBlock.style.setProperty('flex-direction', 'column', 'important');
                    firstVerticalBlock.style.setProperty('justify-content', 'center', 'important');
                    firstVerticalBlock.style.setProperty('align-items', 'center', 'important');
                    firstVerticalBlock.style.setProperty('width', '100%', 'important');
                    firstVerticalBlock.style.setProperty('min-height', '100%', 'important');
                    console.log('LEADLIFT login script: styled first stVerticalBlock');
                }
                
                // Hide external checkbox
                const extCheckbox = window.parent.document.querySelector('.stCheckbox[data-testid="stCheckbox-leadlift_show_password"]');
                if (extCheckbox) { extCheckbox.style.display = 'none'; console.log('LEADLIFT login script: hid checkbox'); }
            }
        });
        return found;
    }
    
    // Run immediately and retry until found
    function retryApply() {
        if (!applyLoginLayout()) {
            setTimeout(retryApply, 100);
        }
    }
    
    // Run immediately and retry
    console.log('LEADLIFT login script: starting retryApply');
    retryApply();
    // Also run on DOMContentLoaded
    document.addEventListener('DOMContentLoaded', function() {
        console.log('LEADLIFT login script: DOMContentLoaded');
        retryApply();
    });
    // Watch for dynamic changes
    const observer = new MutationObserver(function() {
        console.log('LEADLIFT login script: MutationObserver triggered');
        retryApply();
    });
    observer.observe(window.parent.document.body, { childList: true, subtree: true });
    console.log('LEADLIFT login script: observer started');
})();

function togglePasswordVisibility() {
    const checkbox = window.parent.document.getElementById('leadlift_show_password_custom');
    const passwordInput = window.parent.document.querySelector('input[key="leadlift_password_input"]');
    if (passwordInput) {
        passwordInput.type = checkbox.checked ? 'text' : 'password';
    }
}
</script>
""", height=0, width=0)
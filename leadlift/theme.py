"""LEADLIFT — Executive Blue design system.

A professional, cohesive visual identity for the entire application.
Light and dark themes with centralized tokens for maintainability.
"""
from __future__ import annotations

import streamlit as st


# ──────────────────────────────────────────────────────────────────────────
# DESIGN TOKENS (single source of truth)
# ──────────────────────────────────────────────────────────────────────────

# Color palette — Light theme
_LIGHT = {
    # Brand
    "brand_navy": "#142B4A",
    "brand_deep_navy": "#102238",
    "brand_professional_blue": "#2864DC",
    "brand_hover_blue": "#2054BD",
    "brand_light_blue": "#EAF1FF",
    "brand_pale_blue": "#F4F7FD",
    "brand_blue_border": "#D5E2F8",
    # Surfaces
    "surface_app_bg": "#F5F7FA",
    "surface_primary": "#FFFFFF",
    "surface_secondary": "#F8FAFC",
    "surface_tertiary": "#EEF2F7",
    # Text
    "text_primary": "#172334",
    "text_secondary": "#526174",
    "text_muted": "#718096",
    # Borders
    "border_standard": "#E2E8F0",
    "border_strong": "#CBD5E1",
    "border_divider": "#E8EDF3",
    # Semantic
    "success_fg": "#16794B",
    "success_bg": "#EAF7EF",
    "success_border": "#C7E9D3",
    "warning_fg": "#996300",
    "warning_bg": "#FFF6E5",
    "warning_border": "#F0DDAF",
    "error_fg": "#B42332",
    "error_bg": "#FFF0F0",
    "error_border": "#F2CCCC",
    "info_fg": "#2457B8",
    "info_bg": "#EDF3FF",
    "info_border": "#D2E0FF",
    "neutral_fg": "#526174",
    "neutral_bg": "#F1F4F8",
    "neutral_border": "#DFE5ED",
    # Sidebar
    "sidebar_bg": "#102238",
    "sidebar_text": "#EDF3FF",
    "sidebar_text_muted": "#C3CFDD",
    "sidebar_icon_muted": "#AAB8C9",
    "sidebar_hover_bg": "#1B3657",
    "sidebar_active_bg": "#234C80",
    "sidebar_active_indicator": "#2864DC",
    # Inputs
    "input_bg": "#FFFFFF",
    "input_border": "#CBD5E1",
    "input_text": "#172334",
    "input_placeholder": "#718096",
    "input_focus_border": "#2864DC",
    "input_focus_ring": "rgba(40, 100, 220, 0.25)",
    # Buttons
    "btn_primary_bg": "#2864DC",
    "btn_primary_text": "#FFFFFF",
    "btn_primary_hover": "#2054BD",
    "btn_primary_active": "#1A4BB8",
    "btn_primary_focus_ring": "rgba(40, 100, 220, 0.35)",
    "btn_secondary_bg": "#FFFFFF",
    "btn_secondary_text": "#34445A",
    "btn_secondary_border": "#CBD5E1",
    "btn_secondary_hover": "#F5F8FC",
    "btn_destructive_bg": "#FFFFFF",
    "btn_destructive_text": "#B42332",
    "btn_destructive_border": "#E8C5C9",
    "btn_destructive_hover": "#FFF0F0",
    # Charts
    "chart_grid": "#E8EDF3",
    "chart_axis_text": "#64748B",
    "chart_title": "#172334",
    "chart_series_1": "#2864DC",
    "chart_series_2": "#6C91E8",
    "chart_series_3": "#9DB5EE",
    "chart_series_4": "#A9B7C9",
    # Dropdowns
    "dropdown_bg": "#FFFFFF",
    "dropdown_border": "#E2E8F0",
    "dropdown_shadow": "rgba(16, 35, 56, 0.12)",
    "dropdown_item_hover": "#F1F5FB",
    "dropdown_item_selected_bg": "#EAF1FF",
    "dropdown_item_selected_text": "#2457B8",
    # Tables
    "table_header_bg": "#F8FAFC",
    "table_header_text": "#526174",
    "table_row_border": "#E8EDF3",
    "table_row_hover": "#F7F9FC",
    "table_row_selected": "#EEF4FF",
    "table_text": "#34445A",
    # Cards
    "card_bg": "#FFFFFF",
    "card_border": "#E2E8F0",
    "card_shadow": "rgba(16, 35, 56, 0.04)",
    # Badges
    "badge_radius": "5px",
    # Modals
    "modal_bg": "#FFFFFF",
    "modal_overlay": "rgba(16, 35, 56, 0.45)",
}

# Color palette — Dark theme
_DARK = {
    # Brand
    "brand_navy": "#142B4A",
    "brand_deep_navy": "#0D1725",
    "brand_professional_blue": "#6B96F5",
    "brand_hover_blue": "#8BAEFF",
    "brand_light_blue": "#203654",
    "brand_pale_blue": "#263A5A",
    "brand_blue_border": "#3A5A8C",
    # Surfaces
    "surface_app_bg": "#101722",
    "surface_primary": "#182333",
    "surface_secondary": "#202D3E",
    "surface_tertiary": "#29384B",
    # Text
    "text_primary": "#F1F5F9",
    "text_secondary": "#C0CBD8",
    "text_muted": "#98A8BA",
    # Borders
    "border_standard": "#334256",
    "border_strong": "#46566B",
    "border_divider": "#3A4A5E",
    # Semantic
    "success_fg": "#6FCF97",
    "success_bg": "#1A3626",
    "success_border": "#3A6B4E",
    "warning_fg": "#F5C542",
    "warning_bg": "#3D341A",
    "warning_border": "#7D6628",
    "error_fg": "#FF8B8B",
    "error_bg": "#3D1E22",
    "error_border": "#7D3A41",
    "info_fg": "#8BAEFF",
    "info_bg": "#1A2D4A",
    "info_border": "#3A5A8C",
    "neutral_fg": "#C0CBD8",
    "neutral_bg": "#202D3E",
    "neutral_border": "#3A4A5E",
    # Sidebar
    "sidebar_bg": "#0D1725",
    "sidebar_text": "#EDF3FF",
    "sidebar_text_muted": "#C3CFDD",
    "sidebar_icon_muted": "#AAB8C9",
    "sidebar_hover_bg": "#1B3657",
    "sidebar_active_bg": "#234C80",
    "sidebar_active_indicator": "#6B96F5",
    # Inputs
    "input_bg": "#202D3E",
    "input_border": "#46566B",
    "input_text": "#F1F5F9",
    "input_placeholder": "#98A8BA",
    "input_focus_border": "#6B96F5",
    "input_focus_ring": "rgba(107, 150, 245, 0.30)",
    # Buttons
    "btn_primary_bg": "#6B96F5",
    "btn_primary_text": "#101722",
    "btn_primary_hover": "#8BAEFF",
    "btn_primary_active": "#5A85E0",
    "btn_primary_focus_ring": "rgba(107, 150, 245, 0.40)",
    "btn_secondary_bg": "#202D3E",
    "btn_secondary_text": "#E2E8F0",
    "btn_secondary_border": "#46566B",
    "btn_secondary_hover": "#29384B",
    "btn_destructive_bg": "#3A2229",
    "btn_destructive_text": "#FFB4B4",
    "btn_destructive_border": "#70414A",
    "btn_destructive_hover": "#4A2A32",
    # Charts
    "chart_grid": "#334256",
    "chart_axis_text": "#B0BECE",
    "chart_title": "#F1F5F9",
    "chart_series_1": "#6B96F5",
    "chart_series_2": "#8BAEFF",
    "chart_series_3": "#A9C4FF",
    "chart_series_4": "#C5D5E8",
    # Dropdowns
    "dropdown_bg": "#182333",
    "dropdown_border": "#334256",
    "dropdown_shadow": "rgba(0, 0, 0, 0.35)",
    "dropdown_item_hover": "#202D3E",
    "dropdown_item_selected_bg": "#203654",
    "dropdown_item_selected_text": "#8BAEFF",
    # Tables
    "table_header_bg": "#202D3E",
    "table_header_text": "#C0CBD8",
    "table_row_border": "#334256",
    "table_row_hover": "#263242",
    "table_row_selected": "#203654",
    "table_text": "#E2E8F0",
    # Cards
    "card_bg": "#182333",
    "card_border": "#334256",
    "card_shadow": "rgba(0, 0, 0, 0.20)",
    # Badges
    "badge_radius": "5px",
    # Modals
    "modal_bg": "#182333",
    "modal_overlay": "rgba(0, 0, 0, 0.65)",
}

# Typography scale
_TYPOGRAPHY = {
    "font_family": "Inter, -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif",
    "font_mono": "ui-monospace, SFMono-Regular, 'SF Mono', Menlo, Consolas, monospace",
    "size_xs": "11px",
    "size_sm": "12px",
    "size_base": "13px",
    "size_md": "14px",
    "size_lg": "15px",
    "size_xl": "18px",
    "size_2xl": "24px",
    "size_3xl": "28px",
    "weight_normal": "400",
    "weight_medium": "500",
    "weight_semibold": "600",
    "weight_bold": "700",
    "weight_heavy": "700",
    "line_tight": "1.15",
    "line_snug": "1.35",
    "line_normal": "1.55",
    "line_relaxed": "1.75",
}

# Spacing scale (8px base)
_SPACING = {
    "0": "0",
    "1": "4px",
    "2": "8px",
    "3": "12px",
    "4": "16px",
    "5": "20px",
    "6": "24px",
    "8": "32px",
    "10": "40px",
    "12": "48px",
}

# Border radius
_RADIUS = {
    "none": "0",
    "sm": "4px",
    "md": "7px",
    "lg": "8px",
    "xl": "10px",
    "2xl": "12px",
    "full": "9999px",
}

# Shadows
_SHADOWS = {
    "none": "none",
    "xs": "0 1px 2px rgba(16, 35, 56, 0.04)",
    "sm": "0 1px 3px rgba(16, 35, 56, 0.06)",
    "md": "0 4px 12px rgba(16, 35, 56, 0.08)",
    "lg": "0 8px 24px rgba(16, 35, 56, 0.10)",
    "xl": "0 16px 48px rgba(16, 35, 56, 0.12)",
}

# Transitions
_TRANSITIONS = {
    "fast": "120ms ease-out",
    "base": "150ms ease-out",
    "slow": "180ms ease-out",
}

# Z-index layers
_Z_INDEX = {
    "dropdown": "100",
    "sticky": "200",
    "modal": "300",
    "popover": "400",
    "tooltip": "500",
    "toast": "600",
}

# Breakpoints
_BREAKPOINTS = {
    "mobile": "640px",
    "tablet": "1024px",
    "desktop": "1440px",
}

# Layout
_LAYOUT = {
    "sidebar_width": "248px",
    "sidebar_collapsed_width": "72px",
    "header_height": "64px",
    "content_padding_x": "32px",
    "content_padding_y": "28px",
    "card_padding": "20px",
    "card_padding_lg": "24px",
    "input_height": "42px",
    "btn_height": "40px",
    "btn_height_lg": "44px",
    "nav_item_height": "42px",
    "nav_item_padding_x": "12px",
    "nav_icon_size": "18px",
}


def _build_css_variables(theme: dict) -> str:
    """Generate CSS custom properties from theme dictionary."""
    lines = []
    for key, value in theme.items():
        lines.append(f"    --{key.replace('_', '-')}: {value};")
    return "\n".join(lines)


def _build_common_css() -> str:
    """Build common CSS that applies to both themes."""
    typography = "\n".join(
        f"    --typo-{k.replace('_', '-')}: {v};"
        for k, v in _TYPOGRAPHY.items()
    )
    spacing = "\n".join(
        f"    --space-{k}: {v};"
        for k, v in _SPACING.items()
    )
    radius = "\n".join(
        f"    --radius-{k}: {v};"
        for k, v in _RADIUS.items()
    )
    shadows = "\n".join(
        f"    --shadow-{k}: {v};"
        for k, v in _SHADOWS.items()
    )
    transitions = "\n".join(
        f"    --transition-{k}: {v};"
        for k, v in _TRANSITIONS.items()
    )
    z_index = "\n".join(
        f"    --z-{k}: {v};"
        for k, v in _Z_INDEX.items()
    )
    layout = "\n".join(
        f"    --layout-{k.replace('_', '-')}: {v};"
        for k, v in _LAYOUT.items()
    )

    return f"""
:root {{
{typography}
{spacing}
{radius}
{shadows}
{transitions}
{z_index}
{layout}
    --font-family: {_TYPOGRAPHY['font_family']};
    --font-mono: {_TYPOGRAPHY['font_mono']};
}}


@media (prefers-reduced-motion: reduce) {{
    :root {{
        --transition-fast: 0ms;
        --transition-base: 0ms;
        --transition-slow: 0ms;
    }}
    *, *::before, *::after {{
        animation-duration: 0.01ms !important;
        animation-iteration-count: 1 !important;
        transition-duration: 0.01ms !important;
        scroll-behavior: auto !important;
    }}
}}

/* ─── Base typography ─── */
html, body, .stApp {{
    font-family: var(--font-family) !important;
    font-size: var(--size-md);
    line-height: var(--line-normal);
    -webkit-font-smoothing: antialiased;
    -moz-osx-font-smoothing: grayscale;
    text-rendering: optimizeLegibility;
}}

h1, h2, h3, h4, h5, h6 {{
    font-family: var(--font-family) !important;
    font-weight: var(--weight-bold);
    line-height: var(--line-tight);
    color: var(--text-primary) !important;
    letter-spacing: -0.01em;
}}

h1 {{ font-size: var(--size-3xl); }}
h2 {{ font-size: var(--size-2xl); }}
h3 {{ font-size: var(--size-xl); }}
h4 {{ font-size: var(--size-lg); }}

p, span, div, label {{ line-height: var(--line-normal); }}

small, .stCaption, [data-testid="stCaption"] {{
    font-size: var(--size-sm);
    line-height: var(--line-normal);
    color: var(--text-muted) !important;
}}

.stMarkdown code, .stCodeBlock code {{
    font-family: var(--font-mono) !important;
    font-size: var(--size-sm);
}}

/* ─── Link styles ─── */
a {{ color: var(--brand-professional-blue); text-decoration: none; }}
a:hover {{ color: var(--brand-hover-blue); text-decoration: underline; }}

/* ─── Focus visible ─── */
*:focus-visible {{
    outline: 2px solid var(--brand-professional-blue) !important;
    outline-offset: 2px !important;
}}

/* ─── Button base ─── */
div.stButton > button,
div.stDownloadButton > button,
div.stFormSubmitButton > button {{
    font-family: var(--font-family) !important;
    font-size: var(--size-base);
    font-weight: var(--weight-semibold);
    line-height: var(--line-normal);
    height: var(--btn-height);
    padding: 0 var(--space-4);
    border-radius: var(--radius-md);
    border: 1px solid transparent;
    cursor: pointer;
    transition: background-color var(--transition-base), border-color var(--transition-base), color var(--transition-base), box-shadow var(--transition-base);
}}

div.stButton > button:focus-visible,
div.stDownloadButton > button:focus-visible,
div.stFormSubmitButton > button:focus-visible {{
    outline: none;
    box-shadow: 0 0 0 3px var(--btn-primary-focus-ring);
}}

/* Primary button */
div.stButton > button[kind="primary"],
div.stDownloadButton > button,
div.stFormSubmitButton > button[kind="primary"] {{
    background-color: var(--btn-primary-bg) !important;
    color: var(--btn-primary-text) !important;
    border-color: var(--btn-primary-bg) !important;
}}
div.stButton > button[kind="primary"]:hover,
div.stDownloadButton > button:hover,
div.stFormSubmitButton > button[kind="primary"]:hover {{
    background-color: var(--btn-primary-hover) !important;
    border-color: var(--btn-primary-hover) !important;
}}
div.stButton > button[kind="primary"]:active,
div.stDownloadButton > button:active {{
    background-color: var(--btn-primary-active) !important;
}}

/* Secondary button */
div.stButton > button[kind="secondary"],
div.stFormSubmitButton > button[kind="secondary"] {{
    background-color: var(--btn-secondary-bg) !important;
    color: var(--btn-secondary-text) !important;
    border-color: var(--btn-secondary-border) !important;
}}
div.stButton > button[kind="secondary"]:hover,
div.stFormSubmitButton > button[kind="secondary"]:hover {{
    background-color: var(--btn-secondary-hover) !important;
}}

/* Destructive button — use secondary with custom class via data attr */
div.stButton > button[data-destructive="true"] {{
    background-color: var(--btn-destructive-bg) !important;
    color: var(--btn-destructive-text) !important;
    border-color: var(--btn-destructive-border) !important;
}}
div.stButton > button[data-destructive="true"]:hover {{
    background-color: var(--btn-destructive-hover) !important;
}}

/* Disabled buttons */
div.stButton > button:disabled,
div.stDownloadButton > button:disabled,
div.stFormSubmitButton > button:disabled {{
    opacity: 0.5;
    cursor: not-allowed;
}}

/* ─── Inputs ─── */
input, textarea, [data-baseweb="select"] > div {{
    font-family: var(--font-family) !important;
    font-size: var(--size-md) !important;
    line-height: var(--line-normal) !important;
    height: var(--input-height) !important;
    border-radius: var(--radius-md) !important;
    background-color: var(--input-bg) !important;
    border: 1px solid var(--input-border) !important;
    color: var(--input-text) !important;
    padding: 0 var(--space-3) !important;
    transition: border-color var(--transition-fast), box-shadow var(--transition-fast) !important;
}}

input::placeholder, textarea::placeholder {{
    color: var(--input-placeholder) !important;
    opacity: 1;
}}

input:focus, textarea:focus, [data-baseweb="select"] > div:focus-within {{
    border-color: var(--input-focus-border) !important;
    box-shadow: 0 0 0 3px var(--input-focus-ring) !important;
    outline: none !important;
}}

/* Select dropdown menu */
[data-baseweb="popover"] [data-baseweb="menu"] {{
    background-color: var(--dropdown-bg) !important;
    border: 1px solid var(--dropdown-border) !important;
    border-radius: var(--radius-lg) !important;
    box-shadow: 0 8px 24px var(--dropdown-shadow) !important;
    padding: var(--space-1) !important;
    z-index: var(--z-dropdown) !important;
}}
[data-baseweb="menu"] li {{
    min-height: 36px !important;
    padding: 0 var(--space-2) !important;
    font-size: var(--size-base) !important;
    color: var(--text-primary) !important;
    border-radius: var(--radius-sm) !important;
    transition: background-color var(--transition-fast) !important;
}}
[data-baseweb="menu"] li:hover {{
    background-color: var(--dropdown-item-hover) !important;
}}
[data-baseweb="menu"] li[aria-selected="true"] {{
    background-color: var(--dropdown-item-selected-bg) !important;
    color: var(--dropdown-item-selected-text) !important;
}}

/* ─── Cards / Containers ─── */
[data-testid="stExpander"] {{
    background-color: var(--card-bg) !important;
    border: 1px solid var(--card-border) !important;
    border-radius: var(--radius-xl) !important;
    box-shadow: var(--shadow-xs) !important;
    overflow: hidden;
}}

[data-testid="stForm"] {{
    background-color: var(--card-bg) !important;
    border: 1px solid var(--card-border) !important;
    border-radius: var(--radius-xl) !important;
    padding: var(--card-padding) !important;
    box-shadow: var(--shadow-xs) !important;
}}

.stAlert {{
    border-radius: var(--radius-md) !important;
    border: 1px solid !important;
}}
.stAlert[data-testid="stAlert-success"] {{
    background-color: var(--success-bg) !important;
    border-color: var(--success-border) !important;
    color: var(--success-fg) !important;
}}
.stAlert[data-testid="stAlert-warning"] {{
    background-color: var(--warning-bg) !important;
    border-color: var(--warning-border) !important;
    color: var(--warning-fg) !important;
}}
.stAlert[data-testid="stAlert-error"] {{
    background-color: var(--error-bg) !important;
    border-color: var(--error-border) !important;
    color: var(--error-fg) !important;
}}
.stAlert[data-testid="stAlert-info"] {{
    background-color: var(--info-bg) !important;
    border-color: var(--info-border) !important;
    color: var(--info-fg) !important;
}}

/* ─── Tables / Dataframes ─── */
[data-testid="stDataFrame"] {{
    border-radius: var(--radius-xl) !important;
    border: 1px solid var(--table-header-bg) !important;
    overflow: hidden !important;
}}
[data-testid="stDataFrame"] [data-testid="stTable"] thead th {{
    background-color: var(--table-header-bg) !important;
    color: var(--table-header-text) !important;
    font-size: var(--size-sm) !important;
    font-weight: var(--weight-semibold) !important;
    height: 44px !important;
    border-bottom: 1px solid var(--table-row-border) !important;
    padding: 0 var(--space-3) !important;
}}
[data-testid="stDataFrame"] [data-testid="stTable"] tbody td {{
    font-size: var(--size-base) !important;
    color: var(--table-text) !important;
    height: 48px !important;
    border-bottom: 1px solid var(--table-row-border) !important;
    padding: 0 var(--space-3) !important;
}}
[data-testid="stDataFrame"] [data-testid="stTable"] tbody tr:hover {{
    background-color: var(--table-row-hover) !important;
}}
[data-testid="stDataFrame"] [data-testid="stTable"] tbody tr[data-selected="true"] {{
    background-color: var(--table-row-selected) !important;
}}

/* ─── Metrics ─── */
[data-testid="stMetric"] {{
    padding: var(--space-2) 0 !important;
}}
[data-testid="stMetricLabel"] {{
    font-size: var(--size-sm) !important;
    font-weight: var(--weight-medium) !important;
    color: var(--text-secondary) !important;
}}
[data-testid="stMetricValue"] {{
    font-size: var(--size-3xl) !important;
    font-weight: var(--weight-bold) !important;
    color: var(--brand-professional-blue) !important;
    line-height: var(--line-tight) !important;
}}
[data-testid="stMetricDelta"] {{
    font-size: var(--size-sm) !important;
}}

/* ─── Tabs ─── */
[data-baseweb="tab-list"] {{
    gap: var(--space-1) !important;
    border-bottom: 1px solid var(--border-divider) !important;
    padding-bottom: var(--space-1) !important;
}}
[data-baseweb="tab"] {{
    font-family: var(--font-family) !important;
    font-size: var(--size-base) !important;
    font-weight: var(--weight-medium) !important;
    color: var(--text-secondary) !important;
    padding: var(--space-2) var(--space-3) !important;
    border-radius: var(--radius-md) !important;
    background: transparent !important;
    border: 1px solid transparent !important;
    transition: all var(--transition-fast) !important;
}}
[data-baseweb="tab"]:hover {{
    background-color: var(--surface-tertiary) !important;
    color: var(--text-primary) !important;
}}
[data-baseweb="tab"][aria-selected="true"] {{
    background-color: var(--brand-light-blue) !important;
    color: var(--brand-professional-blue) !important;
    border-color: var(--brand-blue-border) !important;
}}

/* ─── Radio / Checkbox ─── */
[data-testid="stRadio"] label,
[data-testid="stCheckbox"] label {{
    font-size: var(--size-base) !important;
    color: var(--text-primary) !important;
}}

/* ─── Sidebar ─── */
[data-testid="stSidebar"] {{
    background-color: var(--sidebar-bg) !important;
    border-right: 1px solid var(--border-divider) !important;
}}
[data-testid="stSidebar"] * {{
    color: var(--sidebar-text) !important;
}}
[data-testid="stSidebar"] [data-testid="stRadio"] label {{
    padding: var(--space-1) var(--space-3) !important;
    border-radius: var(--radius-md) !important;
    font-size: var(--size-base) !important;
    font-weight: var(--weight-medium) !important;
    display: flex !important;
    align-items: center !important;
    gap: var(--space-2) !important;
    transition: background-color var(--transition-fast), color var(--transition-fast) !important;
}}
[data-testid="stSidebar"] [data-testid="stRadio"] label:hover {{
    background-color: var(--sidebar-hover-bg) !important;
    color: #FFFFFF !important;
}}
[data-testid="stSidebar"] [data-testid="stRadio"] label[data-selected="true"] {{
    background-color: var(--sidebar-active-bg) !important;
    color: #FFFFFF !important;
    border-left: 3px solid var(--sidebar-active-indicator) !important;
    padding-left: calc(var(--space-3) - 3px) !important;
}}

/* ─── Header ─── */
[data-testid="stHeader"] {{
    background-color: var(--surface-primary) !important;
    border-bottom: 1px solid var(--border-divider) !important;
    height: var(--layout-header-height) !important;
}}

/* ─── Main content ─── */
[data-testid="stMainBlockContainer"],
.block-container {{
    padding-left: var(--content-padding-x) !important;
    padding-right: var(--content-padding-x) !important;
    padding-top: var(--content-padding-y) !important;
    padding-bottom: var(--content-padding-y) !important;
    max-width: 100% !important;
}}

/* ─── Sign-in page specific ─── */
.stApp:has(#leadlift-signin-title) [data-testid="stMainBlockContainer"] {{
    max-width: 100% !important;
    padding: 0 !important;
}}

.stApp:has(#leadlift-signin-title) [data-testid="stSidebar"] {{
    display: none !important;
}}

.stApp:has(#leadlift-signin-title) [data-testid="stHeader"] {{
    display: none !important;
}}

/* ─── Scrollbar ─── */
::-webkit-scrollbar {{ width: 8px; height: 8px; }}
::-webkit-scrollbar-track {{ background: transparent; }}
::-webkit-scrollbar-thumb {{
    background-color: var(--border-strong);
    border-radius: 4px;
    border: 2px solid transparent;
    background-clip: content-box;
}}
::-webkit-scrollbar-thumb:hover {{ background-color: var(--text-muted); }}
::-webkit-scrollbar-corner {{ background: transparent; }}

/* ─── Selection ─── */
::selection {{
    background-color: var(--brand-light-blue);
    color: var(--text-primary);
}}

/* ─── Empty state helper ─── */
.leadlift-empty-state {{
    display: flex;
    flex-direction: column;
    align-items: center;
    justify-content: center;
    padding: var(--space-12) var(--space-6);
    text-align: center;
    color: var(--text-muted);
}}
.leadlift-empty-state svg {{
    width: 64px;
    height: 64px;
    margin-bottom: var(--space-4);
    opacity: 0.5;
}}
.leadlift-empty-state h3 {{
    margin: 0 0 var(--space-2);
    font-size: var(--size-lg);
    color: var(--text-secondary);
}}
.leadlift-empty-state p {{
    margin: 0;
    font-size: var(--size-base);
}}

/* ─── Badge helper ─── */
.leadlift-badge {{
    display: inline-flex;
    align-items: center;
    height: 24px;
    padding: 0 var(--space-2);
    border-radius: var(--radius-sm);
    font-size: var(--size-xs);
    font-weight: var(--weight-semibold);
    line-height: 1;
    white-space: nowrap;
}}

/* ─── Chart container ─── */
.leadlift-chart-card {{
    background-color: var(--card-bg);
    border: 1px solid var(--card-border);
    border-radius: var(--radius-xl);
    padding: var(--card-padding);
    box-shadow: var(--shadow-xs);
}}

/* ─── Chart axis label rotation (Inquiry by Status) ─── */
/* Target Vega-Lite axis labels rendered as SVG text */
[data-testid="stVegaLiteChart"] svg .mark-label[role="img"],
[data-testid="stVegaLiteChart"] svg text[aria-hidden="true"],
.vega-embed svg .axis-label,
.vega-embed svg .axis text,
.stVegaLiteChart svg .axis text,
.stVegaLiteChart svg g.axis text {{
    transform: rotate(-45deg) !important;
    transform-origin: center right !important;
    text-anchor: end !important;
    dominant-baseline: middle !important;
    font-size: var(--size-sm) !important;
    fill: var(--chart-axis-text) !important;
}}

/* Ensure enough bottom margin for rotated labels */
[data-testid="stVegaLiteChart"] svg {{
    padding-bottom: var(--space-8) !important;
}}

/* Horizontal bar charts - Y axis labels */
[data-testid="stVegaLiteChart"] svg g.axis[orient="left"] text,
[data-testid="stVegaLiteChart"] svg g.axis[orient="right"] text {{
    transform: none !important;
    text-anchor: end !important;
    dominant-baseline: middle !important;
}}

/* ─── Responsive ─── */
@media (max-width: 1023px) {{
    :root {{
        --content-padding-x: 20px;
        --content-padding-y: 20px;
        --card-padding: 16px;
        --btn-height: 40px;
    }}
    h1 {{ font-size: var(--size-2xl); }}
    h2 {{ font-size: var(--size-xl); }}
    [data-testid="stSidebar"] {{ width: var(--layout-sidebar-collapsed-width) !important; }}
}}

@media (max-width: 639px) {{
    :root {{
        --content-padding-x: 16px;
        --content-padding-y: 16px;
        --card-padding: 16px;
        --btn-height: 40px;
        --input-height: 44px;
    }}
    h1 {{ font-size: var(--size-xl); }}
    h2 {{ font-size: var(--size-lg); }}
    .block-container {{ padding: var(--space-4) var(--space-3) var(--space-8); }}
    [data-testid="stMetricValue"] {{ font-size: var(--size-2xl); }}
    [data-testid="stSidebar"] {{ width: var(--layout-sidebar-collapsed-width) !important; }}
    div.stButton > button {{
        width: 100%;
    }}
    .stColumns > div {{
        width: 100% !important;
        flex: 1 1 100% !important;
    }}
}}
"""


def apply_theme() -> None:
    """Apply the Executive Blue design system to the Streamlit application."""
    # Detect or initialize theme preference
    if "leadlift_theme" not in st.session_state:
        st.session_state["leadlift_theme"] = "light"

    theme_mode = st.session_state["leadlift_theme"]
    theme = _LIGHT if theme_mode == "light" else _DARK

    css_vars = _build_css_variables(theme)
    common_css = _build_common_css()

    full_css = f"""
<style>
:root {{
{css_vars}
}}
{common_css}
</style>
"""

    st.markdown(full_css, unsafe_allow_html=True)


def get_theme_mode() -> str:
    """Get the current theme mode."""
    return st.session_state.get("leadlift_theme", "light")


def set_theme_mode(mode: str) -> None:
    """Set the theme mode and trigger rerun."""
    if mode in ("light", "dark"):
        st.session_state["leadlift_theme"] = mode
        st.rerun()


def toggle_theme() -> None:
    """Toggle between light and dark theme."""
    current = get_theme_mode()
    set_theme_mode("dark" if current == "light" else "light")


def render_theme_toggle() -> None:
    """Render a theme toggle button in the sidebar or header."""
    current = get_theme_mode()
    label = "🌙 Dark" if current == "light" else "☀️ Light"
    if st.button(label, key="theme_toggle", help="Switch theme"):
        toggle_theme()
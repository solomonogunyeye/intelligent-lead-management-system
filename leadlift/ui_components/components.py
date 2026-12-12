"""LEADLIFT — Reusable UI components.

Thin wrappers around Streamlit widgets with consistent styling.
No business logic — presentation only.
"""

from __future__ import annotations

import streamlit as st


def page_header(title: str, subtitle: str = "") -> None:
    """Render a consistent page header."""
    st.title(title)
    if subtitle:
        st.caption(subtitle)


def empty_state(message: str) -> None:
    """Render an empty-state message."""
    st.info(message)


def error_banner(message: str) -> None:
    """Render an error banner."""
    st.error(message)


def success_banner(message: str) -> None:
    """Render a success banner."""
    st.success(message)


def warning_banner(message: str) -> None:
    """Render a warning banner."""
    st.warning(message)


def status_badge(status: str) -> str:
    """Return a colored status badge string."""
    # Keep state identification textual; color/icons are not required to convey meaning.
    return str(status)


def priority_indicator(score: float) -> str:
    """Return a priority indicator string."""
    bounded = max(0.0, min(1.0, float(score)))
    if bounded >= 0.7:
        return f"High priority ({bounded:.2f})"
    if bounded >= 0.4:
        return f"Medium priority ({bounded:.2f})"
    return f"Low priority ({bounded:.2f})"


def inquiry_summary_card(
    inquiry_id: str,
    customer_name: str | None,
    requested_service: str | None,
    source: str,
    status: str,
    priority: float,
) -> None:
    """Render a compact inquiry summary card."""
    st.text(f"{customer_name or 'Unknown'} — {requested_service or 'No service'}")
    st.caption(f"Source: {source} | Status: {status} | Priority: {priority:.2f}")

"""LEADLIFT — Streamlit application interface with Executive Blue design system."""

from __future__ import annotations

# Streamlit executes this file as a script and places its directory (the
# `leadlift/` package directory) on sys.path. An older editable installation
# can then shadow this checkout and omit newly added submodules such as theme.
# Always resolve package imports from this exact source/install location.
import os
import sys
from pathlib import Path
_APP_ROOT = str(Path(__file__).resolve().parent.parent)
if not sys.path or sys.path[0] != _APP_ROOT:
    sys.path.insert(0, _APP_ROOT)

import json
import streamlit as st

from leadlift.models import InquiryStatus, InquirySource
from leadlift.ui_components.components import page_header, render_sign_in_page, empty_state
from leadlift.config import get_settings
from leadlift.dashboard import Dashboard
from leadlift.repository import get_repository
from leadlift.ai.processor import AIProcessor
from leadlift.ai.validation import ValidatedExtraction
try:
    from leadlift.adapters.browser import BrowserAdapter, extract_from_file, save_confirmed_inquiry, ExtractionStatus
except ImportError:
    BrowserAdapter = None
    extract_from_file = None
    save_confirmed_inquiry = None
    ExtractionStatus = None
from leadlift.adapters.whatsapp import WhatsAppIntakeAdapter, WhatsAppIntakeResult
from leadlift.adapters.instagram import InstagramIntakeAdapter, InstagramIntakeResult
from leadlift.adapters.facebook import FacebookIntakeAdapter, FacebookIntakeResult
from leadlift.adapters.telegram import TelegramIntakeAdapter, TelegramIntakeResult
from leadlift.adapters.website_form import WebsiteFormIntakeAdapter, WebsiteFormIntakeResult


import re


def _sanitize_csv_value(value: object) -> str:
    """Neutralize spreadsheet formula injection at the CSV export boundary."""
    if value is None:
        return ""
    text = str(value)
    stripped = text.lstrip()
    dangerous = False
    if stripped:
        first = stripped[0]
        if first in ("=", "+", "@"):
            dangerous = True
        elif first == "-":
            dangerous = bool(re.search(r"^-\d*[\+\-*/^%(]", stripped)) or bool(
                re.search(r"^-\s*[A-Za-z_]", stripped)
            )
        if text != stripped and stripped[0] in ("=", "+", "-", "@"):
            dangerous = True
    return ("'" + text) if dangerous else text


def render_header():
    st.set_page_config(page_title="LEADLIFT · Client workspace", page_icon="L", layout="wide")
    from leadlift.theme import apply_theme
    apply_theme()
    st.markdown(
        "<div class='leadlift-brand' style='display:flex;align-items:center;gap:var(--space-3);padding:var(--space-2) 0;'>"
        "<strong style='font-size:var(--size-xl);color:var(--brand-professional-blue);'>LEADLIFT</strong>"
        "<span style='font-size:var(--size-sm);color:var(--text-muted);'>Client workspace · AI-assisted lead operations</span>"
        "</div>",
        unsafe_allow_html=True
    )


def render_dashboard():
    page_header("Dashboard", "A clear overview of your customer relationships and sales activity")
    from leadlift.analytics import performance_metrics
    period = st.selectbox("Performance period", [7, 30, 90, 365], index=1, format_func=lambda d: f"Last {d} days")
    metrics = performance_metrics(period)
    a, b, c = st.columns(3)
    a.metric("Conversion rate", "—" if metrics["calculated_conversion_rate"] is None else f"{metrics['calculated_conversion_rate']:.1%}")
    b.metric("Average first response", "Not recorded" if metrics["average_response_hours"] is None else f"{metrics['average_response_hours']:.1f} hours")
    c.metric("Average resolution", "Not recorded" if metrics["average_resolution_hours"] is None else f"{metrics['average_resolution_hours']:.1f} hours")
    st.caption("Calculated from recorded inquiry and status-history timestamps. Response/resolution averages omit inquiries without matching history.")
    dashboard = Dashboard(get_repository())
    summary = dashboard.summary()

    col1, col2, col3, col4 = st.columns(4)
    with col1:
        st.metric("Total Inquiries", summary["total_inquiries"])
    with col2:
        st.metric("New Inquiries", summary["new_inquiries"])
    with col3:
        st.metric("Outstanding Follow-ups", summary["outstanding_followups"])
    with col4:
        st.metric("Overdue Follow-ups", summary["overdue_followups"])

    st.subheader("Inquiries by Status")
    # Use bar chart with horizontal orientation for better label readability
    # The chart will be styled via CSS to rotate labels at -45 degrees
    st.bar_chart(summary["inquiries_by_status"], horizontal=True)

    st.subheader("Inquiries by Source")
    st.bar_chart(summary["inquiries_by_source"], horizontal=True)

    st.subheader("AI Processing States")
    st.json(summary["ai_processing_state"])

    st.subheader("Won/Lost")
    st.write(f"Won: {summary['won']}  |  Lost: {summary['lost']}")


def render_inquiries():
    page_header("Inquiries", "Manage and filter all incoming inquiries")
    repository = get_repository()

    # Search and filter controls
    st.subheader("Search & Filter")
    from leadlift.workspace import save_view
    from leadlift.db import get_db
    import json
    with get_db() as conn:
        stored_views = conn.execute("SELECT view_id,name,filters_json FROM saved_views ORDER BY name LIMIT 100").fetchall()
    view_labels = {"Current filters": None, **{row["name"]: row for row in stored_views}}
    selected_view = st.selectbox("Saved workspace", list(view_labels), key="inquiry_saved_view")
    col1, col2, col3 = st.columns(3)
    with col1:
        search_query = st.text_input("Search", placeholder="Search by name, email, phone, service, or message...")
    with col2:
        status_filter = st.selectbox("Status", ["All"] + [s.value for s in InquiryStatus], index=0)
    with col3:
        source_filter = st.selectbox("Source", ["All"] + sorted(set(i.source.value for i in repository.get_all())), index=0)

    col4, col5 = st.columns(2)
    with col4:
        priority_min = st.slider("Min Priority", 0.0, 1.0, 0.0, 0.1)
    with col5:
        date_from = st.date_input("From Date", value=None)

    # Apply search and filters; saved views persist only non-sensitive query constraints.
    status = None if status_filter == "All" else InquiryStatus(status_filter)
    source = None if source_filter == "All" else source_filter
    date_from_str = date_from.isoformat() if date_from else None
    if selected_view != "Current filters":
        saved = view_labels[selected_view]
        try:
            filter_values = json.loads(saved["filters_json"])
            search_query = str(filter_values.get("query", ""))[:200]
            status_value = filter_values.get("status")
            status = InquiryStatus(status_value) if status_value in {s.value for s in InquiryStatus} else None
            source = str(filter_values.get("source", ""))[:100] or None
            priority_min = max(0.0, min(1.0, float(filter_values.get("priority_min", 0))))
            date_from_str = str(filter_values.get("date_from", ""))[:10] or None
        except (ValueError, TypeError, json.JSONDecodeError):
            st.error("Saved workspace filters are invalid")
    inquiries = repository.search_and_filter(
        query=search_query,
        status=status,
        source=source,
        priority_min=priority_min if priority_min > 0 else None,
        date_from=date_from_str,
    )

    # Show count
    st.write(f"**{len(inquiries)} inquiries found**")
    with st.form("save_inquiry_view"):
        view_name = st.text_input("Save these filters as a workspace")
        if st.form_submit_button("Save workspace"):
            try:
                save_view(view_name, {"query": search_query, "status": status.value if status else None,
                    "source": source, "priority_min": priority_min if priority_min > 0 else 0,
                    "date_from": date_from_str})
                st.success("Workspace saved")
            except (ValueError, TypeError) as exc:
                st.error(str(exc))

    # Show inquiry table
    st.subheader("All Inquiries")
    if inquiries:
        st.dataframe([{
            "inquiry_id": i.inquiry_id,
            "customer": i.customer_name or "Unknown",
            "service": i.requested_service or "Unknown",
            "source": i.source.value,
            "status": i.status.value,
            "priority": i.priority_score,
            "ai_state": i.ai_state.value,
        } for i in inquiries], width="stretch")
    else:
        empty_state("No inquiries match your current filters.")

    # Export controls
    st.subheader("Export")
    col1, col2 = st.columns(2)
    with col1:
        if st.button("Export CSV"):
            import csv, io
            output = io.StringIO()
            writer = csv.writer(output)
            writer.writerow(["inquiry_id", "customer_name", "customer_email", "customer_phone", "organization", "requested_service", "source", "status", "priority_score", "received_at", "original_text"])
            for i in inquiries:
                writer.writerow([
                    _sanitize_csv_value(i.inquiry_id), _sanitize_csv_value(i.customer_name or ""), _sanitize_csv_value(i.customer_email or ""), _sanitize_csv_value(i.customer_phone or ""),
                    _sanitize_csv_value(i.organization or ""), _sanitize_csv_value(i.requested_service or ""), _sanitize_csv_value(i.source.value), _sanitize_csv_value(i.status.value),
                    i.priority_score, i.received_at, _sanitize_csv_value(i.original_text),
                ])
            st.download_button("Download CSV", output.getvalue(), "inquiries.csv", "text/csv")
    with col2:
        if st.button("Export JSON"):
            import json
            data = [{
                "inquiry_id": i.inquiry_id,
                "customer_name": i.customer_name,
                "customer_email": i.customer_email,
                "customer_phone": i.customer_phone,
                "organization": i.organization,
                "requested_service": i.requested_service,
                "source": i.source.value,
                "status": i.status.value,
                "priority_score": i.priority_score,
                "received_at": i.received_at,
                "original_text": i.original_text,
            } for i in inquiries]
            st.download_button("Download JSON", json.dumps(data, indent=2, default=str), "inquiries.json", "application/json")

    st.subheader("Inquiry Details")

    # Select inquiry for detailed view
    inquiry_options = {f"{i.inquiry_id} - {i.customer_name or 'Unknown'}": i.inquiry_id for i in inquiries}
    if inquiry_options:
        selected_label = st.selectbox("Select inquiry", list(inquiry_options.keys()))
        selected_id = inquiry_options[selected_label]
        inquiry = repository.get(selected_id)

        if inquiry:
            render_inquiry_detail(inquiry, repository)


def render_inquiry_detail(inquiry, repository):
    """Render detailed view of a single inquiry with AI processing."""
    col1, col2 = st.columns([1, 1])

    with col1:
        st.write("**Basic Information**")
        st.write(f"**ID:** {inquiry.inquiry_id}")
        st.text("Customer: " + str(inquiry.customer_name or 'Not provided'))
        st.text("Email: " + str(inquiry.customer_email or 'Not provided'))
        st.text("Phone: " + str(inquiry.customer_phone or 'Not provided'))
        st.text("Organization: " + str(inquiry.organization or 'Not provided'))
        st.text("Requested Service: " + str(inquiry.requested_service or 'Not provided'))
        st.text("Budget (stated): " + str(inquiry.budget_stated or 'Not provided'))
        if inquiry.budget_inferred:
            st.text("Budget (inferred): " + str(inquiry.budget_inferred))
        st.text("Timeline (stated): " + str(inquiry.timeline_stated or 'Not provided'))
        if inquiry.timeline_inferred:
            st.text("Timeline (inferred): " + str(inquiry.timeline_inferred))
        st.write(f"**Source:** {inquiry.source.value}")
        st.text(inquiry.original_text)

        st.write("**Workflow**")
        st.write(f"**Status:** {inquiry.status.value}")
        st.write(f"**Priority:** {inquiry.priority_score:.2f}")
        from leadlift.status import StatusManager
        allowed = [inquiry.status] + StatusManager.valid_transitions(inquiry.status)
        with st.form(f"pipeline_transition_{inquiry.inquiry_id}"):
            target_status = st.selectbox("Move to stage", allowed, format_func=lambda value: value.value)
            transition_reason = st.text_input("Transition note", max_chars=500)
            if st.form_submit_button("Update stage") and target_status != inquiry.status:
                try:
                    from leadlift.workflows import transition_inquiry
                    transition_inquiry(inquiry.inquiry_id, target_status.value, transition_reason)
                    st.success("Inquiry stage updated")
                    st.rerun()
                except ValueError as exc:
                    st.error(str(exc))
        if inquiry.priority_explanation:
            with st.expander("Priority Explanation"):
                st.text(inquiry.priority_explanation)

    with col2:
        st.write("**AI Processing**")
        ai_state = inquiry.ai_state.value
        st.write(f"**State:** {ai_state.title()}")

        if inquiry.classification:
            st.text(f"Classification: {inquiry.classification} ({inquiry.classification_source})")

        if inquiry.missing_information:
            st.write("**Missing Information:**")
            for mi in inquiry.missing_information:
                st.text(f"{mi.description} ({mi.importance})")

        if inquiry.recommended_next_action:
            st.text("Recommended Action: " + str(inquiry.recommended_next_action))

        # AI Processing controls
        processor = AIProcessor()

        if ai_state == "pending" or ai_state == "failed":
            if st.button("Process with AI", type="primary", width='stretch'):
                with st.spinner("Processing inquiry with AI..."):
                    try:
                        result = processor.process_inquiry(inquiry.inquiry_id)
                        st.success("Processing completed!")
                        st.rerun()
                    except Exception as e:
                        st.error(f"Processing failed: {e}")
        elif ai_state == "processed":
            st.write("Already processed")
            if st.button("Re-process", use_container_width=True):
                with st.spinner("Re-processing..."):
                    try:
                        result = processor.retry_failed(inquiry.inquiry_id)
                        st.success("Re-processing completed!")
                        st.rerun()
                    except Exception as e:
                        st.error(f"Re-processing failed: {e}")

        # Show response drafts
        drafts = repository.get_drafts_for_inquiry(inquiry.inquiry_id)
        if drafts:
            st.write("**Response Drafts**")
            for draft in drafts:
                with st.expander(f"Draft {draft.draft_id[:8]}... ({draft.status}) - {draft.created_at[:16]}"):
                    st.text_area("Draft", draft.draft_text, height=200, key=f"draft_{draft.draft_id}", disabled=True)
                    col_a, col_b = st.columns(2)
                    with col_a:
                        if draft.status == "draft" and st.button("Edit", key=f"edit_{draft.draft_id}"):
                            st.session_state[f"editing_{draft.draft_id}"] = True
                    with col_b:
                        if st.button("Delete", key=f"delete_{draft.draft_id}"):
                            repository.delete_draft(draft.draft_id)
                            st.rerun()

                    if st.session_state.get(f"editing_{draft.draft_id}", False):
                        edited = st.text_area("Edit draft", draft.draft_text, height=200, key=f"edit_text_{draft.draft_id}")
                        if st.button("Save", key=f"save_{draft.draft_id}"):
                            try:
                                if repository.update_draft_text(draft.draft_id, edited):
                                    st.success("Draft saved successfully!")
                                else:
                                    st.error("Failed to save draft - draft not found")
                            except Exception as e:
                                st.error(f"Failed to save draft: {e}")
                            st.session_state[f"editing_{draft.draft_id}"] = False
                            st.rerun()

    # Apply saved communication templates as user-reviewed drafts only.
    from leadlift.workspace import render_template
    from leadlift.db import get_db
    with get_db() as conn:
        templates = conn.execute("SELECT template_id,name,body FROM communication_templates ORDER BY name LIMIT 100").fetchall()
    if templates:
        st.subheader("Draft from template")
        template_by_name = {row["name"]: row for row in templates}
        selected_template = st.selectbox("Template", list(template_by_name), key=f"template_select_{inquiry.inquiry_id}")
        row = template_by_name[selected_template]
        initial = render_template(row["body"], {"customer_name": inquiry.customer_name or "",
            "inquiry_reference": inquiry.inquiry_id, "assigned_representative": "",
            "inquiry_status": inquiry.status.value, "relevant_date": inquiry.received_at,
            "business_contact": ""})
        draft_text = st.text_area("Review and edit draft", initial, key=f"template_draft_{inquiry.inquiry_id}", height=140)
        st.download_button("Download draft text", draft_text, file_name=f"{inquiry.inquiry_id}-draft.txt", mime="text/plain")
        if st.button("Save communication draft", key=f"save_template_draft_{inquiry.inquiry_id}"):
            try:
                from leadlift.models import ResponseDraft
                repository.save_draft(ResponseDraft(inquiry_id=inquiry.inquiry_id, draft_text=draft_text,
                    generated_by="template", status="draft"))
                st.success("Draft saved for review; nothing has been sent")
                st.rerun()
            except Exception:
                st.error("Draft could not be saved")

    # Original message
    st.write("**Original Message**")
    st.text_area("Original text", inquiry.original_text, height=150, disabled=True)

    # Processing history
    history = repository.get_processing_history(inquiry.inquiry_id)
    if history:
        st.write("**Processing History**")
        for entry in history:
            with st.expander(f"{entry.step} - {entry.provider} - {entry.processed_at[:19]}"):
                st.write(f"**State:** {entry.state}")
                if entry.error_message:
                    st.error(entry.error_message)
                if entry.details:
                    st.json(entry.details)


def render_import():
    page_header("Import Inquiries", "Upload a CSV file with inquiries to import")
    st.markdown("Upload a CSV file with inquiries to import.")

    uploaded_file = st.file_uploader("CSV file", type=["csv"], max_upload_size=6)

    if uploaded_file is not None:
        raw = uploaded_file.getvalue()
        if len(raw) > 5 * 1024 * 1024:
            st.error("CSV exceeds the 5 MiB import limit")
            return
        try:
            csv_content = raw.decode("utf-8-sig", errors="strict")
        except UnicodeDecodeError:
            st.error("CSV must be valid UTF-8 text")
            return

        from leadlift.adapters.csv import CSVAdapter
        adapter = CSVAdapter()
        preview = adapter.process(csv_content, preview=True)

        st.subheader("Import preview")
        st.text(f"Ready: {preview.accepted} · Rejected: {preview.rejected} · Duplicates: {preview.duplicates}")
        if preview.preview:
            st.dataframe([{ "Customer": i.customer_name or "Unknown", "Email": i.customer_email or "",
                "Source": i.source.value, "Received": i.received_at, "Inquiry": i.original_text[:200] }
                for i in preview.preview[:100]], hide_index=True, use_container_width=True)
            if len(preview.preview) > 100:
                st.caption("Showing the first 100 accepted rows; the import will include all validated rows.")
            st.warning("Review the preview before committing these records.")
            if st.button("Import accepted inquiries", type="primary"):
                try:
                    result = adapter.process(csv_content, preview=False)
                    st.success(f"Import finished · Added {result.accepted} · Rejected {result.rejected} · Duplicates {result.duplicates}")
                    if result.errors:
                        st.json(result.errors)
                except Exception:
                    st.error("Import could not be completed. Review the validation report and database health before retrying.")
        elif preview.errors:
            st.info("No valid records are ready to import")

        if preview.errors:
            st.subheader("Validation errors")
            st.json(preview.errors)
        if preview.warnings:
            st.subheader("Warnings")
            st.json(preview.warnings)


def render_process():
    """Dedicated AI processing page."""
    page_header("AI Processing Center", "Process inquiries with AI to extract information, classify, and generate response drafts")
    repository = get_repository()
    processor = AIProcessor()

    # Show AI availability
    ai_available = processor.is_available()
    model_info = processor.get_model_info()

    if ai_available:
        st.success(f"AI Available - Model: {model_info.get('name', 'Unknown')}")
    else:
        st.error("AI Unavailable - Check Ollama connection")


    # Get unprocessed inquiries
    all_inquiries = repository.get_all()
    unprocessed = [i for i in all_inquiries if i.ai_state.value in ("pending", "failed")]

    if not unprocessed:
        empty_state("All inquiries have been processed.", """
<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round">
    <path d="M22 11.08V12a10 10 0 1 1-5.93-9.14"/>
    <polyline points="22 4 12 14.01 9 11.01"/>
</svg>
""")
        return

    st.write(f"**Unprocessed inquiries:** {len(unprocessed)}")

    for inquiry in unprocessed:
        with st.container():
            col1, col2, col3 = st.columns([3, 1, 1])
            with col1:
                st.text(f"{inquiry.inquiry_id} - {inquiry.customer_name or 'Unknown'} - {inquiry.requested_service or 'No service'}")
                st.text(f"Status: {inquiry.status.value} | AI: {inquiry.ai_state.value} | {inquiry.original_text[:100]}...")
            with col2:
                st.write(f"Priority: {inquiry.priority_score:.2f}")
            with col3:
                if st.button("Process", key=f"proc_{inquiry.inquiry_id}", type="primary"):
                    with st.spinner(f"Processing {inquiry.inquiry_id}..."):
                        try:
                            result = processor.process_inquiry(inquiry.inquiry_id)
                            st.success(f"Done: {result['classification']} ({result['confidence']:.0%})")
                            st.rerun()
                        except Exception as e:
                            st.error(f"Failed: {e}")


def render_browser_intake():
    """Browser intake page for extracting inquiries from web pages/HTML files."""
    page_header("Browser Intake", "Extract inquiries from web pages or local HTML files. Select a message to extract and review before saving")

    # File upload
    uploaded_file = st.file_uploader("Upload HTML file (e.g., saved email page)", type=["html", "htm"])

    if uploaded_file is not None:
        html_content = uploaded_file.getvalue().decode("utf-8")

        # Extract inquiry
        with st.spinner("Extracting inquiry from HTML..."):
            try:
                import asyncio
                async def _extract():
                    async with BrowserAdapter() as adapter:
                        return await adapter.extract_from_html(html_content, base_url="uploaded")
                result = asyncio.run(_extract())
                st.session_state["browser_extraction_result"] = result
            except Exception as e:
                st.error(f"Extraction failed: {e}")
                return

    # Display extraction result if available
    if "browser_extraction_result" in st.session_state:
        result = st.session_state["browser_extraction_result"]

        if result.status == ExtractionStatus.SUCCESS:
            st.success("Extraction successful")
            inquiry = result.inquiry

            # Display extracted fields
            st.subheader("Extracted Inquiry")
            col1, col2 = st.columns(2)

            with col1:
                st.write("**Basic Information**")
                st.text("Customer Name: " + str(inquiry.customer_name or 'Not found'))
                st.text("Email: " + str(inquiry.customer_email or 'Not found'))
                st.text("Phone: " + str(inquiry.customer_phone or 'Not found'))
                st.text("Organization: " + str(inquiry.organization or 'Not found'))
                st.text("Requested Service: " + str(inquiry.requested_service or 'Not found'))
                st.text("Budget: " + str(inquiry.budget_stated or 'Not mentioned'))
                st.text("Timeline: " + str(inquiry.timeline_stated or 'Not mentioned'))
                st.text(inquiry.original_text)

            with col2:
                st.write("**Source Metadata**")
                st.text("Source: " + str(inquiry.source.value))
                if result.source_metadata:
                    st.text("URL: " + str(result.source_metadata.get('url', 'N/A')))
                    st.text("Title: " + str(result.source_metadata.get('title', 'N/A')))

            # Missing information
            if inquiry.missing_information:
                st.subheader("Missing Information")
                for mi in inquiry.missing_information:
                    st.text(f"{mi.description} ({mi.importance})")

            # Duplicate check
            if result.duplicate_check:
                st.warning(f"Potential duplicates found: {len(result.duplicate_check)} existing inquiry(ies)")
                for dup in result.duplicate_check:
                    st.text(f"{dup.inquiry_id}: {dup.customer_name or 'Unknown'} ({dup.customer_email or 'No email'})")

            # Original text preview
            with st.expander("Original Extracted Text"):
                st.text(inquiry.original_text[:2000] + ("..." if len(inquiry.original_text) > 2000 else ""))

            # Confirmation buttons
            col1, col2 = st.columns(2)
            with col1:
                if st.button("Confirm & Save Inquiry", type="primary", use_container_width=True):
                    with st.spinner("Saving inquiry..."):
                        try:
                            import asyncio
                            saved = asyncio.run(save_confirmed_inquiry(inquiry))
                            st.success(f"Inquiry saved! ID: {saved.inquiry_id}")
                            # Clear the extraction result
                            del st.session_state["browser_extraction_result"]
                            st.rerun()
                        except Exception as e:
                            st.error(f"Failed to save: {e}")
            with col2:
                if st.button("Cancel", use_container_width=True):
                    del st.session_state["browser_extraction_result"]
                    st.rerun()

        elif result.status == ExtractionStatus.NO_INQUIRY:
            st.warning("This page does not appear to contain a service inquiry")
            if result.warnings:
                for w in result.warnings:
                    st.text(str(w.get("message", "")))
            if st.button("Try another page"):
                del st.session_state["browser_extraction_result"]
                st.rerun()

        elif result.status == ExtractionStatus.INSUFFICIENT:
            st.warning("Insufficient content to extract an inquiry")
            if result.error_message:
                st.error(result.error_message)
            if st.button("Try another page"):
                del st.session_state["browser_extraction_result"]
                st.rerun()

        else:
            st.error(f"Extraction failed: {result.error_message}")
            if st.button("Try again"):
                del st.session_state["browser_extraction_result"]
                st.rerun()

    # Sample fixtures section
    st.subheader("Test Fixtures")
    st.markdown("Test the browser adapter with sample HTML fixtures:")

    fixture_cols = st.columns(4)
    fixtures = [
        ("Complete Inquiry", "test_msg_complete.html"),
        ("Missing Phone", "test_msg_missing_phone.html"),
        ("Non-Inquiry", "test_msg_non_inquiry.html"),
        ("Spam", "test_msg_spam.html"),
    ]

    for i, (label, filename) in enumerate(fixtures):
        with fixture_cols[i]:
            if st.button(f"Test: {label}", key=f"fixture_{i}"):
                import os
                fixture_path = os.path.join("data", filename)
                with st.spinner(f"Testing {label}..."):
                    try:
                        import asyncio
                        result = asyncio.run(extract_from_file(fixture_path))
                        st.session_state["browser_extraction_result"] = result
                        st.rerun()
                    except Exception as e:
                        st.error(f"Failed: {e}")


def render_whatsapp_intake():
    """Signed WhatsApp payload review and confirmed inquiry save."""
    from leadlift.ui_pages.webhook_intake import process_payload, confirm_save
    adapter = WhatsAppIntakeAdapter()
    page_header("WhatsApp Intake", "Manual payload review only — not a webhook endpoint")
    result = process_payload("whatsapp", adapter, auth_field="signature")
    if result:
        inquiry = result.extracted_inquiry
        if inquiry:
            st.text(inquiry.original_text)
        st.text("Message ID: " + str(result.message_id or "Not provided"))
        st.text("Sender Phone: " + str(result.sender_phone or "Not provided"))
        st.text("Sender Name: " + str(result.sender_name or "Not provided"))
        st.text("Conversation ID: " + str(result.conversation_id or "Not provided"))
        st.text("Customer Name: " + str(result.extracted_inquiry.customer_name if result.extracted_inquiry else "Not provided"))
        st.text("Customer Phone: " + str(result.extracted_inquiry.customer_phone if result.extracted_inquiry else "Not provided"))
        st.text("Status: " + str(result.status))
        confirm_save(result, adapter, "whatsapp")


def render_instagram_intake():
    """Signed Instagram payload review and confirmed inquiry save."""
    from leadlift.ui_pages.webhook_intake import process_payload, confirm_save
    adapter = InstagramIntakeAdapter()
    page_header("Instagram Intake", "Manual payload review only — not a webhook endpoint")
    result = process_payload("instagram", adapter, auth_field="signature")
    if result:
        inquiry = result.extracted_inquiry
        if inquiry:
            st.text(inquiry.original_text)
        st.text("Message ID: " + str(result.message_id or "Not provided"))
        st.text("Sender ID: " + str(result.sender_id or "Not provided"))
        st.text("Sender Name: " + str(result.sender_name or "Not provided"))
        st.text("Conversation ID: " + str(result.conversation_id or "Not provided"))
        st.text("Customer Name: " + str(result.extracted_inquiry.customer_name if result.extracted_inquiry else "Not provided"))
        st.text("Customer Phone: " + str(result.extracted_inquiry.customer_phone if result.extracted_inquiry else "Not provided"))
        st.text("Status: " + str(result.status))
        confirm_save(result, adapter, "instagram")


def render_facebook_intake():
    """Signed Facebook payload review and confirmed inquiry save."""
    from leadlift.ui_pages.webhook_intake import process_payload, confirm_save
    adapter = FacebookIntakeAdapter()
    page_header("Facebook Messenger Intake", "Manual payload review only — not a webhook endpoint")
    result = process_payload("facebook", adapter, auth_field="signature")
    if result:
        inquiry = result.extracted_inquiry
        if inquiry:
            st.text(inquiry.original_text)
        st.text("Message ID: " + str(result.message_id or "Not provided"))
        st.text("Sender ID: " + str(result.sender_id or "Not provided"))
        st.text("Sender Name: " + str(result.sender_name or "Not provided"))
        st.text("Conversation ID: " + str(result.conversation_id or "Not provided"))
        st.text("Customer Name: " + str(result.extracted_inquiry.customer_name if result.extracted_inquiry else "Not provided"))
        st.text("Customer Phone: " + str(result.extracted_inquiry.customer_phone if result.extracted_inquiry else "Not provided"))
        st.text("Status: " + str(result.status))
        confirm_save(result, adapter, "facebook")


def render_telegram_intake():
    """Telegram secret-token payload review and confirmed inquiry save."""
    from leadlift.ui_pages.webhook_intake import process_payload, confirm_save
    adapter = TelegramIntakeAdapter()
    page_header("Telegram Intake", "Manual payload review only — not a webhook endpoint")
    result = process_payload("telegram", adapter, auth_field="token")
    if result:
        inquiry = result.extracted_inquiry
        if inquiry:
            st.text(inquiry.original_text)
        st.text("Message ID: " + str(result.message_id or "Not provided"))
        st.text("Update ID: " + str(result.update_id or "Not provided"))
        st.text("Sender ID: " + str(result.sender_id or "Not provided"))
        st.text("Sender Name: " + str(result.sender_name or "Not provided"))
        st.text("Chat ID: " + str(result.chat_id or "Not provided"))
        st.text("Chat Type: " + str(result.chat_type or "Not provided"))
        st.text("Customer Name: " + str(result.extracted_inquiry.customer_name if result.extracted_inquiry else "Not provided"))
        st.text("Customer Phone: " + str(result.extracted_inquiry.customer_phone if result.extracted_inquiry else "Not provided"))
        st.text("Status: " + str(result.status))
        confirm_save(result, adapter, "telegram")


def render_website_form_intake():
    """Website form token validation, manual review and confirmed save."""
    from leadlift.ui_pages.webhook_intake import process_payload, confirm_save
    adapter = WebsiteFormIntakeAdapter()
    page_header("Website Form Intake", "Manual payload review only — not a webhook endpoint")
    result = process_payload("website_form", adapter, auth_field="token")
    if result:
        st.text("Submission ID: " + str(result.submission_id or "Not provided"))
        st.text("Status: " + str(result.status))
        confirm_save(result, adapter, "website_form")


def render_followups():
    """Follow-up task workspace."""
    page_header("Follow-ups", "Manage follow-up tasks and automated recommendations")
    repository = get_repository()
    tasks = repository.get_all_tasks()
    if tasks:
        import csv,io
        output=io.StringIO(); writer=csv.writer(output)
        writer.writerow(["task_id","inquiry_id","description","due_at","assigned_to","completed"])
        for task in tasks:
            writer.writerow([_sanitize_csv_value(task.task_id),_sanitize_csv_value(task.inquiry_id),_sanitize_csv_value(task.description),task.due_at,_sanitize_csv_value(task.assigned_to or ""),task.completed])
        st.download_button("Export follow-up tasks",output.getvalue(),"followups.csv","text/csv")
    from leadlift.workflows import configure_followup_rule, followup_recommendations, create_recommended_followups
    with st.expander("Follow-up rules", expanded=False):
        with st.form("followup_rule"):
            rule_name = st.text_input("Rule name")
            rule_status = st.selectbox("When inquiry is", [s.value for s in InquiryStatus])
            delay_hours = st.number_input("No activity for (hours)", min_value=1, max_value=8760, value=48)
            if st.form_submit_button("Save rule"):
                try:
                    configure_followup_rule(rule_name, rule_status, int(delay_hours))
                    st.success("Rule saved")
                except ValueError as exc:
                    st.error(str(exc))
    recommendations = followup_recommendations()
    st.subheader("Recommended attention")
    if recommendations:
        st.dataframe([{ "Inquiry": r["inquiry_id"], "Customer": r["customer_name"] or "Unknown", "Rule": r["rule_name"], "Due": r["due_at"] } for r in recommendations], hide_index=True, use_container_width=True)
        if st.button("Create follow-up tasks from recommendations"):
            st.success(f"Created {create_recommended_followups()} follow-up tasks")
            st.rerun()
    else:
        empty_state("No inquiry currently meets a configured rule.")

    pending = [t for t in tasks if not t.completed]
    completed = [t for t in tasks if t.completed]

    from datetime import datetime, timezone
    now = datetime.now(timezone.utc).isoformat()
    overdue = [t for t in pending if t.due_at and t.due_at < now]

    if overdue:
        st.subheader("Overdue")
        for t in overdue:
            st.warning("Overdue: " + t.description + " - Due: " + str(t.due_at))
            if st.button("Complete", key="complete_" + t.task_id):
                repository.complete_task(t.task_id)
                st.rerun()

    if pending:
        st.subheader("Pending")
        for t in pending:
            if t not in overdue:
                st.text(t.description + " - Due: " + str(t.due_at))
                if st.button("Complete", key="complete_" + t.task_id):
                    repository.complete_task(t.task_id)
                    st.rerun()
    else:
        empty_state("No pending follow-ups.")

    if completed:
        st.subheader("Completed")
        for t in completed:
            st.text("Done: " + t.description)
    else:
        empty_state("No completed follow-ups.")


def render_intake():
    """Central intake centre for all channels."""
    page_header("Intake", "Select an intake channel to process inquiries")
    st.markdown("Select an intake channel to process inquiries.")

    channel = st.selectbox("Intake channel", ["Manual", "CSV Import", "Browser", "WhatsApp", "Instagram", "Facebook", "Telegram", "Website Form"])

    if channel == "Manual" or channel == "CSV Import":
        render_import()
    elif channel == "Browser":
        render_browser_intake()
    elif channel == "WhatsApp":
        render_whatsapp_intake()
    elif channel == "Instagram":
        render_instagram_intake()
    elif channel == "Facebook":
        render_facebook_intake()
    elif channel == "Telegram":
        render_telegram_intake()
    elif channel == "Website Form":
        render_website_form_intake()


def render_reports():
    """Reports and analytics."""
    page_header("Reports", "Analyze inquiry trends, conversion metrics, and data quality")
    repository = get_repository()
    from leadlift.dashboard import Dashboard
    dashboard = Dashboard(repository)

    summary = dashboard.summary()
    st.subheader("Summary")
    col1, col2, col3, col4 = st.columns(4)
    col1.metric("Total Inquiries", summary["total_inquiries"])
    col2.metric("New", summary["new_inquiries"])
    col3.metric("Won", summary["won"])
    col4.metric("Lost", summary["lost"])

    st.subheader("By Status")
    st.dataframe([{"Status": k, "Count": v} for k, v in summary["inquiries_by_status"].items() if v > 0], width="stretch")

    st.subheader("By Source")
    st.dataframe([{"Source": k, "Count": v} for k, v in summary["inquiries_by_source"].items() if v > 0], width="stretch")

    st.subheader("Priority Distribution")
    pd = dashboard.priority_distribution()
    st.dataframe([{"Priority": k, "Count": v} for k, v in pd.items()], width="stretch")

    st.subheader("Trends (30 days)")
    trends = dashboard.trends(30)
    if trends["daily"]:
        st.dataframe(trends["daily"], width="stretch")
    else:
        empty_state("No trend data available.")

    st.subheader("Missing Information")
    missing = dashboard.missing_info_report()
    if missing:
        st.dataframe(missing, width="stretch")
    else:
        empty_state("No missing information.")

    st.subheader("Export")
    inquiries = repository.get_all()
    if inquiries:
        import csv, io, json
        col1, col2 = st.columns(2)
        with col1:
            output = io.StringIO()
            writer = csv.writer(output)
            writer.writerow(["inquiry_id", "customer_name", "customer_email", "source", "status", "priority_score", "received_at"])
            for i in inquiries:
                writer.writerow([_sanitize_csv_value(i.inquiry_id), _sanitize_csv_value(i.customer_name or ""), _sanitize_csv_value(i.customer_email or ""), _sanitize_csv_value(i.source.value), _sanitize_csv_value(i.status.value), i.priority_score, i.received_at])
            st.download_button("Download CSV", output.getvalue(), "inquiries.csv", "text/csv")
        with col2:
            data = [{"inquiry_id": i.inquiry_id, "customer_name": i.customer_name, "source": i.source.value, "status": i.status.value, "priority_score": i.priority_score, "received_at": i.received_at} for i in inquiries]
            st.download_button("Download JSON", json.dumps(data, indent=2, default=str), "inquiries.json", "application/json")
    else:
        empty_state("No inquiries to export.")


def render_backup():
    """Database backup interface."""
    page_header("Database Backup", "Create a verified local backup of the LEADLIFT database")

    settings = get_settings()
    backup_dir = settings.backup_dir

    st.text("Backup Directory: " + str(backup_dir))
    st.text("Retention: " + str(settings.backup_retention) + " backups")

    if st.button("Create Backup", type="primary"):
        with st.spinner("Creating backup..."):
            from leadlift.db import create_backup, list_backups
            result = create_backup()
            if result["success"]:
                st.success("Backup created successfully!")
                st.text("Filename: " + result["filename"])
                st.text("Path: " + result["path"])
            else:
                st.error("Backup failed: " + result["error"])

    st.subheader("Available Backups")
    from leadlift.db import list_backups
    backups = list_backups()
    if backups:
        for b in backups:
            st.text("  - " + b["filename"] + " (" + str(b["size_bytes"]) + " bytes)")
    else:
        empty_state("No backups found.")

    st.subheader("Database Health")
    if st.button("Check Database Health"):
        from leadlift.db import check_database_health
        health = check_database_health()
        if health["status"] == "healthy":
            st.success("Database is healthy")
        elif health["status"] == "unhealthy":
            st.error("Database has issues")
        else:
            st.warning("Unable to check database")
        st.text("Integrity: " + str(health["integrity"]))
        st.text("Foreign Keys: " + str(health["foreign_keys"]))
        st.text("Schema Version: " + str(health["schema_version"]))
        if health["error"]:
            st.error("Error: " + health["error"])

    st.subheader("Backup Security")
    st.markdown("Backups use SQLite's online backup API for safe concurrent access.")


def render_settings():
    """Settings and operations."""
    page_header("Settings", "Configure application preferences and maintenance operations")
    from leadlift.db import create_backup, list_backups, check_database_health
    settings = get_settings()
    st.text("Backup Directory: " + str(settings.backup_dir))
    st.text("Retention: " + str(settings.backup_retention) + " backups")

    if st.button("Create Backup", type="primary"):
        with st.spinner("Creating backup..."):
            result = create_backup()
            if result["success"]:
                st.success("Backup created successfully!")
                st.text("Filename: " + result["filename"])
                st.text("Path: " + result["path"])
            else:
                st.error("Backup failed: " + result["error"])

    st.subheader("Available Backups")
    backups = list_backups()
    if backups:
        for b in backups:
            st.text("  - " + b["filename"] + " (" + str(b["size_bytes"]) + " bytes)")
        with st.expander("Restore from a verified backup"):
            from leadlift.restore import inspect_backup, restore_backup
            selected_backup = st.selectbox("Backup file", backups, format_func=lambda item: item["filename"], key="restore_backup_choice")
            if st.button("Inspect backup", key="inspect_restore_backup"):
                try:
                    st.session_state["restore_backup_preview"] = inspect_backup(selected_backup["path"])
                except (ValueError, RuntimeError):
                    st.session_state["restore_backup_preview"] = None
                    st.error("Backup verification failed; it cannot be restored")
            preview = st.session_state.get("restore_backup_preview")
            if preview and preview.get("filename") == selected_backup["filename"]:
                st.json(preview)
                st.warning("Restore replaces the active database. Stop other LEADLIFT processes first; the current encrypted database is retained as a rollback copy.")
                confirmation = st.text_input("Type RESTORE to confirm", key="restore_database_confirmation")
                if st.button("Restore selected backup", type="primary", key="restore_database_button", disabled=confirmation != "RESTORE"):
                    try:
                        result = restore_backup(selected_backup["path"], confirmed=True)
                        st.success("Restore verified. Restart LEADLIFT before continuing.")
                        st.text("Rollback copy: " + str(result["rollback_copy"]))
                    except Exception:
                        st.error("Restore failed safely. Review database health before retrying.")
    else:
        empty_state("No backups found.")

    st.subheader("Database Health")
    if st.button("Check Database Health"):
        health = check_database_health()
        if health["status"] == "healthy":
            st.success("Database is healthy")
        elif health["status"] == "unhealthy":
            st.error("Database has issues")
        else:
            st.warning("Unable to check database")
        st.text("Integrity: " + str(health["integrity"]))
        st.text("Foreign Keys: " + str(health["foreign_keys"]))
        st.text("Schema Version: " + str(health["schema_version"]))
        if health["error"]:
            st.error("Error: " + health["error"])

    st.subheader("Backup Security")
    st.markdown("Backups use SQLite's online backup API for safe concurrent access.")


def render_api_management():
    """API management page — frontend for local API credentials and service status."""
    page_header("API Management", "Manage local API credentials, view service status, and monitor access")

    from leadlift import api
    from leadlift.key_management import get_secure_backend
    from leadlift.config import get_settings
    import time

    settings = get_settings()

    # API Service Status
    st.subheader("Service Status")
    col1, col2, col3 = st.columns(3)
    with col1:
        st.metric("API Server", "Running" if _check_api_running() else "Stopped")
    with col2:
        st.metric("Binding", "127.0.0.1:8765 (loopback only)")
    with col3:
        st.metric("TLS", "Not configured (local only)")

    st.divider()

    # Current token status
    st.subheader("Active Credential")
    b = get_secure_backend()
    raw = b.get_password(api.API_TOKEN_SERVICE, api.API_TOKEN_KEY)

    if raw:
        import json
        record = json.loads(raw)
        now = int(time.time())
        expires_at = record.get("expires_at", 0)
        scopes = record.get("scopes", [])
        is_expired = expires_at <= now
        days_remaining = max(0, (expires_at - now) // 86400)

        col1, col2, col3, col4 = st.columns(4)
        with col1:
            st.metric("Status", "Expired" if is_expired else "Active")
        with col2:
            st.metric("Expires in", f"{days_remaining} days" if not is_expired else "Expired")
        with col3:
            st.metric("Scopes", ", ".join(scopes) if scopes else "None")
        with col4:
            issued_at = record.get("issued_at", 0)
            from datetime import datetime
            st.metric("Issued", datetime.fromtimestamp(issued_at).strftime("%Y-%m-%d") if issued_at else "Unknown")

        st.caption("Credentials are stored in the OS keyring (Windows Credential Manager). The token is displayed only once at creation.")
    else:
        st.info("No active API credential. Create one to enable local integrations.")

    st.divider()

    # Token management actions
    st.subheader("Credential Management")
    st.markdown("""
**Security notes:**
- Only one active credential exists at a time.
- Creating or rotating a credential invalidates the previous one immediately.
- The token is shown **once only** — store it securely.
- Tokens expire after 90 days.
- All API requests are restricted to loopback (127.0.0.1).
""")

    col1, col2, col3 = st.columns(3)

    with col1:
        if st.button("Create Read Token", type="secondary", use_container_width=True, help="Create a new read-only token (scopes: read)"):
            try:
                token = api.provision_token(("read",))
                st.success("Token created!")
                st.code(token, language=None)
                st.caption("Copy this token now. It will not be shown again.")
                st.rerun()
            except RuntimeError as e:
                if "already exists" in str(e):
                    st.error("A token already exists. Use Rotate Token to replace it.")
                else:
                    st.error(str(e))
            except Exception as e:
                st.error(f"Failed: {e}")

    with col2:
        if st.button("Create Read/Write Token", type="secondary", use_container_width=True, help="Create a new token with read, write, import, export scopes"):
            try:
                token = api.provision_token(("read", "write", "import", "export"))
                st.success("Token created!")
                st.code(token, language=None)
                st.caption("Copy this token now. It will not be shown again.")
                st.rerun()
            except RuntimeError as e:
                if "already exists" in str(e):
                    st.error("A token already exists. Use Rotate Token to replace it.")
                else:
                    st.error(str(e))
            except Exception as e:
                st.error(f"Failed: {e}")

    with col3:
        if st.button("Rotate Token", type="primary", use_container_width=True, help="Replace the current token, preserving its scopes"):
            try:
                token = api.rotate_token()
                st.success("Token rotated!")
                st.code(token, language=None)
                st.caption("Copy this token now. It will not be shown again.")
                st.rerun()
            except RuntimeError as e:
                if "No valid active API token" in str(e):
                    st.error("No token to rotate. Create a new token first.")
                else:
                    st.error(str(e))
            except Exception as e:
                st.error(f"Failed: {e}")

    col4, col5, _ = st.columns(3)
    with col4:
        if st.button("Revoke Token", type="secondary", use_container_width=True, help="Permanently revoke the active token"):
            # Confirmation dialog
            if st.session_state.get("confirm_revoke", False):
                try:
                    revoked = api.revoke_token()
                    if revoked:
                        st.success("Token revoked.")
                    else:
                        st.info("No active token was found.")
                    st.session_state["confirm_revoke"] = False
                    st.rerun()
                except Exception as e:
                    st.error(f"Failed: {e}")
            else:
                st.session_state["confirm_revoke"] = True
                st.warning("Click again to confirm revocation. This cannot be undone.")
        else:
            st.session_state["confirm_revoke"] = False

    with col5:
        if st.button("Start API Server", type="secondary", use_container_width=True, help="Start the local API server on 127.0.0.1:8765"):
            st.info("Run `python run.py api` in a separate terminal to start the API server.")

    st.divider()

    # Endpoint documentation
    st.subheader("API Endpoints")
    st.markdown("""
**Base URL:** `http://127.0.0.1:8765/api/v1`

**Authentication:** Bearer token in Authorization header

| Method | Endpoint | Scopes | Description |
|--------|----------|--------|-------------|
| GET | `/health` | (public) | Health check |
| GET | `/inquiries` | read | List inquiries |
| POST | `/inquiries` | write | Create inquiry |
| GET | `/inquiries/{id}` | read | Get inquiry |
| PATCH | `/inquiries/{id}` | write | Update inquiry |
| PATCH | `/inquiries/{id}/status` | write | Change inquiry status |
| GET | `/inquiries/{id}/followups` | read | List follow-ups |
| POST | `/inquiries/{id}/followups` | write | Create follow-up |
| PATCH | `/followups/{id}/complete` | write | Complete follow-up |
| GET | `/customers/{id}` | read | Get customer |
| POST | `/customers` | write | Create customer |
| GET | `/search` | read | Search records |
| GET | `/metrics/summary` | read | Dashboard summary |
| POST | `/import/csv` | import | Import CSV |
| GET | `/export/inquiries` | export | Export inquiries |

**Rate limits:** 60 requests/minute per token
**Request limit:** 5 MiB body
**Response limit:** 10 MiB
""")


def _check_api_running() -> bool:
    """Check if API server is running on localhost:8765."""
    import socket
    try:
        sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        sock.settimeout(0.5)
        result = sock.connect_ex(("127.0.0.1", 8765))
        sock.close()
        return result == 0
    except Exception:
        return False


@st.cache_resource(show_spinner=False)
def _startup_preflight_report():
    from leadlift.preflight import run_preflight
    return run_preflight()


def main():
    from leadlift.logging_config import setup_logging
    from leadlift.config import get_settings
    settings = get_settings()
    setup_logging(
        log_dir=getattr(settings, 'log_dir', None),
        log_level=getattr(settings, 'log_level', 'INFO'),
        max_bytes=getattr(settings, 'log_max_bytes', 5 * 1024 * 1024),
        backup_count=getattr(settings, 'log_backup_count', 5),
    )
    get_settings()
    render_header()
    # Every entrypoint, including direct Streamlit startup under pytest, must
    # execute the same fail-closed readiness checks. Test fixtures may inject
    # identity for isolated unit tests, but never bypass this production gate.
    try:
        report = _startup_preflight_report()
    except Exception as exc:
        st.error(f"LEADLIFT preflight: BLOCKED — readiness checks could not run ({type(exc).__name__}).")
        st.stop()
    if not report.ready:
        st.error(report.render())
        st.stop()
    from leadlift import auth
    if not auth.is_authenticated():
        render_sign_in_page(auth)
        return

    from leadlift.ui_state import init_session_state
    init_session_state()

    # Sidebar with theme toggle and sign-out
    with st.sidebar:
        st.markdown("---")
        from leadlift.theme import render_theme_toggle
        render_theme_toggle()
        st.markdown("---")
        if st.button("Sign out", key="leadlift_signout", use_container_width=True):
            auth.logout()
            st.rerun()

    nav = st.sidebar.radio(
        "Workspace",
        [
            "Dashboard",
            "Inquiries",
            "Customers",
            "Pipeline",
            "Search",
            "Follow-ups",
            "Import & Export",
            "Intake",
            "Intelligence",
            "Reports",
            "API Management",
            "Settings",
        ],
        key="leadlift_nav",
    )

    if nav == "Dashboard":
        render_dashboard()
    elif nav == "Inquiries":
        render_inquiries()
    elif nav == "Customers":
        from leadlift.ui_pages.customers import render
        render()
    elif nav == "Search":
        from leadlift.ui_pages.search import render
        render()
    elif nav == "Pipeline":
        from leadlift.ui_pages.pipeline import render
        render()
    elif nav == "Import & Export":
        from leadlift.ui_pages.import_export import render
        render()
    elif nav == "Follow-ups":
        render_followups()
    elif nav == "Intake":
        render_intake()
    elif nav == "Intelligence":
        render_process()
    elif nav == "Reports":
        render_reports()
    elif nav == "API Management":
        render_api_management()
    elif nav == "Settings":
        render_settings()


if __name__ == "__main__":
    main()
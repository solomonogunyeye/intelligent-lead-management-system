"""Manual signed-webhook payload review; not an HTTP webhook server."""
from __future__ import annotations
import json
import streamlit as st
from leadlift.config import get_settings


def process_payload(channel: str, adapter, *, auth_field: str):
    st.caption("Manual payload review only. This interface is not a webhook endpoint. Verify provider delivery configuration before using it for operational intake.")
    raw = st.text_area("Webhook JSON payload", height=220, max_chars=65536, key=f"{channel}_payload")
    if auth_field == "signature":
        credential = st.text_input("Provider signature header", type="password", key=f"{channel}_signature")
    else:
        credential = st.text_input("Webhook verification token", type="password", key=f"{channel}_token")
    if st.button("Validate and preview", key=f"{channel}_preview_button"):
        try:
            if not raw or len(raw.encode("utf-8")) > 65536:
                raise ValueError("Provide a JSON payload no larger than 64 KiB")
            payload = json.loads(raw)
            if not isinstance(payload, dict):
                raise ValueError("Payload root must be a JSON object")
            settings = get_settings()
            if auth_field == "signature":
                secret = getattr(settings, f"{channel}_app_secret", "")
                if not secret or not adapter.validate_signature(raw.encode("utf-8"), credential, secret):
                    raise ValueError("Signature verification failed")
                result = adapter.process(payload)
            elif channel == "telegram":
                secret = getattr(settings, "telegram_webhook_secret", "")
                if not secret or not adapter.validate_secret_token(credential, secret):
                    raise ValueError("Webhook token verification failed")
                result = adapter.process(payload)
            else:
                secret = getattr(settings, "website_form_webhook_secret", "")
                if not secret or not adapter.validate_secret(credential, secret):
                    raise ValueError("Webhook token verification failed")
                result = adapter.process(payload, secret=credential, configured_secret=secret)
            st.session_state[f"{channel}_preview_result"] = result
        except Exception:
            st.session_state[f"{channel}_preview_result"] = None
            st.error("Payload validation or authentication failed. Check the JSON and configured secret without sharing credentials.")
    return st.session_state.get(f"{channel}_preview_result")


def confirm_save(result, adapter, channel: str):
    inquiry = getattr(result, "extracted_inquiry", None)
    if inquiry is None:
        st.caption("No new inquiry is available to save")
        return
    st.text("Customer Name: " + str(inquiry.customer_name or "Not provided"))
    st.text("Customer Phone: " + str(inquiry.customer_phone or "Not provided"))
    st.text("Customer Email: " + str(inquiry.customer_email or "Not provided"))
    st.text(inquiry.original_text)
    if st.button("Save reviewed inquiry", key=f"{channel}_save"):
        try:
            adapter.save_confirmed_inquiry(inquiry)
            st.success("Inquiry saved")
            st.session_state.pop(f"{channel}_preview_result", None)
        except Exception:
            st.error("Inquiry could not be saved; check duplicate status and application logs")

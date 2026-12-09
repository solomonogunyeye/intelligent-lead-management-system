"""Centralized local-data import and export operations."""
from __future__ import annotations
import csv,io
import streamlit as st
from leadlift.db import get_db
from leadlift.ui import _sanitize_csv_value
from leadlift.adapters.csv import CSVAdapter
from leadlift.repository import get_repository


def render():
    st.header("Import & export")
    st.caption("Imports are previewed and validated before records are committed. Exports contain sensitive customer data; protect downloaded files.")
    st.subheader("Inquiry import")
    upload=st.file_uploader("Upload inquiry CSV",type=["csv"],max_upload_size=6,key="inquiry_csv_upload")
    if upload:
        try:
            text=upload.getvalue().decode("utf-8-sig",errors="strict")
            adapter=CSVAdapter(); preview=adapter.process(text,preview=True)
            st.text(f"Accepted: {preview.accepted} · Rejected: {preview.rejected} · Duplicates: {preview.duplicates}")
            if preview.preview:
                st.dataframe([{"Customer":i.customer_name or "Unknown","Email":i.customer_email or "","Source":i.source.value,"Received":i.received_at,"Inquiry":i.original_text[:200]} for i in preview.preview[:100]],hide_index=True,use_container_width=True)
                if st.button("Commit inquiry import",type="primary",key="central_inquiry_import"):
                    result=adapter.process(text,preview=False)
                    st.success(f"Added {result.accepted}; rejected {result.rejected}; duplicates {result.duplicates}")
            if preview.errors: st.json(preview.errors)
            if preview.warnings: st.json(preview.warnings)
        except (UnicodeDecodeError,ValueError):
            st.error("The CSV could not be decoded or validated")
    st.divider(); st.subheader("Data exports")
    with get_db() as conn:
        inquiries=conn.execute("SELECT inquiry_id,source,customer_name,customer_email,customer_phone,original_text,status,received_at FROM inquiries ORDER BY received_at DESC LIMIT 10000").fetchall()
        customers=conn.execute("SELECT customer_id,display_name,email,phone,organization,created_at FROM customers WHERE merged_into IS NULL ORDER BY display_name LIMIT 10000").fetchall()
    for label,filename,rows,fields in [
        ("Inquiry records","inquiries.csv",inquiries,["inquiry_id","source","customer_name","customer_email","customer_phone","original_text","status","received_at"]),
        ("Customer records","customers.csv",customers,["customer_id","display_name","email","phone","organization","created_at"])]:
        if rows:
            output=io.StringIO(); writer=csv.writer(output); writer.writerow(fields)
            for row in rows: writer.writerow([_sanitize_csv_value(row[field]) for field in fields])
            st.download_button(f"Download {label}",output.getvalue(),filename,"text/csv",key=f"export_{filename}")
        else: st.info(f"No {label.lower()} available to export")
    st.caption("Exports are limited to the 10,000 most recently received records. Use encrypted backups for full database disaster recovery.")

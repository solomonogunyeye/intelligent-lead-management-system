"""Customer relationship workspace UI."""
from __future__ import annotations
import streamlit as st
from leadlift import workspace
from leadlift.db import get_db


def render():
    st.header("Customers")
    st.caption("Customer records, related inquiry history and internal notes")
    left, right = st.columns([1, 2])
    with left:
        with st.form("create_customer", clear_on_submit=True):
            st.subheader("Add customer")
            name = st.text_input("Name or organization")
            email = st.text_input("Email")
            phone = st.text_input("Phone")
            organization = st.text_input("Organization")
            if st.form_submit_button("Create customer"):
                try:
                    workspace.create_customer(name, email, phone, organization)
                    st.success("Customer created")
                except ValueError as exc:
                    st.error(str(exc))
        with st.expander("Import customer CSV"):
            uploaded=st.file_uploader("Customer CSV (display_name, email, phone, organization)",type=["csv"],max_upload_size=6,key="customer_csv_upload")
            if uploaded:
                raw=uploaded.getvalue()
                try:
                    text=raw.decode("utf-8-sig",errors="strict")
                    preview_import=workspace.import_customers_csv(text,commit=False)
                    st.text(f"Ready: {preview_import['accepted']} · Existing duplicates: {preview_import['duplicates']} · Invalid rows: {len(preview_import['errors'])}")
                    if preview_import["preview"]:
                        st.dataframe(preview_import["preview"][:100],hide_index=True,use_container_width=True)
                    if preview_import["errors"]: st.json(preview_import["errors"])
                    st.caption("Records with an existing email are skipped for manual review; the importer never merges customers.")
                    if preview_import["accepted"] and st.button("Import validated customers",key="customer_csv_commit"):
                        committed=workspace.import_customers_csv(text,commit=True)
                        st.success(f"Imported {committed['accepted']} · Skipped duplicates {committed['duplicates']}")
                        st.rerun()
                except (UnicodeDecodeError,ValueError):
                    st.error("CSV is invalid or exceeds the documented limits")
        query = st.text_input("Find a customer")
        matches = workspace.find_possible_duplicates(query) if query else []
        if query:
            st.dataframe(matches, hide_index=True, use_container_width=True)
        with get_db() as conn:
            records = conn.execute("SELECT customer_id,display_name,email FROM customers WHERE merged_into IS NULL ORDER BY display_name LIMIT 500").fetchall()
        options = {f"{r['display_name']} · {r['email'] or 'no email'}": r['customer_id'] for r in records}
        selected = st.selectbox("Open customer profile", [""] + list(options))
    with right:
        if selected:
            profile = workspace.customer_profile(options[selected])
            if profile:
                customer = profile["customer"]
                st.subheader(customer["display_name"])
                st.text("Email: " + str(customer["email"] or "Not provided") + " · Phone: " + str(customer["phone"] or "Not provided"))
                st.text("Organization: " + str(customer["organization"] or "Not provided"))
                with get_db() as conn:
                    unlinked = conn.execute("SELECT inquiry_id,customer_name,status FROM inquiries WHERE customer_id IS NULL ORDER BY received_at DESC LIMIT 200").fetchall()
                if unlinked:
                    inquiry_map = {f"{r['inquiry_id']} · {r['customer_name'] or 'Unknown'} · {r['status']}": r['inquiry_id'] for r in unlinked}
                    with st.form("link_customer_inquiry"):
                        to_link = st.selectbox("Associate an existing inquiry", list(inquiry_map))
                        if st.form_submit_button("Link inquiry"):
                            try:
                                workspace.link_inquiry_customer(inquiry_map[to_link], customer["customer_id"])
                                st.success("Inquiry linked")
                                st.rerun()
                            except ValueError as exc:
                                st.error(str(exc))
                st.markdown("#### Inquiries")
                st.dataframe([{ "Reference": r["inquiry_id"], "Status": r["status"], "Received": r["received_at"], "Summary": r["requested_service"] or "—" } for r in profile["inquiries"]], hide_index=True, use_container_width=True)
                st.markdown("#### Activity")
                st.dataframe([{ "Changed": r["changed_at"], "From": r["previous_status"] or "—", "To": r["new_status"], "Reason": r["reason"] or "" } for r in profile["status_history"]], hide_index=True, use_container_width=True)
                st.markdown("#### Follow-ups")
                st.dataframe([{ "Due": r["due_at"], "Description": r["description"], "Assigned": r["assigned_to"] or "Unassigned", "Complete": bool(r["completed"]) } for r in profile["followups"]], hide_index=True, use_container_width=True)
                with st.form("customer_note", clear_on_submit=True):
                    note = st.text_area("Internal note")
                    if st.form_submit_button("Add note"):
                        try:
                            workspace.add_customer_note(customer["customer_id"], note)
                            st.success("Note added")
                        except ValueError as exc:
                            st.error(str(exc))
                for item in profile["notes"]:
                    st.text(f"{item['created_at']} · {item['note']}")
    st.divider()
    st.subheader("Communication templates")
    with st.form("template_form", clear_on_submit=True):
        t_name = st.text_input("Template name")
        t_category = st.selectbox("Category", ["Acknowledgement", "Follow-up", "Appointment", "Information request", "Proposal", "Update", "Closing"])
        t_body = st.text_area("Draft text", help="Tokens: {customer_name}, {inquiry_reference}, {assigned_representative}, {inquiry_status}, {relevant_date}, {business_contact}")
        if st.form_submit_button("Save template"):
            try:
                workspace.save_template(t_name, t_category, t_body)
                st.success("Template saved; it is a draft only and is never sent automatically")
            except ValueError as exc:
                st.error(str(exc))
    with get_db() as conn:
        templates = conn.execute("SELECT name,category,body,updated_at FROM communication_templates ORDER BY name LIMIT 100").fetchall()
    if templates:
        st.dataframe([dict(t) for t in templates], hide_index=True, use_container_width=True)

    st.subheader("Customer export")
    with get_db() as conn:
        export_rows=conn.execute("SELECT customer_id,display_name,email,phone,organization,created_at FROM customers WHERE merged_into IS NULL ORDER BY display_name LIMIT 10000").fetchall()
    if export_rows:
        import csv,io
        from leadlift.ui import _sanitize_csv_value
        output=io.StringIO(); writer=csv.writer(output)
        writer.writerow(["customer_id","display_name","email","phone","organization","created_at"])
        for row in export_rows: writer.writerow([_sanitize_csv_value(row[k]) for k in ("customer_id","display_name","email","phone","organization","created_at")])
        st.download_button("Download customer CSV",output.getvalue(),"customers.csv","text/csv")
        st.caption("Exports include customer contact data; store the downloaded file securely.")
    else:
        st.info("No customers to export")

    with st.expander("Merge duplicate customer records", expanded=False):
        if len(records) < 2:
            st.caption("At least two customer records are required")
        else:
            labels = {f"{r['display_name']} · {r['customer_id'][:8]}": r['customer_id'] for r in records}
            with st.form("merge_customer_records"):
                source_label = st.selectbox("Record to merge from", list(labels))
                target_label = st.selectbox("Keep this record", list(labels), index=1)
                confirmed = st.checkbox("I reviewed both records and confirm their history should be combined")
                submitted = st.form_submit_button("Merge records")
                if submitted:
                    try:
                        workspace.merge_customers(labels[source_label], labels[target_label], confirmed=confirmed)
                        st.success("Customer history merged and audited")
                        st.rerun()
                    except ValueError as exc:
                        st.error(str(exc))

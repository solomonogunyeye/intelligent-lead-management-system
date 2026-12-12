"""Regression tests for the additive customer-workspace services."""
import json
import pytest

from leadlift.workspace import create_customer, customer_profile, add_customer_note, merge_customers, save_template, render_template, save_view
from leadlift.db import get_db


def test_customer_profile_note_and_explicit_merge(isolated_database):
    first = create_customer("Northwind", "hello@northwind.example")
    second = create_customer("Northwind Ltd", "other@northwind.example")
    with get_db() as db:
        db.execute("INSERT INTO inquiries(inquiry_id,customer_id,original_text,received_at,first_observed_at) VALUES(?,?,?,?,?)",
                   ("inq-workspace", first, "Need help", "2026-01-01", "2026-01-01"))
        db.commit()
    add_customer_note(first, "Call on Tuesday")
    profile = customer_profile(first)
    assert profile["inquiries"][0]["inquiry_id"] == "inq-workspace"
    assert profile["notes"][0]["note"] == "Call on Tuesday"
    with pytest.raises(ValueError):
        merge_customers(first, second)
    merge_customers(first, second, confirmed=True)
    with get_db() as db:
        assert db.execute("SELECT customer_id FROM inquiries WHERE inquiry_id='inq-workspace'").fetchone()[0] == second
        assert db.execute("SELECT action FROM audit_events WHERE entity_id=?", (first,)).fetchone()[0] == "customer_merge"


def test_templates_are_plain_text_and_saved_filters_are_json(isolated_database):
    save_template("Follow up", "follow-up", "Hello {customer_name}, ref {inquiry_reference}")
    assert render_template("Hi {customer_name}: {untrusted}", {"customer_name": "Sam"}) == "Hi Sam: {untrusted}"
    view_id = save_view("Open work", {"status": "New", "assigned_to": "me"})
    with get_db() as db:
        saved = db.execute("SELECT filters_json FROM saved_views WHERE view_id=?", (view_id,)).fetchone()[0]
    assert json.loads(saved)["status"] == "New"
    with pytest.raises(ValueError):
        save_view("x" * 101, {})

import pytest
from leadlift.db import get_db
from leadlift.workflows import configure_followup_rule, followup_recommendations, create_recommended_followups, transition_inquiry
from leadlift.models import InquiryStatus
from leadlift.repository import InquiryRepository


def test_configured_followup_recommendation_and_materialization(isolated_database):
    rule = configure_followup_rule("New inquiry SLA", InquiryStatus.NEW.value, 24)
    with get_db() as conn:
        conn.execute("INSERT INTO inquiries(inquiry_id,source,original_text,received_at,first_observed_at,updated_at,status) VALUES(?,?,?,?,?,?,?)",
                     ("work-inq", "manual", "A message", "2020-01-01", "2020-01-01", "2020-01-01", InquiryStatus.NEW.value))
        conn.commit()
    rows = followup_recommendations()
    assert rows[0]["rule_id"] == rule
    assert create_recommended_followups() == 1
    assert create_recommended_followups() == 0
    with get_db() as conn:
        assert conn.execute("SELECT COUNT(*) FROM follow_up_tasks WHERE inquiry_id='work-inq'").fetchone()[0] == 1
    with pytest.raises(ValueError):
        configure_followup_rule("x", "not-real", 4)


def test_pipeline_uses_status_graph_and_required_contact(isolated_database):
    with get_db() as conn:
        conn.execute("INSERT INTO inquiries(inquiry_id,source,original_text,received_at,first_observed_at,status) VALUES(?,?,?,?,?,?)",
                     ("pipeline-inq", "manual", "A message", "2026-01-01", "2026-01-01", InquiryStatus.NEW.value))
        conn.commit()
    with pytest.raises(ValueError, match="not in the allowed workflow"):
        transition_inquiry("pipeline-inq", InquiryStatus.WON.value)
    transition_inquiry("pipeline-inq", InquiryStatus.REVIEWED.value)

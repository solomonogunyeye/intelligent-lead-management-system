import pytest
from leadlift.db import get_db
from leadlift.models import InquiryStatus
from leadlift.pipeline import get_pipeline,configure_pipeline
from leadlift.workflows import transition_inquiry


def test_configure_stages_and_disable_transition(isolated_database):
    config=get_pipeline()
    order=[r["status"] for r in reversed(config["stages"])]
    enabled={(r["from_status"],r["to_status"]) for r in config["transitions"] if r["enabled"]}
    enabled.discard((InquiryStatus.NEW.value,InquiryStatus.REVIEWED.value))
    configure_pipeline(order,set(order),enabled)
    assert get_pipeline()["stages"][0]["status"]==order[0]
    with get_db() as conn:
        conn.execute("INSERT INTO inquiries(inquiry_id,source,original_text,received_at,first_observed_at,status) VALUES(?,?,?,?,?,?)",
                     ("pipeline-locked","manual","A message","2026-01-01","2026-01-01",InquiryStatus.NEW.value))
        conn.commit()
    with pytest.raises(ValueError,match="disabled"):
        transition_inquiry("pipeline-locked",InquiryStatus.REVIEWED.value)
    with pytest.raises(ValueError,match="exactly once"):
        configure_pipeline(order[:-1],set(order),enabled)
    with get_db() as conn:
        assert conn.execute("SELECT COUNT(*) FROM audit_events WHERE action='pipeline_configure'").fetchone()[0]==1
        assert conn.execute("SELECT actor_id FROM audit_events WHERE action='pipeline_configure'").fetchone()[0]=="test-admin"

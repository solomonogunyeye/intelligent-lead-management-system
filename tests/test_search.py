import pytest
from leadlift.db import get_db
from leadlift.search import unified_search
from leadlift.workspace import create_customer, add_customer_note


def test_unified_search_all_types_pagination_and_malicious_literals(isolated_database):
    cid=create_customer("A%_Company", "literal@example.test")
    add_customer_note(cid,"call after 6pm")
    with get_db() as conn:
        conn.execute("INSERT INTO inquiries(inquiry_id,customer_id,customer_name,customer_email,source,original_text,received_at,first_observed_at,status,priority_score) VALUES(?,?,?,?,?,?,?,?,?,?)",
                     ("REF-OR-1",cid,"A%_Company","literal@example.test","manual","Need a site", "2026-01-01", "2026-01-01", "New",0.8))
        conn.execute("INSERT INTO follow_up_tasks(task_id,inquiry_id,description,due_at,assigned_to) VALUES(?,?,?,?,?)",
                     ("task-1","REF-OR-1","call tomorrow","2026-01-04","Ari"))
        conn.execute("INSERT INTO response_drafts(draft_id,inquiry_id,draft_text,generated_by) VALUES(?,?,?,?)",
                     ("draft-1","REF-OR-1","Thanks for your inquiry","template"))
        conn.commit()
    result=unified_search("A%_Company")
    assert result["total"] >= 2
    assert "customer" in {r["entity_type"] for r in result["items"]}
    assert "inquiry" in {r["entity_type"] for r in result["items"]}
    assert unified_search("call after 6pm")["items"][0]["entity_type"]=="note"
    assert unified_search("tomorrow",entity_types=("followup",),assigned_to="Ari")["total"]==1
    assert unified_search("Thanks for your inquiry",entity_types=("draft",))["total"]==1
    assert unified_search("' OR 1=1 --")["total"]==0
    assert unified_search("A%_Company",entity_types=("customer",),limit=1,offset=1)["total"]==1
    with pytest.raises(ValueError): unified_search("anything",entity_types=("users",))

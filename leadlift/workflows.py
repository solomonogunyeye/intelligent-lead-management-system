"""Deterministic, opt-in follow-up rules and validated inquiry workflow actions."""
from __future__ import annotations
import uuid
from leadlift.db import get_db
from leadlift.models import InquiryStatus
from leadlift.status import StatusManager


def configure_followup_rule(name: str, status: str, delay_hours: int, active: bool = True) -> str:
    if not name.strip() or len(name) > 120:
        raise ValueError("Rule name is required and limited to 120 characters")
    if status not in {x.value for x in InquiryStatus}:
        raise ValueError("Unknown inquiry status")
    if not isinstance(delay_hours, int) or not 1 <= delay_hours <= 8760:
        raise ValueError("Delay must be between 1 and 8760 hours")
    rule_id = str(uuid.uuid4())
    with get_db() as conn:
        conn.execute("INSERT INTO followup_rules(rule_id,name,status,delay_hours,active) VALUES(?,?,?,?,?)",
                     (rule_id,name.strip(),status,delay_hours,int(bool(active))))
        conn.commit()
    return rule_id


def followup_recommendations(limit: int = 100) -> list[dict]:
    """Return due unanswered inquiries under active rules; no messages are sent."""
    limit = max(1, min(int(limit), 500))
    with get_db() as conn:
        rows = conn.execute("""SELECT i.inquiry_id,i.customer_name,i.status,i.updated_at,r.rule_id,r.name AS rule_name,
          r.delay_hours,datetime(i.updated_at,'+' || r.delay_hours || ' hours') AS due_at
          FROM inquiries i JOIN followup_rules r ON r.status=i.status AND r.active=1
          WHERE datetime(i.updated_at,'+' || r.delay_hours || ' hours') <= datetime('now')
            AND NOT EXISTS (SELECT 1 FROM follow_up_tasks t WHERE t.inquiry_id=i.inquiry_id AND t.completed=0)
          ORDER BY due_at LIMIT ?""", (limit,)).fetchall()
        return [dict(row) for row in rows]


def create_recommended_followups(limit: int = 100) -> int:
    """Materialize the recommendation queue into tasks; caller explicitly triggers it."""
    suggestions = followup_recommendations(limit)
    if not suggestions:
        return 0
    inserted = 0
    with get_db() as conn:
        conn.execute("BEGIN IMMEDIATE")
        for item in suggestions:
            existing = conn.execute("SELECT 1 FROM follow_up_tasks WHERE inquiry_id=? AND completed=0", (item["inquiry_id"],)).fetchone()
            if existing:
                continue
            conn.execute("INSERT INTO follow_up_tasks(task_id,inquiry_id,description,due_at,assigned_to) VALUES(?,?,?,?,?)",
                (str(uuid.uuid4()),item["inquiry_id"],f"Follow-up recommended: {item['rule_name']}",item["due_at"],None))
            inserted += 1
        conn.commit()
    return inserted


def transition_inquiry(inquiry_id: str, new_status: str, reason: str = "") -> None:
    """Atomically apply an administrator-configured canonical transition."""
    try:
        target=InquiryStatus(new_status)
    except ValueError as exc:
        raise ValueError("Unknown inquiry status") from exc
    with get_db() as conn:
        conn.execute("BEGIN IMMEDIATE")
        row=conn.execute("SELECT status,customer_name,customer_email,customer_phone FROM inquiries WHERE inquiry_id=?",(inquiry_id,)).fetchone()
        if row is None:
            raise ValueError("Inquiry not found")
        try: current=InquiryStatus(row["status"])
        except ValueError as exc: raise ValueError("Inquiry has an unsupported current stage") from exc
        if current==target:
            conn.rollback()
            return
        if StatusManager.validate_transition(current,target):
            raise ValueError(f"Transition from {current.value} to {target.value} is not in the allowed workflow")
        active=conn.execute("SELECT active FROM pipeline_stages WHERE status=?",(target.value,)).fetchone()
        edge=conn.execute("SELECT enabled FROM pipeline_transitions WHERE from_status=? AND to_status=?",(current.value,target.value)).fetchone()
        if not active or not active["active"] or not edge or not edge["enabled"]:
            raise ValueError("This pipeline stage or transition is disabled")
        if target in {InquiryStatus.QUALIFIED,InquiryStatus.PROPOSAL_SENT,InquiryStatus.WON} and not (row["customer_name"] or row["customer_email"] or row["customer_phone"]):
            raise ValueError("Add customer contact information before moving to this stage")
        import json
        from datetime import datetime,timezone
        timestamp=datetime.now(timezone.utc).isoformat().replace("+00:00","Z")
        cursor=conn.execute("UPDATE inquiries SET status=?,updated_at=? WHERE inquiry_id=? AND status=?",(target.value,timestamp,inquiry_id,current.value))
        if cursor.rowcount!=1:
            raise RuntimeError("Inquiry changed concurrently; reload and try again")
        conn.execute("INSERT INTO status_history(inquiry_id,previous_status,new_status,changed_at,reason) VALUES(?,?,?,?,?)",
                     (inquiry_id,current.value,target.value,timestamp,(reason or "User transition")[:500]))
        conn.execute("INSERT INTO audit_events(event_id,action,entity_type,entity_id,details_json,created_at) VALUES(?,?,?,?,?,?)",
                     (str(uuid.uuid4()),"pipeline_transition","inquiry",inquiry_id,json.dumps({"from":current.value,"to":target.value}),timestamp))
        conn.commit()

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
    """Transition through the existing canonical status graph with audit history."""
    try:
        target = InquiryStatus(new_status)
    except ValueError as exc:
        raise ValueError("Unknown inquiry status") from exc
    from leadlift.repository import get_repository
    record = get_repository().get(inquiry_id)
    if record is None:
        raise ValueError("Inquiry not found")
    error = StatusManager.validate_transition(record.status, target)
    if error:
        raise ValueError(error)
    if target in {InquiryStatus.QUALIFIED, InquiryStatus.PROPOSAL_SENT, InquiryStatus.WON} and not (record.customer_name or record.customer_email or record.customer_phone):
        raise ValueError("Add customer contact information before moving to this stage")
    # Repository records status history in a single transaction with update.
    get_repository().update_status(inquiry_id, target, (reason or "User transition")[:500])

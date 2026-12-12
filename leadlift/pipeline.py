"""Single-operator pipeline stage administration constrained to canonical statuses."""
from __future__ import annotations
import json, uuid
from leadlift.db import get_db
from leadlift.models import InquiryStatus


def get_pipeline():
    with get_db() as conn:
        stages=[dict(r) for r in conn.execute("SELECT status,position,active FROM pipeline_stages ORDER BY position")]
        transitions=[dict(r) for r in conn.execute("SELECT from_status,to_status,enabled FROM pipeline_transitions ORDER BY from_status,to_status")]
    return {"stages":stages,"transitions":transitions}


def configure_pipeline(order: list[str], active_statuses: set[str], enabled_edges: set[tuple[str,str]]) -> None:
    canonical={s.value for s in InquiryStatus}
    if len(order)!=len(canonical) or set(order)!=canonical:
        raise ValueError("Pipeline must contain each existing inquiry status exactly once")
    if not active_statuses <= canonical:
        raise ValueError("Unknown pipeline stage")
    allowed={(source.value,target.value) for source,targets in InquiryStatus.valid_transitions().items() for target in targets}
    if not enabled_edges <= allowed:
        raise ValueError("Transition configuration contains an unsupported status transition")
    with get_db() as conn:
        conn.execute("BEGIN IMMEDIATE")
        conn.execute("UPDATE pipeline_stages SET position=position+1000")
        for pos,status in enumerate(order):
            conn.execute("UPDATE pipeline_stages SET position=?,active=?,updated_at=datetime('now') WHERE status=?",(pos,int(status in active_statuses),status))
        for source,target in allowed:
            conn.execute("UPDATE pipeline_transitions SET enabled=? WHERE from_status=? AND to_status=?",(int((source,target) in enabled_edges),source,target))
        details=json.dumps({"stage_order":order,"active":sorted(active_statuses),"enabled_transitions":[list(e) for e in sorted(enabled_edges)]})
        conn.execute("INSERT INTO audit_events(event_id,action,entity_type,entity_id,details_json) VALUES(?,?,?,?,?)",
                     (str(uuid.uuid4()),"pipeline_configure","pipeline","global",details))
        conn.commit()

"""Bounded, parameterized cross-entity search for the single-operator workspace."""
from __future__ import annotations
from typing import Any
from leadlift.db import get_db


def unified_search(query: str, *, entity_types: tuple[str, ...] | None = None,
                   status: str | None = None, priority_min: float | None = None,
                   date_from: str | None = None, date_to: str | None = None,
                   assigned_to: str | None = None, limit: int = 50, offset: int = 0) -> dict[str, Any]:
    """Search authorized local records using SQL-backed pagination.

    LEADLIFT currently has a single local operator, not a multi-user ACL model.
    Query identifiers are static constants; all user values are bound parameters.
    """
    term = (query or "").strip()[:200]
    if not term:
        return {"total": 0, "items": []}
    escaped = term.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    pattern = f"%{escaped}%"
    available = {"inquiry", "customer", "note", "followup", "draft"}
    selected = set(entity_types or available)
    if not selected or not selected <= available:
        raise ValueError("Unsupported search entity type")
    limit = max(1, min(int(limit), 200))
    offset = max(0, min(int(offset), 1_000_000))
    filters: list[str] = []
    params: list[Any] = []
    if status:
        if len(status) > 40:
            raise ValueError("Invalid status filter")
        filters.append("i.status = ?")
        params.append(status)
    if priority_min is not None:
        value = float(priority_min)
        if not 0 <= value <= 1:
            raise ValueError("Priority filter must be in the range 0 to 1")
        filters.append("i.priority_score >= ?")
        params.append(value)
    if date_from:
        filters.append("i.received_at >= ?")
        params.append(date_from[:30])
    if date_to:
        filters.append("i.received_at <= ?")
        params.append(date_to[:30])
    if assigned_to:
        filters.append("EXISTS (SELECT 1 FROM follow_up_tasks assigned_task WHERE assigned_task.inquiry_id=i.inquiry_id AND assigned_task.assigned_to = ?)")
        params.append(assigned_to[:120])
    inquiry_where = " AND ".join(filters) or "1=1"
    specs = {
      "inquiry": ("SELECT 'inquiry' entity_type,i.inquiry_id entity_id,COALESCE(i.customer_name,'') title,"
        "substr(i.original_text,1,300) snippet,i.status status,i.updated_at updated_at "
        "FROM inquiries i "
        "WHERE (i.inquiry_id LIKE ? ESCAPE '\\' OR i.customer_name LIKE ? ESCAPE '\\' OR i.customer_email LIKE ? ESCAPE '\\' "
        "OR i.customer_phone LIKE ? ESCAPE '\\' OR i.organization LIKE ? ESCAPE '\\' OR i.original_text LIKE ? ESCAPE '\\') AND "+inquiry_where,
        [pattern]*6+params),
      "customer": ("SELECT 'customer' entity_type,c.customer_id entity_id,c.display_name title,COALESCE(c.email,'') snippet,"
        "'Customer' status,c.updated_at updated_at FROM customers c WHERE c.merged_into IS NULL AND "
        "(c.display_name LIKE ? ESCAPE '\\' OR c.email LIKE ? ESCAPE '\\' OR c.phone LIKE ? ESCAPE '\\' OR c.organization LIKE ? ESCAPE '\\')",
        [pattern]*4),
      "note": ("SELECT 'note' entity_type,n.note_id entity_id,c.display_name title,substr(n.note,1,300) snippet,"
        "'Note' status,n.created_at updated_at FROM customer_notes n JOIN customers c ON c.customer_id=n.customer_id "
        "WHERE c.merged_into IS NULL AND n.note LIKE ? ESCAPE '\\'", [pattern]),
      "followup": ("SELECT 'followup' entity_type,t.task_id entity_id,COALESCE(i.customer_name,'Unknown') title,"
        "substr(t.description,1,300) snippet,CASE WHEN t.completed=1 THEN 'Completed' ELSE 'Open' END status,t.updated_at updated_at "
        "FROM follow_up_tasks t JOIN inquiries i ON i.inquiry_id=t.inquiry_id WHERE t.description LIKE ? ESCAPE '\\'"
        +( " AND t.assigned_to = ?" if assigned_to else ""), [pattern]+([assigned_to[:120]] if assigned_to else [])),
      "draft": ("SELECT 'draft' entity_type,d.draft_id entity_id,COALESCE(i.customer_name,'Unknown') title,"
        "substr(d.draft_text,1,300) snippet,d.status status,d.updated_at updated_at FROM response_drafts d "
        "JOIN inquiries i ON i.inquiry_id=d.inquiry_id WHERE d.draft_text LIKE ? ESCAPE '\\'", [pattern]),
    }
    unions=[]; all_params=[]
    for kind in ("inquiry","customer","note","followup","draft"):
        if kind in selected:
            sql, values=specs[kind]; unions.append(sql); all_params.extend(values)
    combined=" UNION ALL ".join(unions)
    with get_db() as conn:
        total=conn.execute(f"SELECT COUNT(*) FROM ({combined})", all_params).fetchone()[0]
        rows=conn.execute(f"SELECT * FROM ({combined}) ORDER BY updated_at DESC LIMIT ? OFFSET ?", all_params+[limit,offset]).fetchall()
        return {"total": int(total), "items": [dict(row) for row in rows], "limit": limit, "offset": offset}

"""Shared customer workspace utilities for profile, template and saved-view workflows.

All SQL values are bound parameters. This module adds opt-in product workflows
without changing existing intake or sending communications automatically.
"""
from __future__ import annotations

import json
import re
import uuid
from typing import Any

from leadlift.db import get_db


def _id() -> str:
    return str(uuid.uuid4())


def find_possible_duplicates(query: str, limit: int = 50) -> list[dict[str, Any]]:
    """Return possible identity matches for human review; never merges records."""
    if not query or not query.strip():
        return []
    limit = max(1, min(int(limit), 200))
    term = query.strip()[:200]
    with get_db() as conn:
        rows = conn.execute("""SELECT customer_id,display_name,email,phone,organization
          FROM customers WHERE merged_into IS NULL AND
          (lower(email)=lower(?) OR lower(display_name) LIKE lower(?) OR phone LIKE ?)
          ORDER BY display_name LIMIT ?""", (term, f"%{term}%", f"%{term}%", limit)).fetchall()
        return [dict(r) for r in rows]


def create_customer(display_name: str, email: str = "", phone: str = "", organization: str = "") -> str:
    name = (display_name or "").strip()
    if not name or len(name) > 200:
        raise ValueError("A customer name of 1–200 characters is required")
    if email and (len(email) > 254 or not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email)):
        raise ValueError("Invalid email address")
    cid = _id()
    with get_db() as conn:
        conn.execute("INSERT INTO customers(customer_id,display_name,email,phone,organization) VALUES(?,?,?,?,?)",
                     (cid, name, email or None, phone[:80] or None, organization[:200] or None))
        conn.commit()
    return cid


def customer_profile(customer_id: str) -> dict[str, Any] | None:
    """Fetch identity and related inquiries, notes, follow-ups and status history."""
    with get_db() as conn:
        customer = conn.execute("SELECT * FROM customers WHERE customer_id=? AND merged_into IS NULL", (customer_id,)).fetchone()
        if not customer:
            return None
        inquiries = conn.execute("SELECT * FROM inquiries WHERE customer_id=? ORDER BY received_at DESC LIMIT 500", (customer_id,)).fetchall()
        notes = conn.execute("SELECT * FROM customer_notes WHERE customer_id=? ORDER BY created_at DESC LIMIT 200", (customer_id,)).fetchall()
        ids = [r["inquiry_id"] for r in inquiries]
        tasks = []
        history = []
        for iid in ids:
            tasks.extend(dict(r) for r in conn.execute("SELECT * FROM follow_up_tasks WHERE inquiry_id=? ORDER BY due_at", (iid,)))
            history.extend(dict(r) for r in conn.execute("SELECT * FROM status_history WHERE inquiry_id=? ORDER BY changed_at", (iid,)))
        return {"customer": dict(customer), "inquiries": [dict(r) for r in inquiries],
                "notes": [dict(r) for r in notes], "followups": tasks, "status_history": history}


def link_inquiry_customer(inquiry_id: str, customer_id: str) -> None:
    """Attach an existing inquiry to an active customer with an audit trail."""
    with get_db() as conn:
        conn.execute("BEGIN IMMEDIATE")
        customer = conn.execute("SELECT 1 FROM customers WHERE customer_id=? AND merged_into IS NULL", (customer_id,)).fetchone()
        inquiry = conn.execute("SELECT 1 FROM inquiries WHERE inquiry_id=?", (inquiry_id,)).fetchone()
        if not customer or not inquiry:
            raise ValueError("Active customer and inquiry must both exist")
        conn.execute("UPDATE inquiries SET customer_id=?,updated_at=datetime('now') WHERE inquiry_id=?", (customer_id, inquiry_id))
        conn.execute("INSERT INTO audit_events(event_id,action,entity_type,entity_id,details_json) VALUES(?,?,?,?,?)",
                     (_id(), "inquiry_customer_link", "inquiry", inquiry_id, json.dumps({"customer_id": customer_id})))
        conn.commit()


def add_customer_note(customer_id: str, note: str) -> str:
    text = (note or "").strip()
    if not text or len(text) > 10000:
        raise ValueError("Note must contain 1–10000 characters")
    nid = _id()
    with get_db() as conn:
        conn.execute("INSERT INTO customer_notes(note_id,customer_id,note) VALUES(?,?,?)", (nid, customer_id, text))
        conn.commit()
    return nid


def merge_customers(source_id: str, target_id: str, *, confirmed: bool = False) -> None:
    """Explicitly merge identities; retain and reassign all inquiry history."""
    if not confirmed:
        raise ValueError("Explicit confirmation is required")
    if source_id == target_id:
        raise ValueError("Cannot merge a customer into itself")
    with get_db() as conn:
        conn.execute("BEGIN IMMEDIATE")
        source = conn.execute("SELECT customer_id FROM customers WHERE customer_id=? AND merged_into IS NULL", (source_id,)).fetchone()
        target = conn.execute("SELECT customer_id FROM customers WHERE customer_id=? AND merged_into IS NULL", (target_id,)).fetchone()
        if not source or not target:
            raise ValueError("Both active customer records must exist")
        conn.execute("UPDATE inquiries SET customer_id=? WHERE customer_id=?", (target_id, source_id))
        conn.execute("UPDATE customer_notes SET customer_id=? WHERE customer_id=?", (target_id, source_id))
        conn.execute("UPDATE customers SET merged_into=?,updated_at=datetime('now') WHERE customer_id=?", (target_id, source_id))
        conn.execute("INSERT INTO audit_events(event_id,action,entity_type,entity_id,details_json) VALUES(?,?,?,?,?)",
                     (_id(), "customer_merge", "customer", source_id, json.dumps({"target_id": target_id})))
        conn.commit()


def save_template(name: str, category: str, body: str, template_id: str | None = None) -> str:
    """Store a draft template; placeholder rendering is safe text substitution."""
    name, category, body = name.strip(), category.strip(), body.strip()
    if not name or len(name) > 160 or not category or len(body) > 20000:
        raise ValueError("Template requires a name, category and body under 20,000 characters")
    tid = template_id or _id()
    with get_db() as conn:
        conn.execute("""INSERT INTO communication_templates(template_id,name,category,body) VALUES(?,?,?,?)
          ON CONFLICT(template_id) DO UPDATE SET name=excluded.name,category=excluded.category,body=excluded.body,updated_at=datetime('now')""",
          (tid, name, category, body))
        conn.commit()
    return tid


def render_template(body: str, context: dict[str, str]) -> str:
    """Substitute only documented plain-text tokens, leaving unknown tokens untouched."""
    allowed = {"customer_name", "inquiry_reference", "assigned_representative", "inquiry_status", "relevant_date", "business_contact"}
    return re.sub(r"\{([a-z_]+)\}", lambda m: str(context.get(m.group(1), m.group(0))) if m.group(1) in allowed else m.group(0), body)


def save_view(name: str, filters: dict[str, Any]) -> str:
    if not name.strip() or len(name) > 100:
        raise ValueError("View name is required and must be under 100 characters")
    # Views may only persist simple filter values; bounded JSON avoids abuse.
    encoded = json.dumps(filters, allow_nan=False)
    if len(encoded) > 8000:
        raise ValueError("Filter configuration is too large")
    vid = _id()
    with get_db() as conn:
        conn.execute("INSERT INTO saved_views(view_id,name,filters_json) VALUES(?,?,?)", (vid, name.strip(), encoded))
        conn.commit()
    return vid


def import_customers_csv(content: str, *, commit: bool = False) -> dict[str, Any]:
    """Validate/preview customer CSV and optionally commit valid non-duplicates atomically.

    Accepted headers: display_name (required), email, phone, organization.
    Duplicate emails are reported and skipped; no automatic merge occurs.
    """
    import csv, io
    if not isinstance(content,str) or len(content.encode("utf-8"))>5*1024*1024:
        raise ValueError("Customer CSV must be no larger than 5 MiB")
    reader=csv.DictReader(io.StringIO(content))
    headers={str(x or "").strip().lower() for x in (reader.fieldnames or [])}
    if "display_name" not in headers:
        raise ValueError("CSV requires a display_name header")
    rows=[]; errors=[]; seen=set()
    for line,row in enumerate(reader,start=2):
        if line>5002:
            raise ValueError("Customer import is limited to 5,000 data rows")
        clean={str(k or "").strip().lower():str(v or "").strip() for k,v in row.items() if k}
        name=clean.get("display_name","")
        email=clean.get("email","").lower()
        if not name or len(name)>200:
            errors.append({"row":line,"error":"display_name is required and limited to 200 characters"}); continue
        if email and (len(email)>254 or not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+",email)):
            errors.append({"row":line,"error":"email address is invalid"}); continue
        if email and email in seen:
            errors.append({"row":line,"error":"duplicate email within this file; review manually"}); continue
        if email: seen.add(email)
        rows.append({"display_name":name,"email":email or None,"phone":clean.get("phone","")[:80] or None,
                     "organization":clean.get("organization","")[:200] or None,"row":line})
    with get_db() as conn:
        existing={str(r[0]).lower() for r in conn.execute("SELECT email FROM customers WHERE email IS NOT NULL AND merged_into IS NULL")}
        ready=[]; duplicates=[]
        for row in rows:
            (duplicates if row["email"] and row["email"] in existing else ready).append(row)
        if not commit:
            return {"accepted":len(ready),"duplicates":len(duplicates),"errors":errors,"preview":ready[:100]}
        conn.execute("BEGIN IMMEDIATE")
        committed=[]
        for row in ready:
            if row["email"] and conn.execute("SELECT 1 FROM customers WHERE lower(email)=lower(?) AND merged_into IS NULL",(row["email"],)).fetchone():
                duplicates.append(row); continue
            cid=_id()
            conn.execute("INSERT INTO customers(customer_id,display_name,email,phone,organization) VALUES(?,?,?,?,?)",
                (cid,row["display_name"],row["email"],row["phone"],row["organization"]))
            committed.append(cid)
        conn.execute("INSERT INTO audit_events(event_id,action,entity_type,entity_id,details_json) VALUES(?,?,?,?,?)",
            (_id(),"customer_import","import",str(len(committed)),json.dumps({"count":len(committed),"skipped_duplicates":len(duplicates),"errors":len(errors)})))
        conn.commit()
        return {"accepted":len(committed),"duplicates":len(duplicates),"errors":errors,"preview":ready[:100]}

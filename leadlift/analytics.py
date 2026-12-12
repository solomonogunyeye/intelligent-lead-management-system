"""Recorded-data-only performance metrics with explicit denominators."""
from __future__ import annotations
from leadlift.db import get_db


def performance_metrics(days: int = 30) -> dict:
    """Compute actual count/time metrics. Durations use status history timestamps.

    Conversion rate = Won inquiries / inquiries received in selected window.
    Response time = first Contacted/Reviewed transition minus received_at.
    Resolution time = first Won/Lost/Archived transition minus received_at.
    Missing history is omitted from duration averages and returned as counts.
    """
    days = max(1, min(int(days), 3650))
    with get_db() as conn:
        counts = conn.execute("""SELECT COUNT(*) total,
          SUM(CASE WHEN status='New' THEN 1 ELSE 0 END) new,
          SUM(CASE WHEN status NOT IN ('Won','Lost','Archived') THEN 1 ELSE 0 END) open,
          SUM(CASE WHEN status='Won' THEN 1 ELSE 0 END) won,
          SUM(CASE WHEN status IN ('Lost','Archived') THEN 1 ELSE 0 END) closed
          FROM inquiries WHERE received_at >= datetime('now', ?)""", (f"-{days} days",)).fetchone()
        response = conn.execute("""SELECT AVG((julianday(h.changed_at)-julianday(i.received_at))*24.0) avg_hours,COUNT(*) sample
          FROM inquiries i JOIN status_history h ON h.inquiry_id=i.inquiry_id
          WHERE i.received_at >= datetime('now', ?) AND h.new_status IN ('Reviewed','Contacted')
          AND h.id=(SELECT MIN(h2.id) FROM status_history h2 WHERE h2.inquiry_id=i.inquiry_id AND h2.new_status IN ('Reviewed','Contacted'))""", (f"-{days} days",)).fetchone()
        resolution = conn.execute("""SELECT AVG((julianday(h.changed_at)-julianday(i.received_at))*24.0) avg_hours,COUNT(*) sample
          FROM inquiries i JOIN status_history h ON h.inquiry_id=i.inquiry_id
          WHERE i.received_at >= datetime('now', ?) AND h.new_status IN ('Won','Lost','Archived')
          AND h.id=(SELECT MIN(h2.id) FROM status_history h2 WHERE h2.inquiry_id=i.inquiry_id AND h2.new_status IN ('Won','Lost','Archived'))""", (f"-{days} days",)).fetchone()
        sources = conn.execute("SELECT source,COUNT(*) count FROM inquiries WHERE received_at >= datetime('now', ?) GROUP BY source ORDER BY count DESC", (f"-{days} days",)).fetchall()
        overdue = conn.execute("SELECT COUNT(*) FROM follow_up_tasks WHERE completed=0 AND datetime(due_at)<datetime('now')").fetchone()[0]
    total = int(counts["total"] or 0)
    return {"period_days": days, "recorded_counts": {k: int(counts[k] or 0) for k in ("total","new","open","won","closed")},
      "calculated_conversion_rate": (float(counts["won"] or 0)/total) if total else None,
      "average_response_hours": float(response["avg_hours"]) if response["avg_hours"] is not None else None,
      "response_sample_count": int(response["sample"] or 0),
      "average_resolution_hours": float(resolution["avg_hours"]) if resolution["avg_hours"] is not None else None,
      "resolution_sample_count": int(resolution["sample"] or 0),
      "overdue_followups_current": int(overdue), "inquiries_by_source": {r["source"]:int(r["count"]) for r in sources}}

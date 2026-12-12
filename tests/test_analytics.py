from leadlift.analytics import performance_metrics
from leadlift.db import get_db


def test_analytics_reports_recorded_counts_and_handles_empty_denominators(isolated_database):
    metrics = performance_metrics(30)
    assert metrics["recorded_counts"]["total"] == 0
    assert metrics["calculated_conversion_rate"] is None
    assert metrics["average_response_hours"] is None
    with get_db() as conn:
        conn.execute("INSERT INTO inquiries(inquiry_id,source,original_text,received_at,first_observed_at,status) VALUES(?,?,?,?,?,?)",
                     ("metric-1", "website", "Help", "2026-12-01", "2026-12-01", "Won"))
        conn.commit()
    result = performance_metrics(30)
    assert result["recorded_counts"]["won"] == 1
    assert result["calculated_conversion_rate"] == 1.0
    assert result["inquiries_by_source"] == {"website": 1}

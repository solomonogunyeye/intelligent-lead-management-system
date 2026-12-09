import pytest
from leadlift.db import get_db
from leadlift.workspace import import_customers_csv


def test_customer_csv_preview_confirm_duplicates_and_audit(isolated_database):
    content="display_name,email,phone,organization\nAcme,contact@acme.example,+1555,Acme\nBad,bad-email,,\n"
    preview=import_customers_csv(content)
    assert preview["accepted"]==1 and len(preview["errors"])==1
    with get_db() as conn: assert conn.execute("SELECT COUNT(*) FROM customers").fetchone()[0]==0
    committed=import_customers_csv(content,commit=True)
    assert committed["accepted"]==1
    duplicate=import_customers_csv(content,commit=True)
    assert duplicate["accepted"]==0 and duplicate["duplicates"]==1
    with get_db() as conn:
        assert conn.execute("SELECT COUNT(*) FROM customers").fetchone()[0]==1
        assert conn.execute("SELECT COUNT(*) FROM audit_events WHERE action='customer_import'").fetchone()[0]==2
    with pytest.raises(ValueError): import_customers_csv("display_name\n"+"A"*(5*1024*1024),commit=True)

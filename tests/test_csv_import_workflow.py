from leadlift.adapters.csv import CSVAdapter
from leadlift.repository import get_repository


def test_csv_preview_does_not_persist_until_commit(isolated_database):
    payload=("source,original_text,received_at,customer_name,customer_email\n"
             "manual,Need a new site,2026-01-01T00:00:00Z,Ada,ada@example.test\n")
    adapter=CSVAdapter()
    preview=adapter.process(payload,preview=True)
    assert preview.accepted==1 and preview.preview
    assert get_repository().get(preview.preview[0].inquiry_id) is None
    committed=adapter.process(payload,preview=False)
    assert committed.accepted==1
    assert len(get_repository().get_all())==1

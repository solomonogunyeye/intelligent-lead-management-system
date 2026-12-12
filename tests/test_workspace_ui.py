from pathlib import Path
from streamlit.testing.v1 import AppTest


def test_customer_workspace_renders(isolated_database):
    app = AppTest.from_file(str(Path(__file__).parent.parent / "leadlift" / "ui.py"), default_timeout=15)
    app.run(timeout=15)
    assert not app.exception
    app.radio[0].set_value("Customers")
    app.run(timeout=15)
    assert not app.exception
    assert any("Customers" in (header.value or "") for header in app.header)
    app.radio[0].set_value("Search")
    app.run(timeout=15)
    assert not app.exception
    app.radio[0].set_value("Pipeline")
    app.run(timeout=15)
    assert not app.exception
    app.radio[0].set_value("Intake")
    app.run(timeout=15)
    channel_selector = next(box for box in app.selectbox if box.label == "Intake channel")
    for channel in ["WhatsApp", "Instagram", "Facebook", "Telegram", "Website Form"]:
        channel_selector.set_value(channel)
        app.run(timeout=15)
        assert not app.exception, f"Intake page failed for {channel}"

from pathlib import Path
from streamlit.testing.v1 import AppTest


def test_all_primary_navigation_screens_render_in_test_workspace(isolated_database):
    app=AppTest.from_file(str(Path(__file__).parents[1]/"leadlift"/"ui.py"),default_timeout=20).run(timeout=20)
    assert not app.exception
    for destination in ["Inquiries","Customers","Pipeline","Search","Follow-ups","Import & Export","Intake","Intelligence","Reports","Settings"]:
        app.radio[0].set_value(destination)
        app.run(timeout=20)
        assert not app.exception, f"screen failed: {destination}"

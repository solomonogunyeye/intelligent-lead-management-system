from streamlit.testing.v1 import AppTest


def test_unauthenticated_startup_renders_theme_and_login_without_database_access(monkeypatch):
    # The AppTest exercises the login screen without enabling the test principal.
    # Pytest supplies PYTEST_CURRENT_TEST; deployed launch never does.
    monkeypatch.delenv("LEADLIFT_TESTING", raising=False)
    from pathlib import Path
    app=AppTest.from_file(Path(__file__).parents[1]/"leadlift"/"ui.py").run(timeout=30)
    assert not app.exception
    assert len(app.form)==1
    assert any("Sign in" in item.value for item in app.subheader)
    rendered="\n".join(item.value for item in app.markdown)
    assert "LEADLIFT" in rendered
    assert "--brand:#174fc6" in rendered
    assert not any("Authentication required" in e.value for e in app.exception)


def test_direct_ui_startup_blocks_before_login_when_preflight_fails(monkeypatch):
    monkeypatch.delenv("LEADLIFT_TESTING", raising=False)
    monkeypatch.delenv("PYTEST_CURRENT_TEST", raising=False)
    from pathlib import Path
    app = AppTest.from_file(Path(__file__).parents[1] / "leadlift" / "ui.py").run(timeout=30)
    assert not app.exception
    assert len(app.form) == 0
    assert app.error

from streamlit.testing.v1 import AppTest


def test_unauthenticated_startup_renders_theme_and_login_without_database_access(monkeypatch):
    # Exercise the real login screen while explicitly stubbing readiness only.
    # Authentication is not bypassed by environment or test-runner variables.
    from pathlib import Path
    from unittest.mock import patch
    from leadlift.preflight import PreflightReport
    import streamlit as st
    st.cache_resource.clear()
    with patch("leadlift.preflight.run_preflight", return_value=PreflightReport(())):
        app=AppTest.from_file(Path(__file__).parents[1]/"leadlift"/"ui.py").run(timeout=30)
    assert not app.exception
    assert len(app.form)==1
    assert any("Sign in" in str(item) for item in app.get("button"))
    rendered="\n".join(getattr(item, "value", str(item)) for item in app.markdown)
    assert "LEADLIFT" in rendered
    # Check for new Executive Blue design system variable
    assert "--brand-professional-blue:" in rendered or "--brand-professional-blue: #2864DC" in rendered
    assert not any("Authentication required" in str(e) for e in app.exception)


def test_direct_ui_startup_blocks_before_login_when_preflight_fails(monkeypatch):
    monkeypatch.setenv("PYTEST_CURRENT_TEST", "security-test-that-must-not-bypass-preflight")
    monkeypatch.setenv("LEADLIFT_TESTING", "1")
    from pathlib import Path
    from unittest.mock import patch
    from leadlift.preflight import Check, CheckState, PreflightReport
    import streamlit as st
    st.cache_resource.clear()
    blocked = PreflightReport((Check("runtime", CheckState.BLOCKED, "test blocked"),))
    with patch("leadlift.preflight.run_preflight", return_value=blocked):
        app = AppTest.from_file(Path(__file__).parents[1] / "leadlift" / "ui.py").run(timeout=30)
    assert not app.exception
    assert len(app.form) == 0
    assert app.error

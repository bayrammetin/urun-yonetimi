"""Runs the real dashboard script without a browser and checks that it draws."""

from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

APP = Path(__file__).parent.parent / "src" / "linesim" / "app.py"


@pytest.mark.parametrize("lang", ["tr", "en"])
def test_dashboard_starts_and_draws(lang: str) -> None:
    at = AppTest.from_file(str(APP), default_timeout=60)
    at.session_state["lang"] = lang
    at.run()
    assert not at.exception
    at.sidebar.button[0].click()
    at.run()
    assert not at.exception
    assert len(at.metric) == 4  # the station detail cards
    assert at.session_state["live"].now > 0  # the simulation moved

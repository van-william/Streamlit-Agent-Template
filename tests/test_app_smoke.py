"""
Smoke tests - verify the app runs without crashing.
"""
import pytest
from streamlit.testing.v1 import AppTest


def test_app_runs_without_exception():
    """App should load without throwing exceptions."""
    at = AppTest.from_file("app.py").run()
    assert not at.exception, f"App threw exception: {at.exception}"


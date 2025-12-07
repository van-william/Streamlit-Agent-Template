"""
Pytest configuration and fixtures.
"""
import pytest
import os
import sys

# Add streamlit dir to path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


@pytest.fixture
def mock_env_vars(monkeypatch):
    """Set up mock environment variables for testing."""
    monkeypatch.setenv("APP_PASSWORD", "testpassword")
    monkeypatch.setenv("OPENAI_API_KEY", "sk-test-key")
    monkeypatch.setenv("TAVILY_API_KEY", "tvly-test-key")


@pytest.fixture
def sample_prompts():
    """Sample prompts for testing."""
    return {
        "advisor_general": [
            "Give me a quick checklist.",
            "What pitfalls should I avoid?",
        ],
        "product_guide": [
            "How do I set this up?",
            "How do I troubleshoot an error?",
        ],
        "research_scout": [
            "Summarize the latest news.",
            "Who are the top vendors?",
        ],
    }


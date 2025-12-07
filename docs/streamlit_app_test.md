# Testing Notes (Placeholder)

- Keep a smoke test that loads `app.py` and asserts no exceptions.
- Add minimal feature tests for:
  - follow-up generation stubbed with mocks
  - export markdown shape
  - search formatting (extract_sources/format_search_context)
- If you enable auth, add a test for login success/failure paths.

Example snippet:
```python
from streamlit.testing.v1 import AppTest

def test_app_runs():
    at = AppTest.from_file("app.py").run()
    assert not at.exception
```


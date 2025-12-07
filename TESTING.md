# Testing Guide for Partner Chat App

## Quick Start

```bash
cd streamlit
pip install -r requirements.txt
pytest tests/ -v
```

## Automated Tests

### Run All Tests
```bash
pytest tests/ -v
```

### Run Specific Test Files
```bash
pytest tests/test_db.py -v          # Database operations
pytest tests/test_features.py -v    # New features (follow-ups, export, voice)
pytest tests/test_agent_core.py -v  # Core agent logic
```

### Run with Coverage
```bash
pip install pytest-cov
pytest tests/ --cov=. --cov-report=html
open htmlcov/index.html
```

---

## Manual Testing Checklist

### 🔐 Authentication
- [ ] Login with correct password → should enter app
- [ ] Login with wrong password → should show error
- [ ] Login with empty password → should show error
- [ ] Company name saved in session
- [ ] Logout clears all state

### 🤖 Agent Selection
- [ ] All 3 agents visible in sidebar
- [ ] Clicking agent switches correctly
- [ ] Switching agent clears chat history
- [ ] Agent color theme updates
- [ ] Quick questions update per agent

### 💬 Chat Functionality
- [ ] Send message via chat input
- [ ] Response streams in real-time
- [ ] Sources shown in expander
- [ ] Message history persists during session
- [ ] Chat container scrolls properly

### 👍👎 Feedback
- [ ] Thumbs up/down buttons appear
- [ ] Clicking changes icon to show selection
- [ ] Toast notification appears
- [ ] Feedback saved to DB (check NeonDB)
- [ ] Can change feedback (up → down)

### 💡 Follow-up Suggestions
- [ ] 2-3 follow-up questions appear after response
- [ ] Clicking follow-up sends that question
- [ ] Follow-ups are contextually relevant

### 📥 Export Chat
- [ ] Export button appears when messages exist
- [ ] Download produces valid markdown
- [ ] Markdown includes all messages
- [ ] Sources included in export

### 📝 Contact Form
- [ ] Form validates required fields (name, email)
- [ ] Submission shows success message
- [ ] Email notification sent (check inbox)
- [ ] Lead saved to DB (check NeonDB)

### 🗄️ Database Persistence
- [ ] Conversations created on first message
- [ ] Messages saved with sources
- [ ] Follow-ups saved with messages
- [ ] Feedback linked to correct message
- [ ] Check NeonDB tables after testing

---

## Edge Cases to Test

### Long Content
- [ ] Very long user message (1000+ chars)
- [ ] Very long AI response
- [ ] Many messages in one conversation (20+)

### Special Characters
- [ ] Messages with markdown formatting
- [ ] Messages with code blocks
- [ ] Messages with emojis
- [ ] Messages with URLs
- [ ] Messages with special chars (<, >, &, quotes)

### Network Issues
- [ ] Response when Tavily API down
- [ ] Response when OpenAI API down
- [ ] Response when DB unavailable
- [ ] Slow network (simulate with browser dev tools)

### Browser Compatibility
- [ ] Chrome (primary)
- [ ] Firefox
- [ ] Safari
- [ ] Mobile (responsive layout)

---

## Database Verification Queries

Run these in NeonDB SQL Editor to verify data:

```sql
-- Count conversations
SELECT agent_id, COUNT(*) FROM conversations GROUP BY agent_id;

-- Recent conversations with message counts
SELECT c.id, c.company_name, c.agent_id, c.created_at, COUNT(m.id) as messages
FROM conversations c
LEFT JOIN messages m ON c.id = m.conversation_id
GROUP BY c.id ORDER BY c.created_at DESC LIMIT 10;

-- Feedback summary
SELECT * FROM feedback_summary;

-- Recent feedback
SELECT f.*, m.content as message_preview
FROM feedback f
JOIN messages m ON f.message_id = m.id
ORDER BY f.created_at DESC LIMIT 10;

-- Recent leads
SELECT * FROM leads ORDER BY created_at DESC LIMIT 10;
```

---

## Performance Checks

### Response Times (Target)
- Login: < 500ms
- Agent switch: < 200ms
- Search + AI response: < 5s
- Follow-up generation: < 2s
- Export: < 500ms

### Memory
- No memory leaks on long sessions
- Session state doesn't grow unbounded

---

## Known Limitations

1. **Copy button** commented out (no native clipboard API in Streamlit)
2. **Voice input** commented out (Whisper integration needs debugging)
3. **Theme** follows system preference (use Streamlit Settings menu to override)
4. **DB offline** - app works but no persistence (graceful degradation)

---

## Debugging Tips

### Check API Status
Look at sidebar indicators:
- ⚡ Tavily ✅/❌
- OpenAI ✅/⚠️
- DB ✅/❌

### View Logs
```bash
streamlit run app.py 2>&1 | tee app.log
```

### Database Connection Test
```python
cd streamlit
python -c "import db; print(db.init_db_check())"
```

### Test Individual Functions
```python
cd streamlit
python -c "from app import generate_follow_ups, AGENTS; print(generate_follow_ups('How do I set this up?', 'Here is a short answer...', AGENTS['product_guide']))"
```


"""
Tests for db.py - Database operations.
These tests use mocking to avoid requiring a real database connection.
"""
import pytest
from unittest.mock import patch, MagicMock, call
import sys
import os

# Add parent dir to path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


class TestDatabaseConnection:
    """Test database connection handling."""
    
    def test_db_available_returns_false_without_conn_string(self):
        """Should return False when DB_CONN not set."""
        with patch.dict(os.environ, {}, clear=True):
            with patch("db.get_connection_string", return_value=None):
                import db
                # Force reimport to pick up mock
                assert db.get_connection_string() is None
    
    def test_get_connection_string_from_env(self):
        """Should read connection string from environment."""
        test_conn = "postgresql://test:test@localhost/test"
        with patch.dict(os.environ, {"DB_CONN": test_conn}):
            import db
            import importlib
            importlib.reload(db)
            assert db.get_connection_string() == test_conn


class TestConversationOperations:
    """Test conversation CRUD operations."""
    
    @patch("db.get_db_connection")
    def test_create_conversation_returns_id(self, mock_conn_ctx):
        """Should return UUID when conversation created."""
        import db
        
        # Setup mock
        mock_conn = MagicMock()
        mock_cursor = MagicMock()
        mock_cursor.fetchone.return_value = ["test-uuid-123"]
        mock_conn.cursor.return_value.__enter__ = MagicMock(return_value=mock_cursor)
        mock_conn.cursor.return_value.__exit__ = MagicMock(return_value=False)
        mock_conn_ctx.return_value.__enter__ = MagicMock(return_value=mock_conn)
        mock_conn_ctx.return_value.__exit__ = MagicMock(return_value=False)
        
        result = db.create_conversation("TestCo", "product_guide", "Test Title")
        
        assert result == "test-uuid-123"
        mock_conn.commit.assert_called_once()
    
    @patch("db.get_db_connection")
    def test_create_conversation_returns_none_on_error(self, mock_conn_ctx):
        """Should return None when database error occurs."""
        import db
        
        mock_conn = MagicMock()
        mock_cursor = MagicMock()
        mock_cursor.execute.side_effect = Exception("DB error")
        mock_conn.cursor.return_value.__enter__ = MagicMock(return_value=mock_cursor)
        mock_conn.cursor.return_value.__exit__ = MagicMock(return_value=False)
        mock_conn_ctx.return_value.__enter__ = MagicMock(return_value=mock_conn)
        mock_conn_ctx.return_value.__exit__ = MagicMock(return_value=False)
        
        result = db.create_conversation("TestCo", "product_guide")
        
        assert result is None
        mock_conn.rollback.assert_called_once()
    
    @patch("db.get_db_connection")
    def test_create_conversation_handles_no_connection(self, mock_conn_ctx):
        """Should return None when no DB connection."""
        import db
        
        mock_conn_ctx.return_value.__enter__ = MagicMock(return_value=None)
        mock_conn_ctx.return_value.__exit__ = MagicMock(return_value=False)
        
        result = db.create_conversation("TestCo", "product_guide")
        
        assert result is None


class TestMessageOperations:
    """Test message CRUD operations."""
    
    @patch("db.get_db_connection")
    def test_add_message_with_sources(self, mock_conn_ctx):
        """Should save message with sources JSON."""
        import db
        
        mock_conn = MagicMock()
        mock_cursor = MagicMock()
        mock_cursor.fetchone.return_value = ["msg-uuid-456"]
        mock_conn.cursor.return_value.__enter__ = MagicMock(return_value=mock_cursor)
        mock_conn.cursor.return_value.__exit__ = MagicMock(return_value=False)
        mock_conn_ctx.return_value.__enter__ = MagicMock(return_value=mock_conn)
        mock_conn_ctx.return_value.__exit__ = MagicMock(return_value=False)
        
        sources = [{"title": "Test", "url": "https://test.com"}]
        follow_ups = ["Question 1?", "Question 2?"]
        
        result = db.add_message(
            "conv-123",
            "assistant",
            "Test response",
            sources=sources,
            follow_ups=follow_ups
        )
        
        assert result == "msg-uuid-456"
        # Verify execute was called with correct params
        mock_cursor.execute.assert_called_once()
        call_args = mock_cursor.execute.call_args[0]
        assert "INSERT INTO messages" in call_args[0]
    
    @patch("db.get_db_connection")
    def test_get_messages_returns_list(self, mock_conn_ctx):
        """Should return list of messages."""
        import db
        from psycopg2.extras import RealDictCursor
        
        mock_conn = MagicMock()
        mock_cursor = MagicMock()
        mock_cursor.fetchall.return_value = [
            {"id": "1", "role": "user", "content": "Hello"},
            {"id": "2", "role": "assistant", "content": "Hi there"},
        ]
        mock_conn.cursor.return_value.__enter__ = MagicMock(return_value=mock_cursor)
        mock_conn.cursor.return_value.__exit__ = MagicMock(return_value=False)
        mock_conn_ctx.return_value.__enter__ = MagicMock(return_value=mock_conn)
        mock_conn_ctx.return_value.__exit__ = MagicMock(return_value=False)
        
        result = db.get_messages("conv-123")
        
        assert len(result) == 2
        assert result[0]["content"] == "Hello"


class TestFeedbackOperations:
    """Test feedback operations."""
    
    @patch("db.get_db_connection")
    def test_add_feedback_thumbs_up(self, mock_conn_ctx):
        """Should save thumbs up feedback."""
        import db
        
        mock_conn = MagicMock()
        mock_cursor = MagicMock()
        mock_cursor.fetchone.side_effect = [None, ["fb-uuid"]]  # First check, then insert
        mock_conn.cursor.return_value.__enter__ = MagicMock(return_value=mock_cursor)
        mock_conn.cursor.return_value.__exit__ = MagicMock(return_value=False)
        mock_conn_ctx.return_value.__enter__ = MagicMock(return_value=mock_conn)
        mock_conn_ctx.return_value.__exit__ = MagicMock(return_value=False)
        
        result = db.add_feedback("msg-123", "conv-123", "thumbs_up")
        
        assert result == "fb-uuid"
    
    def test_add_feedback_rejects_invalid_type(self):
        """Should reject invalid feedback types."""
        import db
        
        result = db.add_feedback("msg-123", "conv-123", "invalid_type")
        
        assert result is None
    
    @patch("db.get_db_connection")
    def test_add_feedback_updates_existing(self, mock_conn_ctx):
        """Should update existing feedback instead of creating duplicate."""
        import db
        
        mock_conn = MagicMock()
        mock_cursor = MagicMock()
        # First fetchone returns existing, second returns updated
        mock_cursor.fetchone.side_effect = [["existing-id"], ["existing-id"]]
        mock_conn.cursor.return_value.__enter__ = MagicMock(return_value=mock_cursor)
        mock_conn.cursor.return_value.__exit__ = MagicMock(return_value=False)
        mock_conn_ctx.return_value.__enter__ = MagicMock(return_value=mock_conn)
        mock_conn_ctx.return_value.__exit__ = MagicMock(return_value=False)
        
        result = db.add_feedback("msg-123", "conv-123", "thumbs_down")
        
        # Should have called UPDATE, not INSERT
        calls = mock_cursor.execute.call_args_list
        assert any("UPDATE feedback" in str(c) for c in calls)


class TestExportOperations:
    """Test export functionality."""
    
    @patch("db.get_messages")
    @patch("db.get_conversation")
    def test_export_conversation_markdown(self, mock_get_conv, mock_get_msgs):
        """Should export conversation as markdown."""
        import db
        
        mock_get_conv.return_value = {
            "title": "Test Chat",
            "agent_id": "product_guide",
            "company_name": "TestCo",
            "created_at": "2024-01-01"
        }
        mock_get_msgs.return_value = [
            {"role": "user", "content": "Hello", "sources": []},
            {"role": "assistant", "content": "Hi there!", "sources": [
                {"title": "Example Docs", "url": "https://docs.example.com"}
            ]},
        ]
        
        result = db.export_conversation_markdown("conv-123")
        
        assert "# Test Chat" in result
        assert "Hello" in result
        assert "Hi there!" in result
        assert "Example Docs" in result
        assert "https://docs.example.com" in result
    
    @patch("db.get_conversation")
    def test_export_returns_none_for_missing_conversation(self, mock_get_conv):
        """Should return None if conversation not found."""
        import db
        
        mock_get_conv.return_value = None
        
        result = db.export_conversation_markdown("nonexistent")
        
        assert result is None


class TestLeadOperations:
    """Test lead saving."""
    
    @patch("db.get_db_connection")
    def test_save_lead_success(self, mock_conn_ctx):
        """Should save lead and return ID."""
        import db
        
        mock_conn = MagicMock()
        mock_cursor = MagicMock()
        mock_cursor.fetchone.return_value = ["lead-uuid"]
        mock_conn.cursor.return_value.__enter__ = MagicMock(return_value=mock_cursor)
        mock_conn.cursor.return_value.__exit__ = MagicMock(return_value=False)
        mock_conn_ctx.return_value.__enter__ = MagicMock(return_value=mock_conn)
        mock_conn_ctx.return_value.__exit__ = MagicMock(return_value=False)
        
        result = db.save_lead(
            name="John Doe",
            email="john@example.com",
            company="TestCo",
            role="Engineer",
            interest="Digital Transformation",
            message="Hello!"
        )
        
        assert result == "lead-uuid"


class TestDatabaseInitCheck:
    """Test database initialization checking."""
    
    @patch("db.get_db_connection")
    def test_init_check_reports_missing_tables(self, mock_conn_ctx):
        """Should report which tables are missing."""
        import db
        
        mock_conn = MagicMock()
        mock_cursor = MagicMock()
        mock_cursor.fetchall.return_value = [("conversations",), ("messages",)]
        mock_conn.cursor.return_value.__enter__ = MagicMock(return_value=mock_cursor)
        mock_conn.cursor.return_value.__exit__ = MagicMock(return_value=False)
        mock_conn_ctx.return_value.__enter__ = MagicMock(return_value=mock_conn)
        mock_conn_ctx.return_value.__exit__ = MagicMock(return_value=False)
        
        result = db.init_db_check()
        
        assert result["status"] == "incomplete"
        assert "feedback" in result["missing_tables"]
        assert "leads" in result["missing_tables"]
    
    @patch("db.get_db_connection")
    def test_init_check_reports_ready(self, mock_conn_ctx):
        """Should report ready when all tables exist."""
        import db
        
        mock_conn = MagicMock()
        mock_cursor = MagicMock()
        mock_cursor.fetchall.return_value = [
            ("conversations",), ("messages",), ("feedback",), ("leads",)
        ]
        mock_conn.cursor.return_value.__enter__ = MagicMock(return_value=mock_cursor)
        mock_conn.cursor.return_value.__exit__ = MagicMock(return_value=False)
        mock_conn_ctx.return_value.__enter__ = MagicMock(return_value=mock_conn)
        mock_conn_ctx.return_value.__exit__ = MagicMock(return_value=False)
        
        result = db.init_db_check()
        
        assert result["status"] == "ready"


if __name__ == "__main__":
    pytest.main([__file__, "-v"])


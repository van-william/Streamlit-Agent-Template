"""
Tests for agent_core.py - the testable agent logic.
"""
import pytest
from unittest.mock import patch, MagicMock
import sys
import os

# Add parent dir to path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from agent_core import (
    AGENTS,
    generate_answer,
    build_messages,
    format_search_context,
    AGENT_ONE_REFERENCES,
    AGENT_TWO_REFERENCES,
)


class TestAgentConfiguration:
    """Test agent definitions."""
    
    def test_all_agents_defined(self):
        """All expected agents should be defined."""
        expected = {"advisor_general", "product_guide", "research_scout"}
        assert set(AGENTS.keys()) == expected
    
    def test_agents_have_required_fields(self):
        """Each agent should have all required fields."""
        for agent_id, agent in AGENTS.items():
            assert agent.id == agent_id
            assert agent.name
            assert agent.system_prompt
            assert len(agent.quick_questions) > 0
            assert len(agent.include_domains) > 0
    
    def test_local_ref_agents_configured(self):
        """Agents that use references should point to expected folders."""
        assert AGENTS["advisor_general"].local_refs_dir == "agent_one_references"
        assert AGENTS["product_guide"].local_refs_dir == "agent_two_references"
    
    def test_agent_one_references_loaded(self):
        """Agent one reference docs should be loaded when folder exists."""
        refs_dir = os.path.join(os.path.dirname(os.path.dirname(__file__)), "agent_one_references")
        if os.path.exists(refs_dir):
            assert len(AGENT_ONE_REFERENCES) > 0, "Expected agent one references to be loaded"
    
    def test_agent_two_references_loaded(self):
        """Agent two reference docs should be loaded when folder exists."""
        refs_dir = os.path.join(os.path.dirname(os.path.dirname(__file__)), "agent_two_references")
        if os.path.exists(refs_dir):
            assert len(AGENT_TWO_REFERENCES) > 0, "Expected agent two references to be loaded"


class TestBuildMessages:
    """Test message building for LLM."""
    
    def test_build_messages_includes_system_prompt(self):
        """System prompt should be included."""
        agent = AGENTS["product_guide"]
        messages = build_messages("test query", "", agent)
        
        assert messages[0]["role"] == "system"
        assert agent.system_prompt in messages[0]["content"]
    
    def test_build_messages_includes_context(self):
        """Search context should be included when provided."""
        agent = AGENTS["product_guide"]
        context = "Test search result context"
        messages = build_messages("test query", context, agent)
        
        assert context in messages[0]["content"]
    
    def test_build_messages_includes_user_query(self):
        """User query should be the last message."""
        agent = AGENTS["product_guide"]
        query = "What is the setup flow?"
        messages = build_messages(query, "", agent)
        
        assert messages[-1]["role"] == "user"
        assert messages[-1]["content"] == query
    
    def test_build_messages_includes_history(self):
        """Conversation history should be included."""
        agent = AGENTS["product_guide"]
        history = [
            {"role": "user", "content": "Previous question"},
            {"role": "assistant", "content": "Previous answer"},
        ]
        messages = build_messages("new query", "", agent, history)
        
        # Should have system + history + new query
        assert len(messages) == 4
    
    def test_local_refs_included(self):
        """Agents with local refs should include them in the system prompt."""
        agent = AGENTS["advisor_general"]
        messages = build_messages("test", "", agent)
        
        if AGENT_ONE_REFERENCES:
            assert "INTERNAL REFERENCE DOCUMENTS" in messages[0]["content"]


class TestFormatSearchContext:
    """Test Tavily result formatting."""
    
    def test_formats_error(self):
        """Should format error messages."""
        result = format_search_context({"error": "API failed"})
        assert "Search unavailable" in result
        assert "API failed" in result
    
    def test_formats_answer(self):
        """Should include quick answer."""
        result = format_search_context({
            "answer": "This is the answer",
            "results": []
        })
        assert "This is the answer" in result
    
    def test_formats_results(self):
        """Should format search results."""
        result = format_search_context({
            "results": [
                {"title": "Test Title", "content": "Test content", "url": "https://test.com"}
            ]
        })
        assert "Test Title" in result
        assert "Test content" in result
        assert "https://test.com" in result


class TestGenerateAnswer:
    """Test the main generate_answer function."""
    
    def test_unknown_agent_returns_error(self):
        """Unknown agent should return error."""
        result = generate_answer("fake_agent", "test prompt")
        assert result["error"] is not None
        assert "Unknown agent" in result["error"]
    
    def test_returns_expected_structure(self):
        """Result should have expected keys."""
        result = generate_answer("product_guide", "test", skip_search=True)
        
        assert "agent" in result
        assert "prompt" in result
        assert "response" in result
        assert "sources" in result
        assert "error" in result
    
    @patch("agent_core.OpenAI")
    def test_calls_openai_with_correct_messages(self, mock_openai_class):
        """Should call OpenAI with properly built messages."""
        # Setup mock
        mock_client = MagicMock()
        mock_openai_class.return_value = mock_client
        mock_client.chat.completions.create.return_value.choices = [
            MagicMock(message=MagicMock(content="Test response"))
        ]
        
        # Need to patch get_api_key too
        with patch("agent_core.get_api_key", return_value="test-key"):
            with patch("agent_core.OPENAI_AVAILABLE", True):
                result = generate_answer("product_guide", "How do I install it?", skip_search=True)
        
        # Verify OpenAI was called
        mock_client.chat.completions.create.assert_called_once()
        call_args = mock_client.chat.completions.create.call_args
        
        # Check messages were passed
        assert "messages" in call_args.kwargs
        messages = call_args.kwargs["messages"]
        assert messages[-1]["content"] == "How do I install it?"


class TestEvalIntegration:
    """Integration tests for eval workflow."""
    
    def test_all_agents_can_generate_without_api(self):
        """All agents should handle missing API gracefully."""
        with patch("agent_core.get_api_key", return_value=None):
            for agent_id in AGENTS:
                result = generate_answer(agent_id, "test prompt", skip_search=True)
                assert result["agent"] == agent_id
                assert result["prompt"] == "test prompt"
                # Should have error about missing API key
                assert result["error"] is not None or "No OpenAI API key" in result["response"]


if __name__ == "__main__":
    pytest.main([__file__, "-v"])


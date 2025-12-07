"""
Tests for new app features - follow-ups, export, voice input, etc.
"""
import pytest
from unittest.mock import patch, MagicMock
import json
import sys
import os

# Add parent dir to path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


class TestFollowUpGeneration:
    """Test follow-up question generation."""
    
    @patch("app.OpenAI")
    @patch("app.get_api_key")
    def test_generate_follow_ups_returns_list(self, mock_api_key, mock_openai_class):
        """Should return list of follow-up questions."""
        # Import after mocking
        mock_api_key.return_value = "test-key"
        
        mock_client = MagicMock()
        mock_openai_class.return_value = mock_client
        mock_client.chat.completions.create.return_value.choices = [
            MagicMock(message=MagicMock(content='["Question 1?", "Question 2?", "Question 3?"]'))
        ]
        
        # Need to import after patches are set up
        from app import generate_follow_ups, AGENTS
        
        with patch("app.OPENAI_AVAILABLE", True):
            result = generate_follow_ups(
                "How does this feature work?",
                "Here's an overview of the feature...",
                AGENTS["product_guide"]
            )
        
        assert isinstance(result, list)
        assert len(result) <= 3
    
    @patch("app.get_api_key")
    def test_generate_follow_ups_handles_missing_api_key(self, mock_api_key):
        """Should return empty list when API key missing."""
        mock_api_key.return_value = None
        
        from app import generate_follow_ups, AGENTS
        
        result = generate_follow_ups(
            "test",
            "test response",
            AGENTS["product_guide"]
        )
        
        assert result == []
    
    @patch("app.OpenAI")
    @patch("app.get_api_key")
    def test_generate_follow_ups_handles_invalid_json(self, mock_api_key, mock_openai_class):
        """Should return empty list on JSON parse error."""
        mock_api_key.return_value = "test-key"
        
        mock_client = MagicMock()
        mock_openai_class.return_value = mock_client
        mock_client.chat.completions.create.return_value.choices = [
            MagicMock(message=MagicMock(content='not valid json'))
        ]
        
        from app import generate_follow_ups, AGENTS
        
        with patch("app.OPENAI_AVAILABLE", True):
            result = generate_follow_ups("test", "test", AGENTS["product_guide"])
        
        assert result == []


class TestChatExport:
    """Test chat export functionality."""
    
    def test_export_chat_markdown_basic(self):
        """Should export chat as markdown with proper formatting."""
        from app import export_chat_markdown, AGENTS
        
        messages = [
            {"role": "user", "content": "Hello"},
            {"role": "assistant", "content": "Hi there!", "sources": []},
        ]
        
        result = export_chat_markdown(
            messages,
            AGENTS["product_guide"],
            "TestCo"
        )
        
        assert "# Chat with Product Guide" in result
        assert "**Company:** TestCo" in result
        assert "Hello" in result
        assert "Hi there!" in result
    
    def test_export_chat_markdown_with_sources(self):
        """Should include sources in export."""
        from app import export_chat_markdown, AGENTS
        
        messages = [
            {"role": "user", "content": "What is the feature?"},
            {
                "role": "assistant",
                "content": "It is a capability...",
                "sources": [
                    {"title": "Example Docs", "url": "https://docs.example.com"}
                ]
            },
        ]
        
        result = export_chat_markdown(
            messages,
            AGENTS["product_guide"],
            "TestCo"
        )
        
        assert "[Example Docs](https://docs.example.com)" in result
    
    def test_export_chat_markdown_empty_messages(self):
        """Should handle empty message list."""
        from app import export_chat_markdown, AGENTS
        
        result = export_chat_markdown([], AGENTS["product_guide"], "TestCo")
        
        assert "# Chat with" in result
        # Should still have header but no messages


class TestVoiceTranscription:
    """Test voice input transcription (currently disabled in UI)."""
    
    @pytest.mark.skip(reason="Voice input UI is commented out - needs debugging")
    @patch("app.OpenAI")
    @patch("app.get_api_key")
    @patch("app.os.unlink")
    @patch("app.tempfile.NamedTemporaryFile")
    @patch("builtins.open", create=True)
    def test_transcribe_audio_success(self, mock_open, mock_tempfile, mock_unlink, mock_api_key, mock_openai_class):
        """Should transcribe audio and return text."""
        mock_api_key.return_value = "test-key"
        
        # Mock tempfile
        mock_temp = MagicMock()
        mock_temp.name = "/tmp/test.wav"
        mock_tempfile.return_value.__enter__ = MagicMock(return_value=mock_temp)
        mock_tempfile.return_value.__exit__ = MagicMock(return_value=False)
        
        # Mock OpenAI client
        mock_client = MagicMock()
        mock_openai_class.return_value = mock_client
        mock_client.audio.transcriptions.create.return_value = "Hello world"
        
        # Mock file open for reading
        mock_file = MagicMock()
        mock_open.return_value.__enter__ = MagicMock(return_value=mock_file)
        mock_open.return_value.__exit__ = MagicMock(return_value=False)
        
        from app import transcribe_audio
        
        with patch("app.OPENAI_AVAILABLE", True):
            result = transcribe_audio(b"fake audio bytes")
        
        assert result == "Hello world"
    
    @pytest.mark.skip(reason="Voice input UI is commented out - needs debugging")
    @patch("app.get_api_key")
    def test_transcribe_audio_no_api_key(self, mock_api_key):
        """Should return None when API key missing."""
        mock_api_key.return_value = None
        
        from app import transcribe_audio
        
        result = transcribe_audio(b"fake audio")
        
        assert result is None


class TestSearchFormatting:
    """Test search result formatting."""
    
    def test_extract_sources_limits_to_three(self):
        """Should extract at most 3 sources."""
        from app import extract_sources
        
        results = {
            "results": [
                {"title": f"Result {i}", "url": f"https://example.com/{i}"}
                for i in range(10)
            ]
        }
        
        sources = extract_sources(results)
        
        assert len(sources) == 3
    
    def test_extract_sources_truncates_title(self):
        """Should truncate long titles."""
        from app import extract_sources
        
        long_title = "A" * 100
        results = {
            "results": [{"title": long_title, "url": "https://test.com"}]
        }
        
        sources = extract_sources(results)
        
        assert len(sources[0]["title"]) <= 60
    
    def test_format_search_context_handles_empty(self):
        """Should handle empty results."""
        from app import format_search_context
        
        result = format_search_context({"results": []})
        
        # Should return empty or minimal string
        assert isinstance(result, str)


class TestCustomCSS:
    """Test custom CSS generation."""
    
    def test_get_custom_css_includes_agent_color(self):
        """Should include agent color in CSS."""
        from app import get_custom_css
        
        css = get_custom_css("#3b82f6")
        
        assert "#3b82f6" in css
    
    def test_get_custom_css_with_different_color(self):
        """Should use provided agent color."""
        from app import get_custom_css
        
        css = get_custom_css("#10b981")
        
        assert "#10b981" in css


class TestAgentConfiguration:
    """Test agent configuration consistency."""
    
    def test_all_agents_have_consistent_structure(self):
        """All agents should have the same fields."""
        from app import AGENTS
        
        expected_fields = {
            "id", "name", "icon", "description", "color",
            "include_domains", "system_prompt", "quick_questions"
        }
        
        for agent_id, agent in AGENTS.items():
            agent_fields = set(f for f in dir(agent) if not f.startswith("_"))
            assert expected_fields.issubset(agent_fields), f"Agent {agent_id} missing fields"
    
    def test_all_agents_have_valid_colors(self):
        """Agent colors should be valid hex codes."""
        from app import AGENTS
        import re
        
        hex_pattern = re.compile(r'^#[0-9a-fA-F]{6}$')
        
        for agent_id, agent in AGENTS.items():
            assert hex_pattern.match(agent.color), f"Agent {agent_id} has invalid color: {agent.color}"
    
    def test_agents_have_non_empty_domains(self):
        """Each agent should search at least one domain."""
        from app import AGENTS
        
        for agent_id, agent in AGENTS.items():
            assert len(agent.include_domains) > 0, f"Agent {agent_id} has no search domains"


class TestErrorHandling:
    """Test error handling in various scenarios."""
    
    @patch("app.requests.post")
    def test_search_tavily_handles_timeout(self, mock_post):
        """Should handle search timeout gracefully."""
        from app import search_tavily
        import requests
        
        mock_post.side_effect = requests.exceptions.Timeout("Timeout")
        
        with patch("app.get_api_key", return_value="test-key"):
            result = search_tavily("test query", ["example.com"])
        
        assert "error" in result
    
    @patch("app.requests.post")
    def test_search_tavily_handles_connection_error(self, mock_post):
        """Should handle connection errors gracefully."""
        from app import search_tavily
        import requests
        
        mock_post.side_effect = requests.exceptions.ConnectionError("Connection failed")
        
        with patch("app.get_api_key", return_value="test-key"):
            result = search_tavily("test query", ["example.com"])
        
        assert "error" in result


if __name__ == "__main__":
    pytest.main([__file__, "-v"])


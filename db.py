"""
Database operations for Partner Chat App using NeonDB (PostgreSQL).
Handles conversations, messages, feedback, and leads.
"""

import os
import json
from typing import Optional, List, Dict, Any
from datetime import datetime
from contextlib import contextmanager

# Load environment
from dotenv import load_dotenv
load_dotenv()

# Try to import psycopg2
try:
    import psycopg2
    from psycopg2.extras import RealDictCursor, Json
    DB_AVAILABLE = True
except ImportError:
    DB_AVAILABLE = False
    print("⚠️ psycopg2 not installed. Database features disabled.")


def get_connection_string() -> Optional[str]:
    """Get database connection string from environment."""
    return os.getenv("DB_CONN")


@contextmanager
def get_db_connection():
    """Context manager for database connections."""
    conn_str = get_connection_string()
    if not conn_str or not DB_AVAILABLE:
        yield None
        return
    
    conn = None
    try:
        conn = psycopg2.connect(conn_str)
        yield conn
    except Exception as e:
        print(f"Database connection error: {e}")
        yield None
    finally:
        if conn:
            conn.close()


def db_available() -> bool:
    """Check if database is configured and available."""
    if not DB_AVAILABLE:
        return False
    conn_str = get_connection_string()
    if not conn_str:
        return False
    
    # Test connection
    try:
        with get_db_connection() as conn:
            if conn:
                with conn.cursor() as cur:
                    cur.execute("SELECT 1")
                return True
    except Exception:
        pass
    return False


# =============================================================================
# CONVERSATION OPERATIONS
# =============================================================================

def create_conversation(company_name: str, agent_id: str, title: Optional[str] = None) -> Optional[str]:
    """
    Create a new conversation and return its ID.
    
    Args:
        company_name: Company name from login
        agent_id: Which agent this conversation is with
        title: Optional title (will be auto-generated from first message if not provided)
    
    Returns:
        UUID string of the new conversation, or None if DB unavailable
    """
    with get_db_connection() as conn:
        if not conn:
            return None
        
        try:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    INSERT INTO conversations (company_name, agent_id, title)
                    VALUES (%s, %s, %s)
                    RETURNING id
                    """,
                    (company_name, agent_id, title)
                )
                result = cur.fetchone()
                conn.commit()
                return str(result[0]) if result else None
        except Exception as e:
            print(f"Error creating conversation: {e}")
            conn.rollback()
            return None


def update_conversation_title(conversation_id: str, title: str) -> bool:
    """Update the title of a conversation."""
    with get_db_connection() as conn:
        if not conn:
            return False
        
        try:
            with conn.cursor() as cur:
                cur.execute(
                    "UPDATE conversations SET title = %s WHERE id = %s",
                    (title[:255], conversation_id)
                )
                conn.commit()
                return True
        except Exception as e:
            print(f"Error updating conversation title: {e}")
            conn.rollback()
            return False


def get_conversation(conversation_id: str) -> Optional[Dict]:
    """Get a conversation by ID."""
    with get_db_connection() as conn:
        if not conn:
            return None
        
        try:
            with conn.cursor(cursor_factory=RealDictCursor) as cur:
                cur.execute(
                    "SELECT * FROM conversations WHERE id = %s",
                    (conversation_id,)
                )
                result = cur.fetchone()
                return dict(result) if result else None
        except Exception as e:
            print(f"Error getting conversation: {e}")
            return None


def list_conversations(company_name: Optional[str] = None, limit: int = 20) -> List[Dict]:
    """
    List recent conversations, optionally filtered by company.
    
    Args:
        company_name: Filter by company (optional)
        limit: Max conversations to return
    
    Returns:
        List of conversation dicts with message counts
    """
    with get_db_connection() as conn:
        if not conn:
            return []
        
        try:
            with conn.cursor(cursor_factory=RealDictCursor) as cur:
                if company_name:
                    cur.execute(
                        """
                        SELECT c.*, COUNT(m.id) as message_count
                        FROM conversations c
                        LEFT JOIN messages m ON c.id = m.conversation_id
                        WHERE c.company_name = %s
                        GROUP BY c.id
                        ORDER BY c.updated_at DESC
                        LIMIT %s
                        """,
                        (company_name, limit)
                    )
                else:
                    cur.execute(
                        """
                        SELECT c.*, COUNT(m.id) as message_count
                        FROM conversations c
                        LEFT JOIN messages m ON c.id = m.conversation_id
                        GROUP BY c.id
                        ORDER BY c.updated_at DESC
                        LIMIT %s
                        """,
                        (limit,)
                    )
                return [dict(row) for row in cur.fetchall()]
        except Exception as e:
            print(f"Error listing conversations: {e}")
            return []


def delete_conversation(conversation_id: str) -> bool:
    """Delete a conversation and all its messages/feedback (cascading)."""
    with get_db_connection() as conn:
        if not conn:
            return False
        
        try:
            with conn.cursor() as cur:
                cur.execute("DELETE FROM conversations WHERE id = %s", (conversation_id,))
                conn.commit()
                return True
        except Exception as e:
            print(f"Error deleting conversation: {e}")
            conn.rollback()
            return False


# =============================================================================
# MESSAGE OPERATIONS
# =============================================================================

def add_message(
    conversation_id: str,
    role: str,
    content: str,
    sources: Optional[List[Dict]] = None,
    follow_ups: Optional[List[str]] = None
) -> Optional[str]:
    """
    Add a message to a conversation.
    
    Args:
        conversation_id: UUID of the conversation
        role: 'user' or 'assistant'
        content: Message text
        sources: Optional list of {title, url} dicts
        follow_ups: Optional list of follow-up question strings
    
    Returns:
        UUID of the new message, or None if failed
    """
    with get_db_connection() as conn:
        if not conn:
            return None
        
        try:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    INSERT INTO messages (conversation_id, role, content, sources, follow_ups)
                    VALUES (%s, %s, %s, %s, %s)
                    RETURNING id
                    """,
                    (
                        conversation_id,
                        role,
                        content,
                        Json(sources or []),
                        Json(follow_ups or [])
                    )
                )
                result = cur.fetchone()
                conn.commit()
                return str(result[0]) if result else None
        except Exception as e:
            print(f"Error adding message: {e}")
            conn.rollback()
            return None


def get_messages(conversation_id: str) -> List[Dict]:
    """Get all messages for a conversation in order."""
    with get_db_connection() as conn:
        if not conn:
            return []
        
        try:
            with conn.cursor(cursor_factory=RealDictCursor) as cur:
                cur.execute(
                    """
                    SELECT * FROM messages
                    WHERE conversation_id = %s
                    ORDER BY created_at ASC
                    """,
                    (conversation_id,)
                )
                return [dict(row) for row in cur.fetchall()]
        except Exception as e:
            print(f"Error getting messages: {e}")
            return []


# =============================================================================
# FEEDBACK OPERATIONS
# =============================================================================

def add_feedback(
    message_id: str,
    conversation_id: str,
    feedback_type: str,
    comment: Optional[str] = None
) -> Optional[str]:
    """
    Add feedback (thumbs up/down) for a message.
    
    Args:
        message_id: UUID of the message
        conversation_id: UUID of the conversation
        feedback_type: 'thumbs_up' or 'thumbs_down'
        comment: Optional text comment
    
    Returns:
        UUID of the feedback record, or None if failed
    """
    if feedback_type not in ('thumbs_up', 'thumbs_down'):
        return None
    
    with get_db_connection() as conn:
        if not conn:
            return None
        
        try:
            with conn.cursor() as cur:
                # Check if feedback already exists for this message
                cur.execute(
                    "SELECT id FROM feedback WHERE message_id = %s",
                    (message_id,)
                )
                existing = cur.fetchone()
                
                if existing:
                    # Update existing feedback
                    cur.execute(
                        """
                        UPDATE feedback 
                        SET feedback_type = %s, comment = %s, created_at = NOW()
                        WHERE message_id = %s
                        RETURNING id
                        """,
                        (feedback_type, comment, message_id)
                    )
                else:
                    # Insert new feedback
                    cur.execute(
                        """
                        INSERT INTO feedback (message_id, conversation_id, feedback_type, comment)
                        VALUES (%s, %s, %s, %s)
                        RETURNING id
                        """,
                        (message_id, conversation_id, feedback_type, comment)
                    )
                
                result = cur.fetchone()
                conn.commit()
                return str(result[0]) if result else None
        except Exception as e:
            print(f"Error adding feedback: {e}")
            conn.rollback()
            return None


def get_feedback_for_message(message_id: str) -> Optional[Dict]:
    """Get feedback for a specific message."""
    with get_db_connection() as conn:
        if not conn:
            return None
        
        try:
            with conn.cursor(cursor_factory=RealDictCursor) as cur:
                cur.execute(
                    "SELECT * FROM feedback WHERE message_id = %s",
                    (message_id,)
                )
                result = cur.fetchone()
                return dict(result) if result else None
        except Exception as e:
            print(f"Error getting feedback: {e}")
            return None


def get_feedback_stats(agent_id: Optional[str] = None) -> Dict:
    """Get aggregated feedback statistics."""
    with get_db_connection() as conn:
        if not conn:
            return {"thumbs_up": 0, "thumbs_down": 0, "total": 0}
        
        try:
            with conn.cursor(cursor_factory=RealDictCursor) as cur:
                if agent_id:
                    cur.execute(
                        """
                        SELECT 
                            COUNT(CASE WHEN f.feedback_type = 'thumbs_up' THEN 1 END) as thumbs_up,
                            COUNT(CASE WHEN f.feedback_type = 'thumbs_down' THEN 1 END) as thumbs_down,
                            COUNT(*) as total
                        FROM feedback f
                        JOIN conversations c ON f.conversation_id = c.id
                        WHERE c.agent_id = %s
                        """,
                        (agent_id,)
                    )
                else:
                    cur.execute(
                        """
                        SELECT 
                            COUNT(CASE WHEN feedback_type = 'thumbs_up' THEN 1 END) as thumbs_up,
                            COUNT(CASE WHEN feedback_type = 'thumbs_down' THEN 1 END) as thumbs_down,
                            COUNT(*) as total
                        FROM feedback
                        """
                    )
                result = cur.fetchone()
                return dict(result) if result else {"thumbs_up": 0, "thumbs_down": 0, "total": 0}
        except Exception as e:
            print(f"Error getting feedback stats: {e}")
            return {"thumbs_up": 0, "thumbs_down": 0, "total": 0}


# =============================================================================
# LEAD OPERATIONS
# =============================================================================

def save_lead(
    name: str,
    email: str,
    company: Optional[str] = None,
    role: Optional[str] = None,
    interest: Optional[str] = None,
    message: Optional[str] = None,
    conversation_id: Optional[str] = None
) -> Optional[str]:
    """Save a lead to the database."""
    with get_db_connection() as conn:
        if not conn:
            return None
        
        try:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    INSERT INTO leads (name, email, company, role, interest, message, conversation_id)
                    VALUES (%s, %s, %s, %s, %s, %s, %s)
                    RETURNING id
                    """,
                    (name, email, company, role, interest, message, conversation_id)
                )
                result = cur.fetchone()
                conn.commit()
                return str(result[0]) if result else None
        except Exception as e:
            print(f"Error saving lead: {e}")
            conn.rollback()
            return None


# =============================================================================
# EXPORT FUNCTIONS
# =============================================================================

def export_conversation_markdown(conversation_id: str) -> Optional[str]:
    """
    Export a conversation as markdown.
    
    Returns:
        Markdown string of the conversation
    """
    conversation = get_conversation(conversation_id)
    if not conversation:
        return None
    
    messages = get_messages(conversation_id)
    if not messages:
        return None
    
    # Build markdown
    lines = [
        f"# {conversation.get('title', 'Conversation')}",
        "",
        f"**Agent:** {conversation.get('agent_id', 'unknown')}",
        f"**Company:** {conversation.get('company_name', 'unknown')}",
        f"**Date:** {conversation.get('created_at', 'unknown')}",
        "",
        "---",
        "",
    ]
    
    for msg in messages:
        role_label = "**You:**" if msg['role'] == 'user' else "**Assistant:**"
        lines.append(role_label)
        lines.append("")
        lines.append(msg['content'])
        lines.append("")
        
        # Add sources if present
        sources = msg.get('sources', [])
        if sources:
            lines.append("*Sources:*")
            for src in sources:
                lines.append(f"- [{src.get('title', 'Link')}]({src.get('url', '')})")
            lines.append("")
        
        lines.append("---")
        lines.append("")
    
    return "\n".join(lines)


# =============================================================================
# INITIALIZATION CHECK
# =============================================================================

def init_db_check():
    """Check if database is properly initialized."""
    with get_db_connection() as conn:
        if not conn:
            return {"status": "disconnected", "error": "No connection"}
        
        try:
            with conn.cursor() as cur:
                # Check for required tables
                cur.execute("""
                    SELECT table_name 
                    FROM information_schema.tables 
                    WHERE table_schema = 'public' 
                    AND table_name IN ('conversations', 'messages', 'feedback', 'leads')
                """)
                tables = [row[0] for row in cur.fetchall()]
                
                missing = set(['conversations', 'messages', 'feedback', 'leads']) - set(tables)
                
                if missing:
                    return {
                        "status": "incomplete",
                        "missing_tables": list(missing),
                        "found_tables": tables
                    }
                
                return {"status": "ready", "tables": tables}
        except Exception as e:
            return {"status": "error", "error": str(e)}


# =============================================================================
# CLI TEST
# =============================================================================

if __name__ == "__main__":
    print("Testing db.py...")
    print(f"DB_AVAILABLE: {DB_AVAILABLE}")
    print(f"Connection string configured: {bool(get_connection_string())}")
    
    status = init_db_check()
    print(f"Database status: {status}")
    
    if status.get("status") == "ready":
        # Test creating a conversation
        conv_id = create_conversation("TestCompany", "product_guide", "Test Conversation")
        print(f"Created conversation: {conv_id}")
        
        if conv_id:
            # Test adding messages
            msg1_id = add_message(conv_id, "user", "How do I get started?")
            msg2_id = add_message(
                conv_id, 
                "assistant", 
                "Here is a sample answer from the assistant.",
                sources=[{"title": "Example Docs", "url": "https://docs.example.com"}],
                follow_ups=["How do I get started?", "What integrations are available?"]
            )
            print(f"Added messages: {msg1_id}, {msg2_id}")
            
            # Test feedback
            if msg2_id:
                fb_id = add_feedback(msg2_id, conv_id, "thumbs_up")
                print(f"Added feedback: {fb_id}")
            
            # Test export
            md = export_conversation_markdown(conv_id)
            print(f"Exported markdown: {len(md)} chars")
            
            # Cleanup
            delete_conversation(conv_id)
            print("Cleaned up test conversation")


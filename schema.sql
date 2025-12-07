-- ============================================================================
-- Partner Chat App - NeonDB Schema
-- ============================================================================
-- Run this in your Neon database to set up the required tables.
-- Connection string should be stored as DB_CONN in .env
-- ============================================================================

-- Enable UUID extension if not already enabled
CREATE EXTENSION IF NOT EXISTS "pgcrypto";

-- ============================================================================
-- CONVERSATIONS TABLE
-- Stores chat sessions with metadata
-- ============================================================================
CREATE TABLE IF NOT EXISTS conversations (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    company_name VARCHAR(255),
    agent_id VARCHAR(50) NOT NULL,
    title VARCHAR(255),  -- Auto-generated from first message
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);

-- Index for listing conversations by date
CREATE INDEX IF NOT EXISTS idx_conversations_created ON conversations(created_at DESC);
CREATE INDEX IF NOT EXISTS idx_conversations_company ON conversations(company_name);

-- ============================================================================
-- MESSAGES TABLE
-- Individual messages within a conversation
-- ============================================================================
CREATE TABLE IF NOT EXISTS messages (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    conversation_id UUID NOT NULL REFERENCES conversations(id) ON DELETE CASCADE,
    role VARCHAR(20) NOT NULL CHECK (role IN ('user', 'assistant')),
    content TEXT NOT NULL,
    sources JSONB DEFAULT '[]',           -- Array of {title, url}
    follow_ups JSONB DEFAULT '[]',        -- Array of suggested follow-up questions
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);

-- Index for fetching messages by conversation
CREATE INDEX IF NOT EXISTS idx_messages_conversation ON messages(conversation_id);
CREATE INDEX IF NOT EXISTS idx_messages_created ON messages(created_at);

-- ============================================================================
-- FEEDBACK TABLE
-- Thumbs up/down on assistant messages
-- ============================================================================
CREATE TABLE IF NOT EXISTS feedback (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    message_id UUID NOT NULL REFERENCES messages(id) ON DELETE CASCADE,
    conversation_id UUID NOT NULL REFERENCES conversations(id) ON DELETE CASCADE,
    feedback_type VARCHAR(20) NOT NULL CHECK (feedback_type IN ('thumbs_up', 'thumbs_down')),
    comment TEXT,  -- Optional user comment
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);

-- Index for analytics queries
CREATE INDEX IF NOT EXISTS idx_feedback_message ON feedback(message_id);
CREATE INDEX IF NOT EXISTS idx_feedback_conversation ON feedback(conversation_id);
CREATE INDEX IF NOT EXISTS idx_feedback_type ON feedback(feedback_type);

-- ============================================================================
-- LEADS TABLE (optional - if you want to store leads in DB too)
-- ============================================================================
CREATE TABLE IF NOT EXISTS leads (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    name VARCHAR(255) NOT NULL,
    email VARCHAR(255) NOT NULL,
    company VARCHAR(255),
    role VARCHAR(255),
    interest VARCHAR(255),
    message TEXT,
    conversation_id UUID REFERENCES conversations(id) ON DELETE SET NULL,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_leads_email ON leads(email);
CREATE INDEX IF NOT EXISTS idx_leads_created ON leads(created_at DESC);

-- ============================================================================
-- ANALYTICS VIEW
-- Helpful aggregations for understanding usage
-- ============================================================================
CREATE OR REPLACE VIEW conversation_stats AS
SELECT 
    c.id as conversation_id,
    c.company_name,
    c.agent_id,
    c.created_at,
    COUNT(DISTINCT m.id) as message_count,
    COUNT(DISTINCT CASE WHEN m.role = 'user' THEN m.id END) as user_messages,
    COUNT(DISTINCT CASE WHEN m.role = 'assistant' THEN m.id END) as assistant_messages,
    COUNT(DISTINCT CASE WHEN f.feedback_type = 'thumbs_up' THEN f.id END) as thumbs_up,
    COUNT(DISTINCT CASE WHEN f.feedback_type = 'thumbs_down' THEN f.id END) as thumbs_down
FROM conversations c
LEFT JOIN messages m ON c.id = m.conversation_id
LEFT JOIN feedback f ON c.id = f.conversation_id
GROUP BY c.id, c.company_name, c.agent_id, c.created_at;

-- ============================================================================
-- FEEDBACK SUMMARY VIEW
-- Overall feedback metrics per agent
-- ============================================================================
CREATE OR REPLACE VIEW feedback_summary AS
SELECT 
    c.agent_id,
    COUNT(DISTINCT c.id) as total_conversations,
    COUNT(DISTINCT m.id) as total_messages,
    SUM(CASE WHEN f.feedback_type = 'thumbs_up' THEN 1 ELSE 0 END) as total_thumbs_up,
    SUM(CASE WHEN f.feedback_type = 'thumbs_down' THEN 1 ELSE 0 END) as total_thumbs_down,
    ROUND(
        100.0 * SUM(CASE WHEN f.feedback_type = 'thumbs_up' THEN 1 ELSE 0 END) / 
        NULLIF(COUNT(f.id), 0), 
        1
    ) as approval_rate
FROM conversations c
LEFT JOIN messages m ON c.id = m.conversation_id AND m.role = 'assistant'
LEFT JOIN feedback f ON m.id = f.message_id
GROUP BY c.agent_id;

-- ============================================================================
-- Helper function to update conversation timestamp
-- ============================================================================
CREATE OR REPLACE FUNCTION update_conversation_timestamp()
RETURNS TRIGGER AS $$
BEGIN
    UPDATE conversations 
    SET updated_at = NOW() 
    WHERE id = NEW.conversation_id;
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

-- Trigger to auto-update conversation timestamp when message added
DROP TRIGGER IF EXISTS trigger_update_conversation ON messages;
CREATE TRIGGER trigger_update_conversation
    AFTER INSERT ON messages
    FOR EACH ROW
    EXECUTE FUNCTION update_conversation_timestamp();


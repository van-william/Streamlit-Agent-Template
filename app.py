import streamlit as st
import os
import requests
import json
import tempfile
from typing import List, Dict, Generator, Optional
from dataclasses import dataclass
from datetime import datetime

# Load .env file if present
from dotenv import load_dotenv
load_dotenv()  # Loads from .env in current directory

# Try to import openai library (for embeddings/Whisper)
try:
    from openai import OpenAI
    OPENAI_AVAILABLE = True
except ImportError:
    OPENAI_AVAILABLE = False

# Try to import anthropic library (for chat completions)
try:
    import anthropic
    ANTHROPIC_AVAILABLE = True
except ImportError:
    ANTHROPIC_AVAILABLE = False

# Import database module
try:
    import db
    DB_AVAILABLE = db.db_available()
except ImportError:
    DB_AVAILABLE = False

# =============================================================================
# PAGE CONFIG
# =============================================================================

st.set_page_config(
    page_title="Multi-Agent Template",
    page_icon="🤖",
    layout="wide",
    initial_sidebar_state="expanded"
)

# =============================================================================
# API KEY MANAGEMENT (supports both env vars and Streamlit secrets)
# =============================================================================

def get_api_key(key_name: str) -> str | None:
    """Get API key from environment or Streamlit secrets"""
    # Try environment variable first
    key = os.getenv(key_name)
    if key:
        return key
    # Fall back to Streamlit secrets
    try:
        return st.secrets.get(key_name)
    except Exception:
        return None

# Template-friendly auth toggle (default disabled)
AUTH_PASSWORD = get_api_key("APP_PASSWORD")
AUTH_ENABLED = os.getenv("ENABLE_AUTH", "false").lower() == "true" and bool(AUTH_PASSWORD)

# =============================================================================
# EMAIL NOTIFICATIONS (Resend)
# =============================================================================

def send_lead_notification(name: str, email: str, company: str, role: str, interest: str, message: str) -> bool:
    """Send lead notification email via Resend - matches main Next.js app format"""
    api_key = get_api_key("RESEND_API_KEY")
    to_email = get_api_key("RESEND_TO") or "team@example.com"
    from_email = get_api_key("RESEND_FROM") or "Agent Template <noreply@example.com>"
    
    if not api_key:
        print("⚠️ RESEND_API_KEY not configured")
        return False
    
    try:
        import resend
        resend.api_key = api_key
        
        email_domain = email.split('@')[1] if '@' in email else 'unknown'
        
        html_content = f"""
        <div style="font-family: system-ui, sans-serif; max-width: 600px; margin: 0 auto;">
          <h2 style="color: #2563eb; margin-bottom: 24px;">🚀 New Inquiry (Streamlit Template)</h2>
          
          <div style="background: #f8fafc; padding: 20px; border-radius: 8px; margin-bottom: 24px;">
            <h3 style="margin: 0 0 16px 0; color: #374151;">Contact Details</h3>
            <p style="margin: 8px 0;"><strong>Name:</strong> {name}</p>
            <p style="margin: 8px 0;"><strong>Email:</strong> {email}</p>
            {"<p style='margin: 8px 0;'><strong>Company:</strong> " + company + "</p>" if company else ""}
            {"<p style='margin: 8px 0;'><strong>Role:</strong> " + role + "</p>" if role else ""}
            <p style="margin: 8px 0;"><strong>Domain:</strong> {email_domain}</p>
          </div>
          
          <div style="background: #f0f9ff; padding: 20px; border-radius: 8px; margin-bottom: 24px;">
            <h3 style="margin: 0 0 16px 0; color: #374151;">Interest Area</h3>
            <p style="margin: 0;">{interest}</p>
          </div>
          
          {"<div style='background: #fefce8; padding: 20px; border-radius: 8px; margin-bottom: 24px;'><h3 style='margin: 0 0 16px 0; color: #374151;'>Message</h3><p style='margin: 0; white-space: pre-wrap;'>" + message + "</p></div>" if message else ""}
          
          <div style="background: #fef3c7; padding: 16px; border-radius: 8px; border-left: 4px solid #f59e0b;">
            <p style="margin: 0; font-size: 14px; color: #92400e;">
              <strong>Action Required:</strong> Follow up with {name} at {email}
            </p>
          </div>
          
          <hr style="margin: 24px 0; border: none; border-top: 1px solid #e5e7eb;">
          <p style="font-size: 12px; color: #6b7280; margin: 0;">
            Sent from Multi-Agent Template (Streamlit) • {__import__('datetime').datetime.now().strftime('%Y-%m-%d %H:%M')}
          </p>
        </div>
        """
        
        print(f"📧 Attempting Resend email send...")
        print(f"   FROM: {from_email}")
        print(f"   TO: {to_email}")
        
        result = resend.Emails.send({
            "from": from_email,
            "to": [to_email],
            "subject": f"🚀 New Inquiry - {name} ({company or email_domain})",
            "html": html_content,
            "reply_to": email
        })
        
        print(f"✅ Email sent successfully via Resend")
        return True
        
    except Exception as e:
        print(f"❌ Resend failed: {str(e)}")
        return False

# =============================================================================
# LOCAL REFERENCE DOCUMENTS (loaded directly - no embeddings needed for small sets)
# =============================================================================

@st.cache_data
def load_reference_docs(folder_name: str) -> str:
    """Load all markdown files from a specified folder into a single context string"""
    references_dir = os.path.join(os.path.dirname(__file__), folder_name)
    
    if not os.path.exists(references_dir):
        return ""
    
    docs = []
    for filename in sorted(os.listdir(references_dir)):
        if filename.endswith(".md"):
            filepath = os.path.join(references_dir, filename)
            try:
                with open(filepath, "r", encoding="utf-8") as f:
                    content = f.read().strip()
                    if content:
                        # Use filename (without extension) as section header
                        title = filename.replace(".md", "")
                        docs.append(f"## {title}\n\n{content}")
            except Exception:
                continue
    
    if docs:
        return "\n\n---\n\n".join(docs)
    return ""

# Load references for each agent type at startup (template-friendly)
AGENT_ONE_REFERENCES = load_reference_docs("agent_one_references")
AGENT_TWO_REFERENCES = load_reference_docs("agent_two_references")

# =============================================================================
# AGENT CONFIGURATION
# =============================================================================

@dataclass
class Agent:
    """Configuration for each specialized agent"""
    id: str
    name: str
    icon: str
    description: str
    color: str
    include_domains: List[str]
    system_prompt: str
    quick_questions: List[str]
    local_refs_dir: Optional[str] = None  # e.g., "agent_one_references"

# Define available agents (generic, template-ready)
AGENTS = {
    "advisor_general": Agent(
        id="advisor_general",
        name="Advisor Generalist",
        icon="🧭",
        description="High-level guidance with curated playbooks and checklists.",
        color="#10b981",
        include_domains=["example.com", "docs.example.com"],
        system_prompt="""You are a generalist advisor. Deliver concise, actionable guidance and summarize key steps.
Use the provided reference pack as your primary source, and cite any web sources when relevant.
Keep answers structured with bullets and short paragraphs.""",
        local_refs_dir="agent_one_references",
        quick_questions=[
            "Give me a 5-step checklist to get started.",
            "What are common pitfalls to avoid?",
            "Summarize the key benefits in plain language.",
            "What metrics should I track first?",
            "Share a template for a kickoff email.",
        ]
    ),
    "product_guide": Agent(
        id="product_guide",
        name="Product Guide",
        icon="🧰",
        description="How-to guidance, setup steps, and best practices for a product or workflow.",
        color="#3b82f6",
        include_domains=["help.example.com", "product.example.com"],
        system_prompt="""You are a product guide. Provide stepwise instructions, quick fixes, and configuration tips.
Prefer concise lists over long prose. When unsure, suggest how to validate or where to look in docs.""",
        local_refs_dir="agent_two_references",
        quick_questions=[
            "How do I install and configure the basics?",
            "What should I check first when something breaks?",
            "How do I customize settings safely?",
            "Show me a minimal example to copy.",
            "How do I troubleshoot connectivity issues?",
        ]
    ),
    "research_scout": Agent(
        id="research_scout",
        name="Research Scout",
        icon="🔎",
        description="Finds and summarizes information from the web with sources.",
        color="#f59e0b",
        include_domains=["example.com", "news.example.com"],
        system_prompt="""You are a research scout. Use web results to summarize clearly, cite links, and highlight 2-3 takeaways.
Avoid speculation and mark gaps when information is missing.""",
        quick_questions=[
            "Give me a quick brief on this topic.",
            "What are the top 3 pros and cons?",
            "Who are notable vendors or tools?",
            "Show me recent news highlights.",
            "What should I watch out for legally or security-wise?",
        ]
    ),
}

# =============================================================================
# STYLING
# =============================================================================

def get_custom_css(agent_color: str = "#3b82f6") -> str:
    # Using CSS variables that work with Streamlit's theme system
    return f"""
    <style>
        .main-header {{
            font-size: 2.2rem;
            font-weight: 700;
            margin-bottom: 0.5rem;
        }}
        .agent-badge {{
            display: inline-block;
            background-color: {agent_color}20;
            color: {agent_color};
            padding: 0.25rem 0.75rem;
            border-radius: 1rem;
            font-size: 0.875rem;
            font-weight: 600;
            border: 1px solid {agent_color}40;
        }}
        .source-chip {{
            display: inline-block;
            padding: 0.125rem 0.5rem;
            border-radius: 0.25rem;
            font-size: 0.75rem;
            margin: 0.125rem;
        }}
    </style>
    """

# =============================================================================
# TAVILY SEARCH
# =============================================================================

def search_tavily(query: str, include_domains: List[str], max_results: int = 5) -> Dict:
    """Search using Tavily API for real-time web results"""
    api_key = get_api_key("TAVILY_API_KEY")
    
    if not api_key:
        return {"error": "TAVILY_API_KEY not configured", "results": []}
    
    try:
        response = requests.post(
            "https://api.tavily.com/search",
            json={
                "api_key": api_key,
                "query": query,
                "include_domains": include_domains,
                "max_results": max_results,
                "include_answer": True,
                "search_depth": "basic",
            },
            timeout=30
        )
        response.raise_for_status()
        return response.json()
    except requests.exceptions.RequestException as e:
        return {"error": str(e), "results": []}

def format_search_context(results: Dict) -> str:
    """Format Tavily results as context for the LLM"""
    if "error" in results:
        return f"Search unavailable: {results['error']}"
    
    parts = []
    
    if results.get("answer"):
        parts.append(f"Quick Answer: {results['answer']}")
    
    if results.get("results"):
        parts.append("\nDetailed Sources:")
        for i, r in enumerate(results["results"][:5], 1):
            title = r.get("title", "Untitled")
            content = r.get("content", "")[:400]
            url = r.get("url", "")
            parts.append(f"\n[{i}] {title}\n{content}\nSource: {url}")
    
    return "\n".join(parts)

def extract_sources(results: Dict) -> List[Dict]:
    """Extract source metadata from search results"""
    sources = []
    if results.get("results"):
        for r in results["results"][:3]:
            sources.append({
                "title": r.get("title", "")[:60],
                "url": r.get("url", ""),
            })
    return sources

# =============================================================================
# VOICE INPUT (Whisper)
# =============================================================================

def transcribe_audio(audio_bytes: bytes) -> Optional[str]:
    """Transcribe audio using OpenAI Whisper API"""
    api_key = get_api_key("OPENAI_API_KEY")
    
    if not api_key or not OPENAI_AVAILABLE:
        return None
    
    try:
        client = OpenAI(api_key=api_key)
        
        # Write bytes to temp file (Whisper needs a file)
        with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as f:
            f.write(audio_bytes)
            temp_path = f.name
        
        with open(temp_path, "rb") as audio_file:
            transcript = client.audio.transcriptions.create(
                model="whisper-1",
                file=audio_file,
                response_format="text"
            )
        
        # Cleanup
        os.unlink(temp_path)
        
        return transcript.strip() if transcript else None
        
    except Exception as e:
        print(f"Whisper transcription error: {e}")
        return None

# =============================================================================
# FOLLOW-UP QUESTION GENERATION
# =============================================================================

def generate_follow_ups(query: str, response: str, agent: "Agent") -> List[str]:
    """Generate 2-3 follow-up questions based on the conversation using Anthropic"""
    api_key = get_api_key("ANTHROPIC_API_KEY")
    
    if not api_key or not ANTHROPIC_AVAILABLE:
        return []
    
    try:
        client = anthropic.Anthropic(api_key=api_key)
        
        result = client.messages.create(
            model="claude-sonnet-4-5-20250929",
            max_tokens=150,
            messages=[
                {
                    "role": "user",
                    "content": f"""You generate follow-up questions for a {agent.name} conversation.
Given a user question and assistant response, suggest 2-3 natural follow-up questions the user might ask.
Return ONLY a JSON array of strings, nothing else. Example: ["Question 1?", "Question 2?", "Question 3?"]

User asked: {query}

Assistant responded: {response[:500]}..."""
                }
            ],
        )
        
        content = result.content[0].text.strip()
        # Parse JSON array
        follow_ups = json.loads(content)
        return follow_ups[:3] if isinstance(follow_ups, list) else []
        
    except Exception as e:
        print(f"Follow-up generation error: {e}")
        return []

# =============================================================================
# AI RESPONSE GENERATION WITH STREAMING
# =============================================================================

def get_agent_references(agent: Agent) -> str:
    """Get the appropriate references for an agent based on its local_refs_dir"""
    if agent.local_refs_dir == "agent_one_references":
        return AGENT_ONE_REFERENCES
    elif agent.local_refs_dir == "agent_two_references":
        return AGENT_TWO_REFERENCES
    return ""

def build_messages(query: str, context: str, agent: Agent, history: List[Dict]) -> tuple:
    """Build the system prompt and messages for Claude API.
    
    Returns:
        tuple: (system_prompt, messages) where messages is a list for Claude's format
    """
    
    # Start with agent's base system prompt
    system_parts = [agent.system_prompt]
    
    # Add local reference documents if agent uses them
    local_refs = get_agent_references(agent)
    if agent.local_refs_dir and local_refs:
        system_parts.append(f"""
=== INTERNAL REFERENCE DOCUMENTS ===
The following is your primary knowledge base. Use this information as your authoritative source:

{local_refs}

=== END REFERENCE DOCUMENTS ===""")
    
    # Add web search results
    if context and "Search unavailable" not in context:
        system_parts.append(f"""
=== REAL-TIME WEB SEARCH RESULTS ===
{context}
=== END SEARCH RESULTS ===""")
    
    # Add instructions
    system_parts.append("""
Instructions:
- Prioritize information from internal reference documents when available
- Supplement with web search results for additional context
- Cite sources naturally
- Be conversational but professional
- Use markdown formatting for readability""")
    
    system_prompt = "\n\n".join(system_parts)
    
    # Build messages (Claude format - no system message in array)
    messages = []
    
    # Add conversation history (last 6 messages for context window efficiency)
    for msg in history[-6:]:
        messages.append({"role": msg["role"], "content": msg["content"]})
    
    messages.append({"role": "user", "content": query})
    
    return system_prompt, messages

def stream_response(query: str, context: str, agent: Agent, history: List[Dict]) -> Generator:
    """
    Stream response from Anthropic Claude.
    This enables the typewriter effect via st.write_stream()
    """
    api_key = get_api_key("ANTHROPIC_API_KEY")
    
    if not api_key or not ANTHROPIC_AVAILABLE:
        # Fallback: yield the context as a non-streaming response
        fallback = f"""Based on my search, here's what I found:

{context}

*💡 Tip: Add ANTHROPIC_API_KEY for AI-enhanced responses with streaming.*"""
        for word in fallback.split():
            yield word + " "
        return
    
    try:
        client = anthropic.Anthropic(api_key=api_key)
        system_prompt, messages = build_messages(query, context, agent, history)
        
        # Create streaming completion with Claude
        with client.messages.stream(
            model="claude-sonnet-4-5-20250929",
            max_tokens=1500,
            system=system_prompt,
            messages=messages,
        ) as stream:
            for text in stream.text_stream:
                yield text
                
    except Exception as e:
        yield f"Error generating response: {str(e)[:100]}"

def generate_response_sync(query: str, context: str, agent: Agent, history: List[Dict]) -> str:
    """Non-streaming fallback using Anthropic Claude"""
    api_key = get_api_key("ANTHROPIC_API_KEY")
    
    if not api_key or not ANTHROPIC_AVAILABLE:
        return f"Based on my search:\n\n{context}"
    
    try:
        client = anthropic.Anthropic(api_key=api_key)
        system_prompt, messages = build_messages(query, context, agent, history)
        
        response = client.messages.create(
            model="claude-sonnet-4-5-20250929",
            max_tokens=1500,
            system=system_prompt,
            messages=messages,
        )
        return response.content[0].text
    except Exception as e:
        return f"Based on my search:\n\n{context}\n\n*Error: {str(e)[:50]}*"

# =============================================================================
# EXPORT FUNCTIONS
# =============================================================================

def export_chat_markdown(messages: List[Dict], agent: Agent, company_name: str) -> str:
    """Export chat history as markdown"""
    lines = [
        f"# Chat with {agent.name}",
        "",
        f"**Company:** {company_name}",
        f"**Exported:** {datetime.now().strftime('%Y-%m-%d %H:%M')}",
        "",
        "---",
        "",
    ]
    
    for msg in messages:
        role_label = "**You:**" if msg["role"] == "user" else f"**{agent.icon} {agent.name}:**"
        lines.append(role_label)
        lines.append("")
        lines.append(msg["content"])
        lines.append("")
        
        if msg["role"] == "assistant" and msg.get("sources"):
            lines.append("*Sources:*")
            for src in msg["sources"]:
                lines.append(f"- [{src['title']}]({src['url']})")
            lines.append("")
        
        lines.append("---")
        lines.append("")
    
    return "\n".join(lines)

# =============================================================================
# SESSION STATE INITIALIZATION
# =============================================================================

if "authenticated" not in st.session_state:
    st.session_state.authenticated = False
if "messages" not in st.session_state:
    st.session_state.messages = []
if "current_agent" not in st.session_state:
    st.session_state.current_agent = "advisor_general"
if "show_welcome" not in st.session_state:
    st.session_state.show_welcome = True
if "pending_prompt" not in st.session_state:
    st.session_state.pending_prompt = None  # For streaming workflow
if "current_view" not in st.session_state:
    st.session_state.current_view = "chat"  # "chat" or "next_steps"
if "conversation_id" not in st.session_state:
    st.session_state.conversation_id = None
if "message_feedback" not in st.session_state:
    st.session_state.message_feedback = {}  # {message_idx: 'thumbs_up' | 'thumbs_down'}
if "follow_ups" not in st.session_state:
    st.session_state.follow_ups = []  # Current follow-up suggestions
if "company_name" not in st.session_state:
    st.session_state.company_name = "Demo Company"

# If auth is disabled (default in template mode), keep users signed in
if not AUTH_ENABLED:
    st.session_state.authenticated = True

def switch_agent(agent_id: str):
    """Switch agent and reset conversation"""
    if st.session_state.current_agent != agent_id:
        st.session_state.current_agent = agent_id
        st.session_state.messages = []
        st.session_state.show_welcome = True
        st.session_state.conversation_id = None
        st.session_state.message_feedback = {}
        st.session_state.follow_ups = []

# =============================================================================
# MAIN APPLICATION
# =============================================================================

current_agent = AGENTS[st.session_state.current_agent]
st.markdown(get_custom_css(current_agent.color), unsafe_allow_html=True)

# -----------------------------------------------------------------------------
# LOGIN SCREEN (optional)
# -----------------------------------------------------------------------------
if AUTH_ENABLED and not st.session_state.authenticated:
    st.markdown('<h1 class="main-header">🤖 Multi-Agent Template</h1>', unsafe_allow_html=True)
    st.markdown("### Choose an agent, get tailored answers")
    st.markdown("Powered by real-time web search and AI for accurate, sourced responses.")
    
    st.markdown("---")
    
    # Agent preview cards
    st.markdown("#### Available Agents")
    cols = st.columns(len(AGENTS))
    for i, (aid, agent) in enumerate(AGENTS.items()):
        with cols[i]:
            st.markdown(f"""
            <div style="text-align: center; padding: 1rem;">
                <div style="font-size: 2rem;">{agent.icon}</div>
                <div style="font-weight: 600; margin: 0.5rem 0;">{agent.name}</div>
                <div style="font-size: 0.75rem; color: #6b7280;">{agent.description[:50]}...</div>
            </div>
            """, unsafe_allow_html=True)
    
    st.markdown("---")
    
    col1, col2, col3 = st.columns([1, 2, 1])
    with col2:
        st.markdown("### 🔐 Access Portal")
        with st.form("login_form"):
            company_name = st.text_input("Company Name", placeholder="Your company")
            password = st.text_input("Password", type="password", placeholder="Enter access password")
            if st.form_submit_button("Access Chat", use_container_width=True):
                if password == AUTH_PASSWORD:
                    st.session_state.authenticated = True
                    st.session_state.company_name = company_name or "Demo Company"
                    st.rerun()
                else:
                    st.error("⚠️ Invalid password")
        st.caption("*Set APP_PASSWORD or disable auth via ENABLE_AUTH=false.*")

# -----------------------------------------------------------------------------
# MAIN CHAT INTERFACE
# -----------------------------------------------------------------------------
else:
    if not AUTH_ENABLED:
        st.info("Authentication is disabled for this template. Set ENABLE_AUTH=true and provide APP_PASSWORD to re-enable access control.")
    # Sidebar
    with st.sidebar:
        # View toggle
        view_cols = st.columns(2)
        with view_cols[0]:
            if st.button("💬 Chat", use_container_width=True, 
                        type="primary" if st.session_state.current_view == "chat" else "secondary"):
                st.session_state.current_view = "chat"
                st.rerun()
        with view_cols[1]:
            if st.button("📝 Contact", use_container_width=True,
                        type="primary" if st.session_state.current_view == "next_steps" else "secondary"):
                st.session_state.current_view = "next_steps"
                st.rerun()
        
        st.markdown("---")
        
        # Show different sidebar content based on view
        if st.session_state.current_view == "chat":
            st.markdown("### 🤖 Select Agent")
            
            for agent_id, agent in AGENTS.items():
                is_selected = st.session_state.current_agent == agent_id
                if st.button(
                    f"{agent.icon} {agent.name}",
                    key=f"agent_{agent_id}",
                    use_container_width=True,
                    type="primary" if is_selected else "secondary"
                ):
                    switch_agent(agent_id)
                    st.rerun()
            
            st.markdown("---")
            st.markdown(f"### {current_agent.icon} Active Agent")
            st.caption(current_agent.description)
            st.markdown("**Domains:**")
            for d in current_agent.include_domains[:3]:
                st.markdown(f"- `{d}`")
            
            st.markdown("---")
            st.markdown("### ❓ Quick Questions")
            
            for q in current_agent.quick_questions:
                if st.button(q, key=f"q_{q}", use_container_width=True):
                    st.session_state.show_welcome = False
                    st.session_state.pending_prompt = q
                    st.rerun()
            
            # Export chat button
            if st.session_state.messages:
                st.markdown("---")
                st.markdown("### 📥 Export Chat")
                md_content = export_chat_markdown(
                    st.session_state.messages,
                    current_agent,
                st.session_state.get("company_name", "Demo Company")
                )
                st.download_button(
                    "📄 Download as Markdown",
                    data=md_content,
                    file_name=f"chat_{current_agent.id}_{datetime.now().strftime('%Y%m%d_%H%M')}.md",
                    mime="text/markdown",
                    use_container_width=True
                )
        
        else:  # next_steps view
            st.markdown("### 🔗 Quick Resources")
            st.markdown("""
- [📚 Product Docs](https://docs.example.com)
- [🧭 Getting Started Guide](https://example.com/getting-started)
- [🧑‍💻 API Reference](https://api.example.com)
- [💬 Community](https://community.example.com)
            """)
            
            st.markdown("---")
            st.markdown("### 📞 Direct Contact")
            st.info("**contact@example.com**")
        
        st.markdown("---")
        
        # Status indicators
        tavily_ok = bool(get_api_key("TAVILY_API_KEY"))
        anthropic_ok = bool(get_api_key("ANTHROPIC_API_KEY"))
        db_ok = DB_AVAILABLE
        st.caption(f"⚡ Tavily {'✅' if tavily_ok else '❌'} | Claude {'✅' if anthropic_ok and ANTHROPIC_AVAILABLE else '❌'} | DB {'✅' if db_ok else '❌'}")
        
        st.markdown("---")
        st.markdown(f"**Company:** {st.session_state.get('company_name', 'Demo Company')}")
        if st.button("🚪 Logout", use_container_width=True):
            st.session_state.authenticated = False
            st.session_state.messages = []
            st.session_state.show_welcome = True
            st.session_state.conversation_id = None
            st.session_state.message_feedback = {}
            st.session_state.follow_ups = []
            st.rerun()
    
    # =========================================================================
    # MAIN CONTENT AREA - Switches between Chat and Next Steps
    # =========================================================================
    
    if st.session_state.current_view == "chat":
        # ----- CHAT VIEW -----
        st.markdown(f'<h1 class="main-header">{current_agent.icon} {current_agent.name}</h1>', unsafe_allow_html=True)
        st.markdown(f'<span class="agent-badge">🔍 {", ".join(current_agent.include_domains[:2])}</span>', unsafe_allow_html=True)
        
        # Voice input section (commented out - Whisper integration needs debugging)
        # voice_col1, voice_col2 = st.columns([4, 1])
        # with voice_col2:
        #     audio_input = st.audio_input("🎤", key="voice_input", label_visibility="collapsed")
        # 
        # if audio_input:
        #     with st.spinner("🎤 Transcribing..."):
        #         transcript = transcribe_audio(audio_input.read())
        #         if transcript:
        #             st.session_state.pending_prompt = transcript
        #             st.session_state.show_welcome = False
        #             st.rerun()
        #         else:
        #             st.error("Could not transcribe audio. Try again.")
        
        chat_container = st.container(height=450)
        
        with chat_container:
            if st.session_state.show_welcome and not st.session_state.messages:
                st.markdown(f"""
### 👋 Welcome!

I'm your **{current_agent.name}** - {current_agent.description.lower()}

**How I work:**
- 🔍 Real-time search across {', '.join(current_agent.include_domains[:2])}
- 🤖 AI synthesizes results with **streaming** responses
- 📚 Sources linked for every answer

⚠️ *Please avoid sharing proprietary information, SOWs, RFPs, or confidential customer data.*

**Try asking:** {current_agent.quick_questions[0]}
                """)
            
            for idx, message in enumerate(st.session_state.messages):
                with st.chat_message(message["role"]):
                    st.markdown(message["content"])
                    
                    if message["role"] == "assistant":
                        # Action buttons row
                        btn_cols = st.columns([1, 1, 7])
                        
                        # Copy button (commented out - doesn't actually copy, just shows text)
                        # with btn_cols[0]:
                        #     if st.button("📋", key=f"copy_{idx}", help="Copy to clipboard"):
                        #         st.session_state[f"copied_{idx}"] = True
                        #         st.toast("Copied to clipboard!", icon="✅")
                        
                        # Thumbs up
                        with btn_cols[0]:
                            current_feedback = st.session_state.message_feedback.get(idx)
                            if st.button(
                                "👍" if current_feedback != "thumbs_up" else "👍✓",
                                key=f"up_{idx}",
                                help="Helpful"
                            ):
                                st.session_state.message_feedback[idx] = "thumbs_up"
                                # Save to DB if available
                                if DB_AVAILABLE and message.get("db_id"):
                                    db.add_feedback(
                                        message["db_id"],
                                        st.session_state.conversation_id,
                                        "thumbs_up"
                                    )
                                st.toast("Thanks for the feedback!", icon="👍")
                        
                        # Thumbs down
                        with btn_cols[1]:
                            if st.button(
                                "👎" if current_feedback != "thumbs_down" else "👎✓",
                                key=f"down_{idx}",
                                help="Not helpful"
                            ):
                                st.session_state.message_feedback[idx] = "thumbs_down"
                                if DB_AVAILABLE and message.get("db_id"):
                                    db.add_feedback(
                                        message["db_id"],
                                        st.session_state.conversation_id,
                                        "thumbs_down"
                                    )
                                st.toast("Thanks for the feedback!", icon="👎")
                        
                        # Sources expander
                        if message.get("sources"):
                            with st.expander("📚 Sources", expanded=False):
                                for src in message["sources"]:
                                    st.markdown(f"- [{src['title']}]({src['url']})")
                        
                        # Show copy content in code block for actual copying (commented out)
                        # if st.session_state.get(f"copied_{idx}"):
                        #     with st.expander("📋 Copy this text", expanded=True):
                        #         st.code(message["content"], language=None)
                        #     st.session_state[f"copied_{idx}"] = False
            
            # Handle pending prompt (new message)
            if st.session_state.pending_prompt:
                prompt = st.session_state.pending_prompt
                
                with st.chat_message("user"):
                    st.markdown(prompt)
                
                with st.chat_message("assistant"):
                    with st.spinner(f"🔍 Searching {current_agent.include_domains[0]}..."):
                        search_results = search_tavily(prompt, current_agent.include_domains)
                        context = format_search_context(search_results)
                        sources = extract_sources(search_results)
                    
                    response = st.write_stream(
                        stream_response(prompt, context, current_agent, st.session_state.messages)
                    )
                    
                    if sources:
                        with st.expander("📚 Sources", expanded=False):
                            for src in sources:
                                st.markdown(f"- [{src['title']}]({src['url']})")
                
                # Generate follow-up suggestions
                with st.spinner(""):
                    follow_ups = generate_follow_ups(prompt, response, current_agent)
                
                # Create/update conversation in DB
                user_msg_id = None
                assistant_msg_id = None
                
                if DB_AVAILABLE:
                    # Create conversation if needed
                    if not st.session_state.conversation_id:
                        st.session_state.conversation_id = db.create_conversation(
                            st.session_state.get("company_name", "Demo Company"),
                            current_agent.id,
                            prompt[:100]  # Title from first message
                        )
                    
                    # Save messages
                    if st.session_state.conversation_id:
                        user_msg_id = db.add_message(
                            st.session_state.conversation_id,
                            "user",
                            prompt
                        )
                        assistant_msg_id = db.add_message(
                            st.session_state.conversation_id,
                            "assistant",
                            response,
                            sources=sources,
                            follow_ups=follow_ups
                        )
                
                # Update session state
                st.session_state.messages.append({
                    "role": "user",
                    "content": prompt,
                    "db_id": user_msg_id
                })
                st.session_state.messages.append({
                    "role": "assistant",
                    "content": response,
                    "sources": sources,
                    "db_id": assistant_msg_id
                })
                st.session_state.follow_ups = follow_ups
                st.session_state.pending_prompt = None
                st.rerun()
        
        # Follow-up suggestions (outside chat container)
        if st.session_state.follow_ups and st.session_state.messages:
            st.markdown("**💡 Follow-up questions:**")
            fu_cols = st.columns(len(st.session_state.follow_ups))
            for i, fu in enumerate(st.session_state.follow_ups):
                with fu_cols[i]:
                    if st.button(fu, key=f"fu_{i}", use_container_width=True):
                        st.session_state.pending_prompt = fu
                        st.session_state.show_welcome = False
                        st.rerun()
        
        # Chat input
        st.caption("⚠️ Do not share proprietary info, SOWs, RFPs, or confidential data.")
        if prompt := st.chat_input(f"Ask {current_agent.name}..."):
            st.session_state.show_welcome = False
            st.session_state.pending_prompt = prompt
            st.rerun()
    
    else:
        # ----- NEXT STEPS VIEW -----
        st.markdown('<h1 class="main-header">📝 Next Steps</h1>', unsafe_allow_html=True)
        st.markdown("### Connect with an expert for personalized guidance")
        
        st.markdown("---")
        
        col1, col2 = st.columns([2, 1])
        
        with col1:
            st.markdown("#### Get in Touch")
            
            with st.form("lead_form", clear_on_submit=True):
                row1 = st.columns(2)
                with row1[0]:
                    name = st.text_input("Name *", placeholder="Your full name")
                with row1[1]:
                    email = st.text_input("Email *", placeholder="you@company.com")
                
                row2 = st.columns(2)
                with row2[0]:
                    company = st.text_input("Company", placeholder="Your company")
                with row2[1]:
                    role = st.text_input("Role", placeholder="Your job title")
                
                interest = st.selectbox("What are you interested in?", [
                    "Strategy / Planning",
                    "Product Setup",
                    "Technical Integration",
                    "Operations / Process",
                    "Training & Enablement",
                    "Other"
                ])
                
                message = st.text_area(
                    "Tell us about your needs",
                    placeholder="What challenges are you facing? What are you hoping to achieve?",
                    height=120
                )
                
                if st.form_submit_button("Connect with Expert →", use_container_width=True, type="primary"):
                    if name and email:
                        # Save to DB if available
                        if DB_AVAILABLE:
                            db.save_lead(
                                name, email, company, role, interest, message,
                                st.session_state.conversation_id
                            )
                        
                        # Send email notification
                        email_sent = send_lead_notification(name, email, company, role, interest, message)
                        
                        if email_sent:
                            st.success("✅ Thanks! Our team will reach out within 24 hours.")
                            st.balloons()
                        else:
                            st.success("✅ Thanks! We've received your info.")
                            st.caption("(Email notification not configured)")
                    else:
                        st.error("Please provide your name and email")
        
        with col2:
            st.markdown("#### 📚 Resources")
            st.markdown("""
- [📚 Product Docs](https://docs.example.com)
- [🧭 Getting Started](https://example.com/getting-started)
- [🧑‍💻 API Reference](https://api.example.com)
- [💬 Community](https://community.example.com)
            """)
            
            st.markdown("---")
            st.markdown("#### 📞 Direct Contact")
            st.info("**Email:** contact@example.com")
        
        # Operations Calling content - full width below the form
        st.markdown("---")
        st.markdown("### 🎬 Featured Content")
        
        oc_cols = st.columns(3)
        
        with oc_cols[0]:
            st.markdown("**📺 How-to Videos**")
            st.markdown("""
- [Onboarding Playlist](https://example.com/onboarding-playlist)
- [Feature Deep Dives](https://example.com/feature-deep-dives)
- [Release Highlights](https://example.com/release-highlights)
            """)
        
        with oc_cols[1]:
            st.markdown("**🤖 Agent Examples**")
            st.markdown("""
- [Example Prompts](https://example.com/agent-prompts)
- [Agent Playbooks](https://example.com/agent-playbooks)
- [Demo Clips](https://example.com/agent-demos)
            """)
        
        with oc_cols[2]:
            st.markdown("**🚀 Launch Kits**")
            st.markdown("""
- [Kickoff Template](https://example.com/kickoff-template)
- [Rollout Plan](https://example.com/rollout-plan)
- [Comms Pack](https://example.com/comms-pack)
            """)

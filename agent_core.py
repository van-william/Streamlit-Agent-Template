"""
Agent core logic - extracted for testability and evals.
Can be imported without running Streamlit UI.
"""

import os
import requests
from typing import List, Dict, Optional
from dataclasses import dataclass

# Load .env file if present
from dotenv import load_dotenv
load_dotenv()

# Try to import openai
try:
    from openai import OpenAI
    OPENAI_AVAILABLE = True
except ImportError:
    OPENAI_AVAILABLE = False

# =============================================================================
# API KEY MANAGEMENT
# =============================================================================

def get_api_key(key_name: str) -> Optional[str]:
    """Get API key from environment"""
    return os.getenv(key_name)

# =============================================================================
# LOCAL REFERENCE DOCUMENTS
# =============================================================================

def load_reference_docs(folder_name: str) -> str:
    """Load all markdown files from a specified folder"""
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
                        title = filename.replace(".md", "")
                        docs.append(f"## {title}\n\n{content}")
            except Exception:
                continue
    
    return "\n\n---\n\n".join(docs) if docs else ""

# Load references for each agent type (template-friendly names)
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
# TAVILY SEARCH
# =============================================================================

def search_tavily(query: str, include_domains: List[str], max_results: int = 5) -> Dict:
    """Search using Tavily API"""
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

# =============================================================================
# MESSAGE BUILDING
# =============================================================================

def get_agent_references(agent: Agent) -> str:
    """Get the appropriate references for an agent based on its local_refs_dir"""
    if agent.local_refs_dir == "agent_one_references":
        return AGENT_ONE_REFERENCES
    elif agent.local_refs_dir == "agent_two_references":
        return AGENT_TWO_REFERENCES
    return ""

def build_messages(query: str, context: str, agent: Agent, history: List[Dict] = None) -> List[Dict]:
    """Build the message array for the OpenAI API"""
    history = history or []
    
    system_parts = [agent.system_prompt]
    
    local_refs = get_agent_references(agent)
    if agent.local_refs_dir and local_refs:
        system_parts.append(f"""
=== INTERNAL REFERENCE DOCUMENTS ===
The following is your primary knowledge base. Use this information as your authoritative source:

{local_refs}

=== END REFERENCE DOCUMENTS ===""")
    
    if context and "Search unavailable" not in context:
        system_parts.append(f"""
=== REAL-TIME WEB SEARCH RESULTS ===
{context}
=== END SEARCH RESULTS ===""")
    
    system_parts.append("""
Instructions:
- Prioritize information from internal reference documents when available
- Supplement with web search results for additional context
- Cite sources naturally
- Be conversational but professional
- Use markdown formatting for readability""")
    
    system_content = "\n\n".join(system_parts)
    messages = [{"role": "system", "content": system_content}]
    
    for msg in history[-6:]:
        messages.append({"role": msg["role"], "content": msg["content"]})
    
    messages.append({"role": "user", "content": query})
    return messages

# =============================================================================
# CORE GENERATE ANSWER FUNCTION (for evals)
# =============================================================================

def generate_answer(agent_id: str, prompt: str, history: List[Dict] = None, skip_search: bool = False) -> Dict:
    """
    Main function for generating agent responses - testable without Streamlit.
    
    Args:
        agent_id: One of "advisor_general", "product_guide", "research_scout"
        prompt: The user's question
        history: Optional conversation history
        skip_search: If True, skip Tavily search (faster for evals)
    
    Returns:
        Dict with keys: agent, prompt, response, sources, error
    """
    history = history or []
    
    if agent_id not in AGENTS:
        return {
            "agent": agent_id,
            "prompt": prompt,
            "response": "",
            "sources": [],
            "error": f"Unknown agent: {agent_id}"
        }
    
    agent = AGENTS[agent_id]
    
    # Search (optional)
    context = ""
    sources = []
    if not skip_search:
        search_results = search_tavily(prompt, agent.include_domains)
        context = format_search_context(search_results)
        if search_results.get("results"):
            sources = [{"title": r.get("title", "")[:60], "url": r.get("url", "")} 
                      for r in search_results["results"][:3]]
    
    # Build messages
    messages = build_messages(prompt, context, agent, history)
    
    # Generate response
    api_key = get_api_key("OPENAI_API_KEY")
    
    if not api_key:
        return {
            "agent": agent_id,
            "prompt": prompt,
            "response": f"[No OpenAI API key] Context: {context[:500]}...",
            "sources": sources,
            "error": "OPENAI_API_KEY not configured"
        }
    
    try:
        if OPENAI_AVAILABLE:
            client = OpenAI(api_key=api_key)
            response = client.chat.completions.create(
                model="gpt-4o-mini",
                messages=messages,
                max_tokens=1000,
                temperature=0.7,
            )
            response_text = response.choices[0].message.content
        else:
            # Fallback to requests
            resp = requests.post(
                "https://api.openai.com/v1/chat/completions",
                headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
                json={"model": "gpt-4o-mini", "messages": messages, "max_tokens": 1000},
                timeout=60
            )
            resp.raise_for_status()
            response_text = resp.json()["choices"][0]["message"]["content"]
        
        return {
            "agent": agent_id,
            "prompt": prompt,
            "response": response_text,
            "sources": sources,
            "error": None
        }
        
    except Exception as e:
        return {
            "agent": agent_id,
            "prompt": prompt,
            "response": "",
            "sources": sources,
            "error": str(e)
        }


# =============================================================================
# CLI TEST
# =============================================================================

if __name__ == "__main__":
    # Quick test
    print("Testing agent_core.py...")
    print(f"Loaded {len(AGENT_ONE_REFERENCES) + len(AGENT_TWO_REFERENCES)} chars of reference docs")
    print(f"Available agents: {list(AGENTS.keys())}")
    
    # Test generate_answer
    result = generate_answer("product_guide", "How do I set this up?", skip_search=True)
    print(f"\nTest result:")
    print(f"  Agent: {result['agent']}")
    print(f"  Prompt: {result['prompt']}")
    print(f"  Response: {result['response'][:200]}...")
    print(f"  Error: {result['error']}")


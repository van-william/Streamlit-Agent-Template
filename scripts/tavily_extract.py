#!/usr/bin/env python3
"""
Tavily Content Extraction Script
Extracts content from URLs using Tavily API and generates markdown summaries.
"""

import os
import sys
from datetime import datetime
from pathlib import Path

# Add parent directory to path for imports
sys.path.insert(0, str(Path(__file__).parent.parent))

from dotenv import load_dotenv
from tavily import TavilyClient
from openai import OpenAI

# Load environment variables from project root
env_path = Path(__file__).parent.parent.parent / ".env"
load_dotenv(env_path)

# Content sources configuration
SOURCES = {
    "gilad_consulting": {
        "name": "Gilad L Consulting",
        "url": "https://www.giladlconsulting.com/",
        "domain": "giladlconsulting.com",
        "description": "manufacturing technology, digital transformation, composability, and industrial innovation",
        "output_file": "gilad_consulting_summaries.md",
        # Discovery search queries for finding content
        "discovery_queries": [
            "manufacturing digital transformation",
            "composable manufacturing MES",
            "agentic AI manufacturing",
            "ISA-95 industry 4.0",
            "no-code manufacturing",
        ],
        "urls": [
            "https://www.giladlconsulting.com/2025/11/experimenting-with-ai-as-creative.html",
            "https://www.giladlconsulting.com/2025/10/composability-governance-and-future-of.html",
            "https://www.giladlconsulting.com/2025/09/a-composable-agentic-framework-for.html",
            "https://www.giladlconsulting.com/2025/09/itot-convergence-still-vague-still.html",
            "https://www.giladlconsulting.com/2025/08/why-are-we-still-talking-about-meserp.html",
            "https://www.giladlconsulting.com/2025/06/dont-be-last-dinosaur-your-plants.html",
            "https://www.giladlconsulting.com/2025/06/how-holonic-dreams-are-becoming.html",
            "https://www.giladlconsulting.com/2025/02/experiencing-realities-of-disruptive.html",
            "https://www.giladlconsulting.com/2024/10/the-5-pillars-of-composability.html",
            "https://www.giladlconsulting.com/2024/08/about-accountants-and-production.html",
            "https://www.giladlconsulting.com/2024/07/the-power-of-teams.html",
            "https://www.giladlconsulting.com/2024/07/orchestrating-digital-solutions-with.html",
            "https://www.giladlconsulting.com/2024/06/empowering-factory-floor-no-code-takes.html",
            "https://www.giladlconsulting.com/2024/05/taming-lone-wolf-how-to-avoid-custom.html",
            "https://www.giladlconsulting.com/2024/05/ok-lets-talk-isa-95.html",
        ]
    },
    "lean_org": {
        "name": "Lean Enterprise Institute",
        "url": "https://www.lean.org/",
        "domain": "lean.org",
        "description": "lean thinking, operational excellence, continuous improvement, and manufacturing best practices",
        "output_file": "lean_org_summaries.md",
        # Discovery search queries for finding content
        "discovery_queries": [
            "lean transformation framework",
            "A3 problem solving manufacturing",
            "kaizen continuous improvement",
            "Toyota production system TPS",
            "lean leadership coaching",
            "value stream mapping",
            "operational excellence lean",
            "PDCA cycle manufacturing",
        ],
        "urls": [
            # Core concepts
            "https://www.lean.org/explore-lean/what-is-lean/",
            "https://www.lean.org/explore-lean/the-lean-transformation-framework/",
            "https://www.lean.org/explore-lean/a-brief-history-of-lean/",
            # Topic pages
            "https://www.lean.org/explore-lean/operations/",
            "https://www.lean.org/explore-lean/lean-product-and-process-development/",
            "https://www.lean.org/explore-lean/problem-solving/",
            "https://www.lean.org/explore-lean/coaching/",
            "https://www.lean.org/explore-lean/executive-leadership/",
            "https://www.lean.org/explore-lean/line-management/",
            # Recent Lean Post articles
            "https://www.lean.org/the-lean-post/articles/from-toyota-to-tech-wiring-organizations-to-win/",
            "https://www.lean.org/the-lean-post/articles/the-management-brief-the-lean-transformation-framework-throughout-2025/",
            "https://www.lean.org/the-lean-post/articles/lean-ai-journal-lean-and-ai/",
        ]
    }
}

# Legacy variable for backwards compatibility
GILAD_CONSULTING_URLS = SOURCES["gilad_consulting"]["urls"]


def discover_urls(source_config: dict, tavily_client: TavilyClient, max_results_per_query: int = 10) -> list[str]:
    """
    Discover URLs on a domain using Tavily search.
    
    Args:
        source_config: Source configuration with domain and discovery_queries
        tavily_client: Initialized Tavily client
        max_results_per_query: Max results per search query
        
    Returns:
        List of discovered URLs (deduplicated)
    """
    domain = source_config.get("domain", "")
    queries = source_config.get("discovery_queries", [])
    
    if not domain or not queries:
        print(f"  No domain or discovery queries configured")
        return []
    
    print(f"Discovering URLs on {domain}...")
    discovered_urls = set()
    
    # Also include the pre-configured URLs as a baseline
    for url in source_config.get("urls", []):
        discovered_urls.add(url)
    
    for query in queries:
        search_query = f"{query} site:{domain}"
        print(f"  Searching: '{search_query}'")
        
        try:
            response = tavily_client.search(
                query=search_query,
                max_results=max_results_per_query,
                include_domains=[domain],
            )
            
            for result in response.get("results", []):
                url = result.get("url", "")
                if url and domain in url:
                    discovered_urls.add(url)
                    
            print(f"    Found {len(response.get('results', []))} results")
            
        except Exception as e:
            print(f"    Search error: {e}")
    
    # Filter out non-article URLs (homepages, category pages, etc.)
    filtered_urls = []
    skip_patterns = [
        "/tag/", "/category/", "/page/", "/author/",
        "/cart", "/checkout", "/account", "/search",
        "?", "#",
    ]
    
    for url in discovered_urls:
        # Skip URLs that look like navigation/utility pages
        if any(pattern in url.lower() for pattern in skip_patterns):
            continue
        # Skip very short paths (likely homepages)
        path = url.replace(f"https://www.{domain}", "").replace(f"https://{domain}", "")
        if len(path.strip("/")) < 5:
            continue
        filtered_urls.append(url)
    
    print(f"✓ Discovered {len(filtered_urls)} unique article URLs (filtered from {len(discovered_urls)} total)")
    return sorted(filtered_urls)


def extract_content(urls: list[str], tavily_client: TavilyClient) -> list[dict]:
    """
    Extract content from a list of URLs using Tavily API.
    
    Args:
        urls: List of URLs to extract content from
        tavily_client: Initialized Tavily client
        
    Returns:
        List of extraction results with url, content, and metadata
    """
    print(f"Extracting content from {len(urls)} URLs...")
    
    results = []
    # Process in batches of 5 (Tavily's recommended batch size)
    batch_size = 5
    
    for i in range(0, len(urls), batch_size):
        batch = urls[i:i + batch_size]
        print(f"  Processing batch {i // batch_size + 1}: {len(batch)} URLs")
        
        try:
            response = tavily_client.extract(urls=batch)
            
            for result in response.get("results", []):
                results.append({
                    "url": result.get("url", ""),
                    "content": result.get("raw_content", ""),
                    "title": extract_title_from_url(result.get("url", "")),
                })
                print(f"    ✓ Extracted: {result.get('url', 'unknown')[:60]}...")
                
            # Track failed extractions
            for failed in response.get("failed_results", []):
                print(f"    ✗ Failed: {failed.get('url', 'unknown')[:60]}...")
                
        except Exception as e:
            print(f"    ✗ Batch error: {e}")
            
    print(f"Successfully extracted {len(results)} articles")
    return results


def extract_title_from_url(url: str) -> str:
    """Extract a readable title from the URL path."""
    # Get the last part of the path before .html
    path = url.rstrip("/").split("/")[-1]
    title = path.replace(".html", "").replace("-", " ").title()
    return title


def summarize_article(content: str, title: str, openai_client: OpenAI) -> str:
    """
    Generate a summary of an article using OpenAI.
    
    Args:
        content: Raw article content
        title: Article title
        openai_client: Initialized OpenAI client
        
    Returns:
        Markdown-formatted summary
    """
    if not content or len(content) < 100:
        return f"*Content too short or empty to summarize.*"
    
    # Truncate very long content
    max_content_length = 15000
    if len(content) > max_content_length:
        content = content[:max_content_length] + "..."
    
    prompt = f"""Summarize this article about manufacturing technology and digital transformation.
    
Article Title: {title}

Article Content:
{content}

Provide a structured summary with:
1. **Key Thesis** (1-2 sentences)
2. **Main Points** (3-5 bullet points)
3. **Relevance to Manufacturing** (1-2 sentences on practical implications)

Keep the summary concise but informative. Use markdown formatting."""

    try:
        response = openai_client.chat.completions.create(
            model="gpt-4o-mini",
            messages=[
                {"role": "system", "content": "You are an expert at summarizing technical articles about manufacturing, digital transformation, and industrial technology."},
                {"role": "user", "content": prompt}
            ],
            max_tokens=500,
            temperature=0.3
        )
        return response.choices[0].message.content
    except Exception as e:
        return f"*Error generating summary: {e}*"


def generate_markdown_output(articles: list[dict], source_config: dict, openai_client: OpenAI) -> str:
    """
    Generate a complete markdown document with summaries of all articles.
    
    Args:
        articles: List of extracted articles with url, content, title
        source_config: Configuration dict with name, url, description
        openai_client: Initialized OpenAI client
        
    Returns:
        Complete markdown document
    """
    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    
    md_lines = [
        f"# {source_config['name']} - Article Summaries",
        "",
        f"*Generated: {timestamp}*",
        "",
        f"This document contains summaries of articles from [{source_config['name']}]({source_config['url']}), "
        f"covering topics in {source_config['description']}.",
        "",
        "---",
        "",
    ]
    
    # Sort articles by URL (which effectively sorts by date, newest first)
    articles_sorted = sorted(articles, key=lambda x: x["url"], reverse=True)
    
    for i, article in enumerate(articles_sorted, 1):
        print(f"Summarizing article {i}/{len(articles_sorted)}: {article['title'][:40]}...")
        
        summary = summarize_article(
            article["content"], 
            article["title"],
            openai_client
        )
        
        md_lines.extend([
            f"## {article['title']}",
            "",
            f"**Source:** [{article['url']}]({article['url']})",
            "",
            summary,
            "",
            "---",
            "",
        ])
    
    return "\n".join(md_lines)


def process_source(
    source_key: str, 
    tavily_client: TavilyClient, 
    openai_client: OpenAI,
    discover: bool = False,
    max_urls: int = 50,
) -> bool:
    """
    Process a single content source.
    
    Args:
        source_key: Key from SOURCES dict (e.g., "gilad_consulting", "lean_org")
        tavily_client: Initialized Tavily client
        openai_client: Initialized OpenAI client
        discover: If True, use Tavily search to discover URLs first
        max_urls: Maximum URLs to process (for cost control)
        
    Returns:
        True if successful, False otherwise
    """
    if source_key not in SOURCES:
        print(f"Error: Unknown source '{source_key}'")
        print(f"Available sources: {', '.join(SOURCES.keys())}")
        return False
    
    source_config = SOURCES[source_key]
    
    print()
    print(f"Processing: {source_config['name']}")
    print("-" * 40)
    
    # Get URLs - either discover or use pre-configured list
    if discover:
        urls = discover_urls(source_config, tavily_client)
    else:
        urls = source_config["urls"]
    
    # Limit URLs for cost control
    if len(urls) > max_urls:
        print(f"  Limiting to {max_urls} URLs (from {len(urls)} discovered)")
        urls = urls[:max_urls]
    
    if not urls:
        print(f"No URLs to process for {source_config['name']}.")
        return False
    
    # Extract content from URLs
    articles = extract_content(urls, tavily_client)
    
    if not articles:
        print(f"No articles extracted for {source_config['name']}.")
        return False
    
    print()
    print("Generating summaries...")
    
    # Generate markdown output
    markdown_content = generate_markdown_output(articles, source_config, openai_client)
    
    # Write output file
    output_dir = Path(__file__).parent / "transformation_references"
    output_dir.mkdir(exist_ok=True)
    
    output_file = output_dir / source_config["output_file"]
    output_file.write_text(markdown_content)
    
    print(f"✓ Output written to: {output_file}")
    print(f"✓ Total articles processed: {len(articles)}")
    
    return True


def main():
    """Main execution function."""
    import argparse
    
    parser = argparse.ArgumentParser(
        description="Extract and summarize content from web sources using Tavily API"
    )
    parser.add_argument(
        "sources",
        nargs="*",
        default=list(SOURCES.keys()),
        help=f"Sources to process. Available: {', '.join(SOURCES.keys())}. Default: all"
    )
    parser.add_argument(
        "--list",
        action="store_true",
        help="List available sources and exit"
    )
    parser.add_argument(
        "--discover",
        action="store_true",
        help="Use Tavily search to discover URLs before extraction (finds more content)"
    )
    parser.add_argument(
        "--max-urls",
        type=int,
        default=50,
        help="Maximum URLs to process per source (default: 50, for cost control)"
    )
    
    args = parser.parse_args()
    
    if args.list:
        print("Available sources:")
        for key, config in SOURCES.items():
            queries = len(config.get("discovery_queries", []))
            print(f"  {key}: {config['name']} ({len(config['urls'])} URLs, {queries} discovery queries)")
        sys.exit(0)
    
    # Validate environment variables
    tavily_key = os.getenv("TAVILY_API_KEY")
    openai_key = os.getenv("OPENAI_API_KEY")
    
    if not tavily_key:
        print("Error: TAVILY_API_KEY not found in environment variables")
        print("Add TAVILY_API_KEY to your .env file")
        sys.exit(1)
        
    if not openai_key:
        print("Error: OPENAI_API_KEY not found in environment variables")
        print("Add OPENAI_API_KEY to your .env file")
        sys.exit(1)
    
    # Initialize clients
    tavily_client = TavilyClient(api_key=tavily_key)
    openai_client = OpenAI(api_key=openai_key)
    
    print("=" * 60)
    print("Tavily Content Extraction & Summarization")
    if args.discover:
        print("Mode: DISCOVERY (searching for URLs first)")
    else:
        print("Mode: STATIC (using pre-configured URLs)")
    print("=" * 60)
    
    # Process each requested source
    success_count = 0
    for source_key in args.sources:
        if process_source(
            source_key, 
            tavily_client, 
            openai_client,
            discover=args.discover,
            max_urls=args.max_urls,
        ):
            success_count += 1
    
    print()
    print("=" * 60)
    print(f"✓ Completed: {success_count}/{len(args.sources)} sources processed")
    print("=" * 60)


if __name__ == "__main__":
    main()


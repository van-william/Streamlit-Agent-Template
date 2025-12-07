#!/usr/bin/env python3
"""
Run evals on all agents and output structured CSV.

Usage:
    python run_evals.py                    # Run all evals, output to evals_output.csv
    python run_evals.py --output results.csv
    python run_evals.py --agent product_guide  # Only test one agent
    python run_evals.py --skip-search      # Skip Tavily search (faster)
    python run_evals.py --prompts custom_prompts.txt  # Use custom prompts file
"""

import csv
import argparse
from datetime import datetime
from typing import List, Dict
import sys

from agent_core import AGENTS, generate_answer

# =============================================================================
# DEFAULT EVAL PROMPTS (per agent)
# =============================================================================

EVAL_PROMPTS = {
    "advisor_general": [
        "Give me a 5-step kickoff checklist.",
        "What pitfalls should I avoid when rolling this out?",
        "How do I measure success in the first 30 days?",
        "Write a short announcement email to stakeholders.",
        "List common objections and how to answer them.",
    ],
    "product_guide": [
        "How do I install and configure the basics?",
        "Provide a minimal working example.",
        "How do I troubleshoot authentication issues?",
        "What are safe defaults for a new workspace?",
        "How do I back up and restore configurations?",
    ],
    "research_scout": [
        "Summarize the latest news about this topic.",
        "List the top 3 vendors and their strengths.",
        "What risks or compliance concerns should I watch?",
        "Give me a pros/cons table for the leading options.",
        "Share 3 follow-up questions to deepen discovery.",
    ],
}

# =============================================================================
# EVAL RUNNER
# =============================================================================

def run_evals(
    agents: List[str] = None,
    prompts: Dict[str, List[str]] = None,
    skip_search: bool = False,
    verbose: bool = True
) -> List[Dict]:
    """
    Run evaluation prompts through agents and collect results.
    
    Args:
        agents: List of agent IDs to test (default: all)
        prompts: Dict of agent_id -> list of prompts (default: EVAL_PROMPTS)
        skip_search: Skip Tavily search for faster evals
        verbose: Print progress
    
    Returns:
        List of result dicts with: agent, prompt, response, sources, error, timestamp
    """
    agents = agents or list(AGENTS.keys())
    prompts = prompts or EVAL_PROMPTS
    
    results = []
    total = sum(len(prompts.get(a, [])) for a in agents)
    current = 0
    
    for agent_id in agents:
        if agent_id not in AGENTS:
            print(f"⚠️ Unknown agent: {agent_id}, skipping")
            continue
        
        agent_prompts = prompts.get(agent_id, [])
        if not agent_prompts:
            print(f"⚠️ No prompts for agent: {agent_id}, skipping")
            continue
        
        if verbose:
            print(f"\n{'='*60}")
            print(f"🤖 Agent: {AGENTS[agent_id].name} ({agent_id})")
            print(f"{'='*60}")
        
        for prompt in agent_prompts:
            current += 1
            if verbose:
                print(f"\n[{current}/{total}] Prompt: {prompt[:50]}...")
            
            result = generate_answer(agent_id, prompt, skip_search=skip_search)
            result["timestamp"] = datetime.now().isoformat()
            
            if verbose:
                if result["error"]:
                    print(f"  ❌ Error: {result['error']}")
                else:
                    preview = result["response"][:100].replace("\n", " ")
                    print(f"  ✅ Response: {preview}...")
            
            results.append(result)
    
    return results

def write_csv(results: List[Dict], output_path: str):
    """Write results to CSV file."""
    if not results:
        print("No results to write")
        return
    
    fieldnames = ["agent", "prompt", "response", "sources", "error", "timestamp"]
    
    with open(output_path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        
        for r in results:
            row = {
                "agent": r["agent"],
                "prompt": r["prompt"],
                "response": r["response"],
                "sources": "; ".join([s.get("url", "") for s in r.get("sources", [])]),
                "error": r.get("error", ""),
                "timestamp": r.get("timestamp", ""),
            }
            writer.writerow(row)
    
    print(f"\n✅ Results written to: {output_path}")

def load_custom_prompts(filepath: str) -> Dict[str, List[str]]:
    """
    Load custom prompts from a text file.
    
    Format:
        # agent_id
        prompt 1
        prompt 2
        
        # another_agent
        prompt 3
    """
    prompts = {}
    current_agent = None
    
    with open(filepath, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            if line.startswith("#"):
                current_agent = line[1:].strip()
                prompts[current_agent] = []
            elif current_agent:
                prompts[current_agent].append(line)
    
    return prompts

# =============================================================================
# MAIN
# =============================================================================

def main():
    parser = argparse.ArgumentParser(description="Run agent evals and output CSV")
    parser.add_argument("--output", "-o", default="evals_output.csv", help="Output CSV path")
    parser.add_argument("--agent", "-a", help="Test only specific agent ID")
    parser.add_argument("--skip-search", "-s", action="store_true", help="Skip Tavily search (faster)")
    parser.add_argument("--prompts", "-p", help="Path to custom prompts file")
    parser.add_argument("--quiet", "-q", action="store_true", help="Quiet mode")
    
    args = parser.parse_args()
    
    print("🧪 Partner Chat Agent Evals")
    print(f"   Output: {args.output}")
    print(f"   Skip search: {args.skip_search}")
    
    # Determine agents to test
    agents = [args.agent] if args.agent else None
    
    # Load prompts
    if args.prompts:
        prompts = load_custom_prompts(args.prompts)
        print(f"   Custom prompts: {args.prompts}")
    else:
        prompts = EVAL_PROMPTS
        print(f"   Using default eval prompts")
    
    # Run evals
    results = run_evals(
        agents=agents,
        prompts=prompts,
        skip_search=args.skip_search,
        verbose=not args.quiet
    )
    
    # Write results
    write_csv(results, args.output)
    
    # Summary
    print(f"\n📊 Summary:")
    print(f"   Total evals: {len(results)}")
    errors = sum(1 for r in results if r.get("error"))
    print(f"   Errors: {errors}")
    print(f"   Success rate: {((len(results) - errors) / len(results) * 100):.1f}%")

if __name__ == "__main__":
    main()


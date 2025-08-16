# ---------------------- web_tools.py ----------------------

import os, requests

# Simple Tavily integration (optional). Sign up to get an API key.
# Docs: https://docs.tavily.com/
def web_search(query: str, max_results: int = 5) -> str:
    api_key = os.getenv("TAVILY_API_KEY")
    if not api_key:
        return "Web search is disabled (no TAVILY_API_KEY set)."

    url = "https://api.tavily.com/search"
    payload = {
        "api_key": api_key,
        "query": query,
        "include_answer": True,
        "max_results": max_results,
        "search_depth": "basic",
    }
    try:
        resp = requests.post(url, json=payload, timeout=30)
        resp.raise_for_status()
        data = resp.json()
        answer = data.get("answer", "")
        results = data.get("results", [])
        bullets = "\\n".join([f"- {r.get('title')}: {r.get('url')}" for r in results])
        return f"{answer}\\n\\nTop results:\\n{bullets}"
    except Exception as e:
        return f"Web search error: {e}"


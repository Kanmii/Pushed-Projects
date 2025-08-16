# ---------------------- model_router.py ----------------------

import os
from openai import OpenAI

# Initialize Together-compatible OpenAI client
def together_client():
    api_key = os.getenv("TOGETHER_API_KEY")
    if not api_key:
        raise RuntimeError("TOGETHER_API_KEY is not set. Put it in your environment or .env file.")
    return OpenAI(api_key=api_key, base_url="https://api.together.xyz/v1")

# Your 4-model approach (exact IDs you requested)
AVAILABLE_MODELS = {
    "deepseek": "deepseek-ai/DeepSeek-R1-Distill-Llama-70B-free",
    "exaone-deep": "lgai/exaone-deep-32b",
    "exaone-instruct": "lgai/exaone-3-5-32b-instruct",
    "llama": "meta-llama/Llama-3.3-70B-Instruct-Turbo-Free",
}

def choose_model(preference: str) -> str:
    """Manual selection (if/else)."""
    return AVAILABLE_MODELS.get(preference, AVAILABLE_MODELS["llama"])

def get_agentic_model(user_prompt: str) -> str:
    """Heuristic auto-selection based on query content."""
    t = (user_prompt or "").lower()
    if any(k in t for k in ["math", "reason", "logic", "step-by-step", "chain of thought"]):
        return AVAILABLE_MODELS["deepseek"]
    if any(k in t for k in ["research", "summarize", "compare", "overview"]):
        return AVAILABLE_MODELS["exaone-deep"]
    if any(k in t for k in ["instruction", "guide", "how do i", "steps"]):
        return AVAILABLE_MODELS["exaone-instruct"]
    return AVAILABLE_MODELS["llama"]

def pick_model(user_prompt: str, manual_choice: str | None, agentic: bool) -> str:
    if agentic or not manual_choice:
        return get_agentic_model(user_prompt)
    return choose_model(manual_choice)

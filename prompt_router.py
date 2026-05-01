"""
Prompt Router — Divide and Conquer System
Uses a small, fast model (Llama 3.2 3B) to analyze the user prompt
and select only the relevant system prompt chunks to pass to the main model.
This dramatically reduces token count and speeds up the main model's execution.
"""

import os
import json
from openai import OpenAI
from dotenv import load_dotenv
import ecommerce_chunks

load_dotenv()

# Small model client — Llama 3.2 3B via NVIDIA
_router_client = None

def _get_router_client():
    """Lazy-init the router client."""
    global _router_client
    if _router_client is None:
        api_key = os.getenv("ROUTER_API_KEY") or os.getenv("NVIDIA_API_KEY") or os.getenv("API_KEY")
        _router_client = OpenAI(
            base_url="https://integrate.api.nvidia.com/v1",
            api_key=api_key,
            timeout=30.0
        )
    return _router_client


# Fast keyword-based pre-filter (no LLM call needed for obvious cases)
def _keyword_match(user_prompt: str) -> list:
    """
    Fast pre-filter: checks if user prompt contains any known keywords.
    Returns matching chunk keys without needing an LLM call.
    """
    prompt_lower = user_prompt.lower()
    matched_keys = set()
    
    kw_map = ecommerce_chunks.get_all_keywords_map()
    for keyword, chunk_key in kw_map.items():
        if keyword in prompt_lower:
            matched_keys.add(chunk_key)
    
    return list(matched_keys)


def _llm_route(user_prompt: str) -> list:
    """
    Uses Llama 3.2 3B to intelligently select which chunks are relevant.
    Only called when keyword matching isn't sufficient.
    """
    all_keys = ecommerce_chunks.get_all_chunk_keys()
    
    # Build a minimal description for the router
    chunk_descriptions = []
    for key in all_keys:
        chunk = ecommerce_chunks.ECOMMERCE_CHUNKS[key]
        keywords_str = ", ".join(chunk["keywords"][:4])
        chunk_descriptions.append(f"{key}: {keywords_str}")
    
    chunks_list = "\n".join(chunk_descriptions)
    
    router_prompt = (
        "You are a prompt router. Given a user request and available data chunks, "
        "return ONLY a JSON array of chunk keys that are relevant.\n"
        f"Available chunks:\n{chunks_list}\n\n"
        "Rules:\n"
        "- If the request mentions building a full ecommerce/store system, return ALL chunk keys.\n"
        "- If the request is about a specific feature, return only relevant chunks.\n"
        "- If no ecommerce chunks are relevant, return an empty array [].\n"
        "- Output ONLY the JSON array, nothing else.\n\n"
        f"User request: {user_prompt}"
    )
    
    try:
        client = _get_router_client()
        completion = client.chat.completions.create(
            model=os.getenv("ROUTER_MODEL", "meta/llama-3.2-3b-instruct"),
            messages=[{"role": "user", "content": router_prompt}],
            temperature=0.1,
            top_p=0.7,
            max_tokens=200,
            stream=False
        )
        
        response = completion.choices[0].message.content.strip()
        # Extract JSON array from response
        import re
        match = re.search(r'\[.*?\]', response, re.DOTALL)
        if match:
            keys = json.loads(match.group())
            # Validate keys
            valid_keys = [k for k in keys if k in ecommerce_chunks.ECOMMERCE_CHUNKS]
            return valid_keys
    except Exception as e:
        print(f"⚠️ [ROUTER] LLM routing failed, falling back to keyword match: {e}")
    
    return []


def route_prompt(user_prompt: str) -> dict:
    """
    Main router function. Analyzes user prompt and returns:
    {
        "use_ecommerce": bool,
        "chunks": list of content strings to inject,
        "chunk_keys": list of selected chunk keys
    }
    """
    # Step 1: Fast keyword pre-filter
    keyword_matches = _keyword_match(user_prompt)
    
    # Step 2: If keyword matching found ecommerce-related content
    if keyword_matches:
        # Check if it's a "full system" request — if so, include all chunks
        full_keywords = ["ecommerce", "e-commerce", "full system", "complete system", "online store", "marketplace"]
        prompt_lower = user_prompt.lower()
        is_full_system = any(kw in prompt_lower for kw in full_keywords)
        
        if is_full_system:
            # For full system: include overview + all entity chunks
            all_keys = ecommerce_chunks.get_all_chunk_keys()
            chunks = [ecommerce_chunks.get_chunk_content(k) for k in all_keys]
            return {
                "use_ecommerce": True,
                "chunks": chunks,
                "chunk_keys": all_keys
            }
        else:
            # Partial match — use keyword results, but also try LLM for accuracy
            llm_matches = _llm_route(user_prompt)
            # Merge keyword + LLM results
            all_matches = list(set(keyword_matches + llm_matches))
            # Always include overview for context
            if "ecom_overview" not in all_matches:
                all_matches.insert(0, "ecom_overview")
            
            chunks = [ecommerce_chunks.get_chunk_content(k) for k in all_matches]
            return {
                "use_ecommerce": True,
                "chunks": chunks,
                "chunk_keys": all_matches
            }
    
    # Fast bypass for UI/system messages to prevent slow LLM loading
    skip_keywords = ["i select the connector", "id:", "conn_", "please proceed", "i select the database", "db_"]
    prompt_lower = user_prompt.lower()
    
    if any(k in prompt_lower for k in skip_keywords) or len(user_prompt.strip()) < 15:
        return {
            "use_ecommerce": False,
            "chunks": [],
            "chunk_keys": []
        }

    # Step 3: No keyword matches — try LLM router as final check
    llm_matches = _llm_route(user_prompt)
    if llm_matches:
        if "ecom_overview" not in llm_matches:
            llm_matches.insert(0, "ecom_overview")
        chunks = [ecommerce_chunks.get_chunk_content(k) for k in llm_matches]
        return {
            "use_ecommerce": True,
            "chunks": chunks,
            "chunk_keys": llm_matches
        }
    
    # No ecommerce context needed
    return {
        "use_ecommerce": False,
        "chunks": [],
        "chunk_keys": []
    }


def build_system_prompt(base_prompt: str, user_prompt: str) -> str:
    """
    Builds the final system prompt by:
    1. Starting with the clean base prompt (piko_system_prompt.txt)
    2. Running the router to find relevant chunks
    3. Appending only the relevant chunks
    
    This keeps the system prompt minimal and focused.
    """
    route_result = route_prompt(user_prompt)
    
    if not route_result["use_ecommerce"]:
        return base_prompt
    
    # Append only selected chunks
    chunk_text = "\n\n".join(route_result["chunks"])
    
    return (
        f"{base_prompt}\n\n"
        f"CONTEXT — ECOMMERCE BLUEPRINT (selected sections: {', '.join(route_result['chunk_keys'])})\n"
        f"{chunk_text}"
    )

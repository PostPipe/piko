import os
import json
from openai import OpenAI
from dotenv import load_dotenv
import piko
load_dotenv()

# Configure OpenAI client for Nvidia's API
nvidia_key = os.getenv("NVIDIA_API_KEY") or os.getenv("API_KEY")
piko_key = os.getenv("PIKO_API_KEY")

if not nvidia_key:
    print("⚠️  Warning: NVIDIA_API_KEY or API_KEY not found in environment.")
    print("If you are using OpenAI directly, please set OPENAI_API_KEY.")
    nvidia_key = os.getenv("OPENAI_API_KEY")

if not nvidia_key:
    print("❌ Critical: No LLM API Key found. Please update your .env file.")
    # We will let the OpenAI client raise the error if still missing, or handle it here
    
client = OpenAI(
  base_url="https://integrate.api.nvidia.com/v1" if os.getenv("NVIDIA_API_KEY") else "https://api.openai.com/v1",
  api_key=nvidia_key,
  timeout=60.0 # Increased timeout for long-reasoning models
)

if not piko_key:
    print("⚠️  Warning: PIKO_API_KEY not found. Backend actions will fail.")

PIKO_API_KEY = piko_key

def load_system_prompt():
    prompt = "You are Piko, an AI backend automation assistant for Postpipe. Output ONLY raw JSON."
    try:
        with open("piko_system_prompt.txt", "r", encoding="utf-8") as f:
            prompt = f.read()
            
        # Automatically load all markdown datasets in the directory to provide training context
        for file in os.listdir("."):
            if file.endswith(".md"):
                try:
                    with open(file, "r", encoding="utf-8") as md_file:
                        prompt += f"\n\n{md_file.read()}"
                except Exception as md_err:
                    print(f"Warning: Could not read training data from {file}: {md_err}")
                    
    except FileNotFoundError:
        pass
        
    return prompt

SYSTEM_PROMPT = load_system_prompt()

def execute_action(action_data):
    """
    Maps the AI's JSON output to piko.py functions.
    """
    action = action_data.get("action")
    params = action_data.get("params", {})
    
    # Inject API Key into all calls
    params["api_key"] = PIKO_API_KEY
    
    mapping = {
        "verify_login": piko.verify_login,
        "get_connectors": piko.get_connectors,
        "get_databases": piko.get_databases,
        "create_form": piko.create_form,
        "update_form": piko.update_form,
        "list_forms": piko.list_forms,
        "get_form_snippets": piko.get_form_snippets,
        "create_auth_preset": piko.create_auth_preset,
        "get_auth_preset": piko.get_auth_preset,
        "get_auth_snippets": piko.get_auth_snippets,
        "list_auth_presets": piko.list_auth_presets,
        "create_system": piko.create_system,
        "list_systems": piko.list_systems
    }
    
    if action in mapping:
        func = mapping[action]
        print(f"\n[PIKO EXECUTION] Running {action}...")
        result = func(**params)
        return result
    else:
        return {"error": f"Action '{action}' is not supported."}

def piko_chat():
    messages = [{"role": "system", "content": SYSTEM_PROMPT}]
    
    print("--- PIKO AI AGENT ACTIVE ---")
    print("Ask Piko to create forms, setup auth, or manage connectors.")
    
    while True:
        user_input = input("\nYou: ")
        if user_input.lower() in ["exit", "quit"]:
            break
            
        messages.append({"role": "user", "content": user_input})
            
        try:
            # The agent can auto-loop until it needs user input
            while True:
                completion = client.chat.completions.create(
                    model="stepfun-ai/step-3.5-flash",
                    messages=messages,
                    temperature=1,
                    top_p=0.9,
                    max_tokens=16384,
                    stream=True
                )
                
                response_text = ""
                has_printed_reasoning = False
                for chunk in completion:
                    if not getattr(chunk, "choices", None) or len(chunk.choices) == 0:
                        continue
                        
                    delta = chunk.choices[0].delta
                    
                    # Handle Reasoning (Show minimal progress indicator)
                    reasoning = getattr(delta, "reasoning_content", None)
                    if reasoning:
                        if not has_printed_reasoning:
                            print("\n[PIKO THINKING]: ", end="", flush=True)
                            has_printed_reasoning = True
                        print(".", end="", flush=True) # Print a dot for each reasoning block
                    
                    # Handle Content
                    if delta.content:
                        if has_printed_reasoning:
                            print("\n" + "-"*20)
                            has_printed_reasoning = False
                        print(delta.content, end="", flush=True)
                        response_text += delta.content
                
                print() # New line after completion
                messages.append({"role": "assistant", "content": response_text})

                try:
                    # More robust JSON extraction
                    import re
                    json_match = re.search(r'\{.*\}', response_text.replace('\n', ' '), re.DOTALL)
                    if json_match:
                        action_data = json.loads(json_match.group())
                    else:
                        action_data = json.loads(response_text)
                except (json.JSONDecodeError, ValueError):
                    # If it's not JSON, assume it's just trying to chat
                    print("\n[PIKO]: " + response_text)
                    observation = "Error: Expected JSON format. Please output valid JSON actions."
                    messages.append({"role": "user", "content": observation})
                    continue
                
                action = action_data.get("action")
                
                # If Piko explicitly asks for clarification, break the auto-loop and ask the user
                if action == "ask_clarification":
                    print(f"\nPiko: {action_data['params'].get('question')}")
                    break
                
                # 1. Execute the mapped backend action
                result = execute_action(action_data)
                
                # 2. Display the result cleanly using our formatting helpers if applicable
                if result is not None:
                    if action in ["get_form_snippets", "get_auth_snippets"]:
                        piko.display_snippets(result)
                    elif action == "list_forms":
                        piko.display_forms(result)
                    elif action == "get_databases":
                        piko.display_databases(result)
                    else:
                        print(f"\n[RESULT]: {json.dumps(result, indent=2) if isinstance(result, (dict, list)) else result}")
                
                # 3. Feed the result back to model so it can evaluate and decide the next step
                observation = f"Action {action} completed. Result: {result}"
                messages.append({"role": "user", "content": observation})
                
        except Exception as e:
            if "incomplete chunked read" in str(e).lower():
                print("\n[NETWORK ERROR]: Connection was interrupted by the server. Retrying...")
                # We don't break here, the outer loop will allow the user to try again
            else:
                print(f"An error occurred: {e}")

if __name__ == "__main__":
    piko_chat()

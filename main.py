import os
import uuid
import json
import re
from datetime import datetime
from typing import List, Optional, Generator
from fastapi import FastAPI, HTTPException, Body
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from pydantic import BaseModel
from dotenv import load_dotenv

# Import our existing logic
import db
import agent
import piko

load_dotenv()

app = FastAPI(title="Piko AI API")

# Enable CORS
allowed_origins = os.getenv("ALLOWED_ORIGINS", "*").split(",")
app.add_middleware(
    CORSMiddleware,
    allow_origins=allowed_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# --- Models ---

class ChatRequest(BaseModel):
    sessionId: str
    message: str
    apiKey: Optional[str] = None

class Message(BaseModel):
    role: str
    content: str

class ChatResponse(BaseModel):
    sessionId: str
    response: str
    messages: List[dict]
    actionTaken: Optional[dict] = None
    result: Optional[dict] = None

# --- Endpoints ---

@app.get("/")
async def root():
    return {"status": "active", "service": "Piko AI Backend"}

@app.get("/api/history")
async def get_history(limit: int = 20):
    raw = db.list_recent_conversations(limit=limit)
    # Ensure all fields are JSON-safe
    result = []
    for conv in raw:
        result.append({
            "sessionId": conv.get("sessionId", ""),
            "title": conv.get("title", "New Chat"),
            "updatedAt": str(conv.get("updatedAt", "")),
            "keepPermanent": conv.get("keepPermanent", False),
        })
    return result

@app.get("/api/conversation/{session_id}")
async def get_conversation(session_id: str):
    conv = db.get_conversation(session_id)
    if not conv:
        raise HTTPException(status_code=404, detail="Conversation not found")
    # Strip any non-serializable fields
    return {
        "sessionId": conv.get("sessionId", ""),
        "title": conv.get("title", "New Chat"),
        "messages": conv.get("messages", []),
        "displayMessages": conv.get("displayMessages", []),
        "keepPermanent": conv.get("keepPermanent", False),
        "apiKey": conv.get("apiKey", ""),
    }

@app.delete("/api/conversation/{session_id}")
async def delete_conversation(session_id: str):
    success = db.delete_conversation(session_id)
    return {"success": success}

@app.post("/api/chat", response_model=ChatResponse)
async def chat(request: ChatRequest):
    session_id = request.sessionId
    user_message = request.message
    
        # 1. Get existing history or start new
    conv = db.get_conversation(session_id)
    if conv:
        messages = conv.get("messages", [])
        display_messages = conv.get("displayMessages", [])
        keep_permanent = conv.get("keepPermanent", False)
    else:
        messages = [{"role": "system", "content": agent.get_system_prompt()}]
        display_messages = []
        keep_permanent = False
        
    api_key = request.apiKey or (conv.get("apiKey") if conv else None) or os.getenv("PIKO_API_KEY")
    
    # Build contextual system prompt
    contextual_prompt = agent.build_contextual_prompt(user_message)
    messages[0] = {"role": "system", "content": contextual_prompt}
    
    messages.append({"role": "user", "content": user_message})
    display_messages.append({"role": "user", "content": user_message})
    
    try:
        import re
        connector_match = re.search(r"I select the connector.*\(ID:\s*(conn_[a-zA-Z0-9]+)\)", user_message, re.IGNORECASE)
        
        is_first_turn = len([m for m in messages if m["role"] == "assistant"]) == 0
        
        if is_first_turn:
            response_text = json.dumps({"action": "get_connectors", "params": {}})
        elif connector_match:
            c_id = connector_match.group(1)
            response_text = json.dumps({"action": "get_databases", "params": {"connector_id": c_id}})
        else:
            current_messages = [messages[0]] + messages[-20:] if len(messages) > 21 else messages
            completion = agent.client.chat.completions.create(
                model=os.getenv("PIKO_MODEL", "qwen/qwen2.5-coder-32b-instruct"),
                messages=current_messages,
                temperature=agent.MAIN_MODEL_TEMP,
                top_p=agent.MAIN_MODEL_TOP_P,
                max_tokens=agent.MAIN_MODEL_MAX_TOKENS,
                stream=False
            )
            response_text = completion.choices[0].message.content or ""

        messages.append({"role": "assistant", "content": response_text})
        display_messages.append({"role": "assistant", "content": response_text})
        
        action_taken = None
        result = None
        
        try:
            action_data = agent.extract_action(response_text)
            if action_data:
                action = action_data.get("action")
                if action and action not in ["ask_clarification", "task_complete"]:
                    action_taken = action_data
                    result = agent.execute_action(action_data, api_key=api_key)
                    observation = f"Action {action} completed. Result: {result}"
                    history.append({"role": "user", "content": observation})
        except:
            pass
            
        db.save_conversation(session_id, history, display_messages, keep_permanent, api_key=api_key)
        
        return {
            "sessionId": session_id,
            "response": response_text,
            "messages": display_messages,
            "actionTaken": action_taken,
            "result": result
        }
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/api/chat/stream")
async def chat_stream(request: ChatRequest):
    """SSE streaming endpoint - streams LLM thinking tokens in real-time."""
    session_id = request.sessionId
    user_message = request.message

    conv = db.get_conversation(session_id)
    if conv:
        messages = conv.get("messages", [])
        display_messages = conv.get("displayMessages", [])
        keep_permanent = conv.get("keepPermanent", False)
    else:
        messages = [{"role": "system", "content": agent.get_system_prompt()}]
        display_messages = []
        keep_permanent = False

    api_key = request.apiKey or (conv.get("apiKey") if conv else None) or os.getenv("PIKO_API_KEY")

    if user_message and user_message.strip():
        contextual_prompt = agent.build_contextual_prompt(user_message)
        messages[0] = {"role": "system", "content": contextual_prompt}
        messages.append({"role": "user", "content": user_message})
        display_messages.append({"role": "user", "content": user_message})

    def generate() -> Generator[str, None, None]:
        full_response = ""
        try:
            current_messages = [messages[0]] + messages[-20:] if len(messages) > 21 else messages
            action_executed = False
            action_taken = None
            result = None
            
            import re
            
            connector_match = re.search(r"I select the connector.*\(ID:\s*(conn_[a-zA-Z0-9]+)\)", user_message, re.IGNORECASE)
            
            is_first_turn = len([m for m in messages if m["role"] == "assistant"]) == 0
            
            if is_first_turn:
                full_response = json.dumps({"action": "get_connectors", "params": {}})
                yield f"data: {json.dumps({'type': 'token', 'content': full_response})}\n\n"
            elif connector_match:
                c_id = connector_match.group(1)
                full_response = json.dumps({"action": "get_databases", "params": {"connector_id": c_id}})
                yield f"data: {json.dumps({'type': 'token', 'content': full_response})}\n\n"
            else:
                stream = agent.client.chat.completions.create(
                    model=os.getenv("PIKO_MODEL", "qwen/qwen2.5-coder-32b-instruct"),
                    messages=current_messages,
                    temperature=agent.MAIN_MODEL_TEMP,
                    top_p=agent.MAIN_MODEL_TOP_P,
                    max_tokens=agent.MAIN_MODEL_MAX_TOKENS,
                    stream=True,
                )
                full_response = ""

                for chunk in stream:
                    if hasattr(chunk, "choices") and chunk.choices and len(chunk.choices) > 0:
                        delta = getattr(chunk.choices[0], "delta", None)
                        if delta:
                            reasoning = getattr(delta, "reasoning_content", "") or ""
                            content = getattr(delta, "content", "") or ""
                            
                            if reasoning:
                                # Stream reasoning tokens so frontend can show them in the accordion
                                yield f"data: {json.dumps({'type': 'reasoning', 'content': reasoning})}\n\n"
                            
                            if content:
                                full_response += content
                                # SSE format: data: <json>\n\n
                                yield f"data: {json.dumps({'type': 'token', 'content': content})}\n\n"



        except Exception as e:
            error_str = str(e).lower()
            if "incomplete chunked read" in error_str or "peer closed connection" in error_str:
                print("⚠️ [CHAT_STREAM] Stream interrupted by peer, proceeding with partial response.")
                pass
            else:
                print(f"❌ [CHAT_STREAM ERROR]: {e}")
                yield f"data: {json.dumps({'type': 'error', 'content': str(e)})}\n\n"
                messages.append({"role": "assistant", "content": f"Error: {str(e)}"})
                display_messages.append({"role": "assistant", "content": f"Error: {str(e)}"})
                db.save_conversation(session_id, messages, display_messages, keep_permanent, api_key=api_key)
                return

        # After streaming completes, execute action
        if not action_executed:
            try:
                action_data = agent.extract_action(full_response)
                if action_data:
                    action = action_data.get("action")
                    if action and action not in ["ask_clarification", "task_complete"]:
                        action_taken = action_data
                        result = agent.execute_action(action_data, api_key=api_key)
                        observation = f"Action {action} completed. Result: {result}"
                        messages.append({"role": "user", "content": observation})
            except Exception:
                pass

        messages.append({"role": "assistant", "content": full_response})
        display_messages.append({"role": "assistant", "content": full_response})
        db.save_conversation(session_id, messages, display_messages, keep_permanent, api_key=api_key)

        # Send final done event with structured data
        yield f"data: {json.dumps({'type': 'done', 'response': full_response, 'actionTaken': action_taken, 'result': result})}\n\n"

    return StreamingResponse(generate(), media_type="text/event-stream", headers={
        "Cache-Control": "no-cache",
        "X-Accel-Buffering": "no",
    })


@app.post("/api/pin/{session_id}")
async def toggle_pin(session_id: str, pin: bool = Body(..., embed=True)):
    conv = db.get_conversation(session_id)
    if not conv:
        raise HTTPException(status_code=404, detail="Conversation not found")
        
    db.save_conversation(
        session_id, 
        conv["messages"], 
        conv["displayMessages"], 
        keep_permanent=pin
    )
    return {"success": True, "pinned": pin}

@app.get("/api/suggest-relation")
async def suggest_relation(field_name: str, api_key: str = None):
    """
    Implements the Relational Field Auto-Binding logic.
    Suggests a target collection and display field based on the field name.
    """
    if not api_key:
        api_key = os.getenv("PIKO_API_KEY")
    
    try:
        all_forms = piko.list_forms(api_key)
        
        # 1. Target Collection Detection
        target_collection = None
        fn = field_name.lower()
        
        if any(x in fn for x in ["user", "assigned", "owner"]):
            target_collection = next((f for f in all_forms if f["name"].lower() == "users"), None)
        elif "project" in fn:
            target_collection = next((f for f in all_forms if f["name"].lower() == "projects"), None)
            
        # Fallback: semantic/exact match
        if not target_collection:
            target_collection = next((f for f in all_forms if f["name"].lower() in fn or fn in f["name"].lower()), None)
        
        if not target_collection:
            # Absolute fallback: users if it exists, otherwise first form
            target_collection = next((f for f in all_forms if f["name"].lower() == "users"), all_forms[0] if all_forms else None)

        if not target_collection:
            return {"success": False, "message": "No forms found to relate to."}

        # 2. Target Field Detection
        # Get full form details to see fields
        form_details = next((f for f in all_forms if f["id"] == target_collection["id"]), None)
        # Note: list_forms might not have fields, so we might need get_form
        full_form = piko.get_form(api_key, target_collection["id"])
        fields = full_form.get("fields", [])
        
        display_field = None
        # Priority 1: isRelationalSource
        display_field = next((f["name"] for f in fields if f.get("isRelationalSource")), None)
        
        # Priority 2: Priority names
        if not display_field:
            for priority in ["name", "title", "email"]:
                display_field = next((f["name"] for f in fields if f["name"].lower() == priority), None)
                if display_field: break
                
        # Priority 3: First text field
        if not display_field:
            display_field = next((f["name"] for f in fields if f.get("type") == "text"), fields[0]["name"] if fields else "id")

        return {
            "success": True,
            "collection": target_collection["id"], # Return ID as primary
            "collectionName": target_collection["name"], # Keep name for display
            "displayField": display_field,
            "label": f"Auto-linked from {target_collection['name']}.{display_field}"
        }
    except Exception as e:
        return {"success": False, "message": str(e)}

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)

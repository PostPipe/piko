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

# Enable CORS for Next.js frontend
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"], # Update this to your frontend URL in production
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
        messages = [{"role": "system", "content": agent.SYSTEM_PROMPT}]
        display_messages = []
        keep_permanent = False
        
    # 1b. Use API Key from request, fallback to DB, fallback to ENV
    api_key = request.apiKey or conv.get("apiKey") if conv else os.getenv("PIKO_API_KEY")
    
    messages.append({"role": "user", "content": user_message})
    display_messages.append({"role": "user", "content": user_message})
    
    # 2. Run Agent Turn
    # Note: For Vercel, we run non-streaming or handle streaming differently.
    # Here we do a single LLM turn. If it takes multiple tool steps, we might need a background task.
    # For now, let's implement a single-step agent logic.
    
    try:
        # LLM Completion
        # Trim history
        current_messages = [messages[0]] + messages[-10:] if len(messages) > 11 else messages
        
        completion = agent.client.chat.completions.create(
            model=os.getenv("PIKO_MODEL", "openai/gpt-oss-120b"),
            messages=current_messages,
            temperature=1,
            top_p=0.9,
            max_tokens=16384,
            stream=False # Stream=False for simple API response
        )
        
        response_text = completion.choices[0].message.content
        messages.append({"role": "assistant", "content": response_text})
        display_messages.append({"role": "assistant", "content": response_text})
        
        action_taken = None
        result = None
        
        # Try to extract action
        try:
            json_matches = list(re.finditer(r'\{.*\}', response_text.replace('\n', ' '), re.DOTALL))
            if json_matches:
                action_data = json.loads(json_matches[-1].group())
                action = action_data.get("action")
                
                if action and action not in ["ask_clarification", "task_complete"]:
                    action_taken = action_data
                    result = agent.execute_action(action_data, api_key=api_key)
                    
                    # Feed result back to messages for the NEXT turn (or return now)
                    observation = f"Action {action} completed. Result: {result}"
                    messages.append({"role": "user", "content": observation})
                    # We could loop here, but for Vercel timeouts, it's safer to return and let the client decide
        except:
            pass
            
        # 3. Save to DB
        db.save_conversation(session_id, messages, display_messages, keep_permanent, api_key=api_key)
        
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
        messages = [{"role": "system", "content": agent.SYSTEM_PROMPT}]
        display_messages = []
        keep_permanent = False

    api_key = request.apiKey or (conv.get("apiKey") if conv else None) or os.getenv("PIKO_API_KEY")

    if user_message and user_message.strip():
        messages.append({"role": "user", "content": user_message})
        display_messages.append({"role": "user", "content": user_message})

    def generate() -> Generator[str, None, None]:
        full_response = ""
        try:
            current_messages = [messages[0]] + messages[-10:] if len(messages) > 11 else messages
            action_executed = False
            action_taken = None
            result = None
            
            stream = agent.client.chat.completions.create(
                model=os.getenv("PIKO_MODEL", "openai/gpt-oss-120b"),
                messages=current_messages,
                temperature=1,
                top_p=0.9,
                max_tokens=16384,
                stream=True,
            )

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
                pass # Continue to action execution with what we have
            else:
                print(f"❌ [CHAT_STREAM ERROR]: {e}")
                yield f"data: {json.dumps({'type': 'error', 'content': str(e)})}\n\n"
                # Log the error but don't return immediately, so we can save the conversation state
                messages.append({"role": "assistant", "content": f"Error: {str(e)}"})
                display_messages.append({"role": "assistant", "content": f"Error: {str(e)}"})
                db.save_conversation(session_id, messages, display_messages, keep_permanent, api_key=api_key)
                return

        # After streaming completes, execute action if it wasn't already done in real-time
        if not action_executed:
            try:
                json_matches = list(re.finditer(r'\{.*\}', full_response.replace('\n', ' '), re.DOTALL))
                if json_matches:
                    action_data = json.loads(json_matches[-1].group())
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

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)

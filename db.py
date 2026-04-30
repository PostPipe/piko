import os
from datetime import datetime, timedelta
from pymongo import MongoClient
from dotenv import load_dotenv

load_dotenv()

MONGODB_URI = os.getenv("MONGODB_URI")
if not MONGODB_URI:
    print("⚠️ MONGODB_URI not found in .env")
    client = None
    db = None
    conversations = None
else:
    try:
        client = MongoClient(MONGODB_URI)
        db = client.get_database() # Uses database from URI (postpipe)
        conversations = db.conversations
        
        # Create TTL index on 'expiresAt' field
        # Documents will be deleted at the time specified in 'expiresAt'
        conversations.create_index("expiresAt", expireAfterSeconds=0)
    except Exception as e:
        print(f"❌ MongoDB Connection Error: {e}")
        client = None
        db = None
        conversations = None

def save_conversation(session_id, messages, display_messages, keep_permanent=False, api_key=None):
    """
    Saves or updates a conversation.
    """
    if conversations is None:
        return
        
    title = "New Chat"
    if display_messages:
        for msg in display_messages:
            if msg.get("role") == "user":
                content = msg.get("content", "")
                title = content[:28] + ("..." if len(content) > 28 else "")
                break

    data = {
        "sessionId": session_id,
        "title": title,
        "messages": messages,
        "displayMessages": display_messages,
        "updatedAt": datetime.utcnow(),
        "keepPermanent": keep_permanent
    }
    
    if api_key:
        data["apiKey"] = api_key
    else:
        # Don't overwrite existing API key if it's already there
        existing = get_conversation(session_id)
        if existing and "apiKey" in existing:
            data["apiKey"] = existing["apiKey"]

    if not keep_permanent:
        # Set expiry to 7 days from now
        data["expiresAt"] = datetime.utcnow() + timedelta(days=7)
    else:
        # Remove/Nullify expiresAt to keep permanently
        data["expiresAt"] = None
        
    try:
        conversations.update_one(
            {"sessionId": session_id},
            {"$set": data},
            upsert=True
        )
    except Exception as e:
        print(f"Error saving to MongoDB: {e}")

def get_conversation(session_id):
    if conversations is None:
        return None
    return conversations.find_one({"sessionId": session_id}, {"_id": 0})

def list_recent_conversations(limit=10):
    if conversations is None:
        return []
    return list(conversations.find({}, {"_id": 0, "sessionId": 1, "updatedAt": 1, "title": 1, "keepPermanent": 1}).sort("updatedAt", -1).limit(limit))

def delete_conversation(session_id):
    if conversations is None:
        return False
    try:
        conversations.delete_one({"sessionId": session_id})
        return True
    except Exception as e:
        print(f"Error deleting from MongoDB: {e}")
        return False

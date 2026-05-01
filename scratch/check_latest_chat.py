import sys
import os
sys.path.append(os.getcwd())
import db
import json

conv = db.list_recent_conversations(limit=1)
if conv:
    session_id = conv[0]['sessionId']
    full_conv = db.get_conversation(session_id)
    print(f"Session ID: {session_id}")
    print(f"Title: {full_conv.get('title')}")
    print("-" * 20)
    for msg in full_conv.get('displayMessages', []):
        print(f"[{msg['role'].upper()}]: {msg['content']}")
    print("-" * 20)
    print("Full Assistant Response (Internal):")
    # Check the last assistant message in 'messages'
    assistant_msgs = [m for m in full_conv.get('messages', []) if m['role'] == 'assistant']
    if assistant_msgs:
        print(assistant_msgs[-1]['content'])
else:
    print("No conversations found.")

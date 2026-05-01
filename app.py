import streamlit as st
import os
import json
import re
from openai import OpenAI
from dotenv import load_dotenv
import piko
import agent
import db
import uuid

load_dotenv()

# Session and Database Initialization
if "session_id" not in st.session_state:
    st.session_state.session_id = str(uuid.uuid4())

if "messages" not in st.session_state:
    st.session_state.messages = [{"role": "system", "content": agent.get_system_prompt()}]

if "display_messages" not in st.session_state:
    st.session_state.display_messages = []

if "keep_permanent" not in st.session_state:
    st.session_state.keep_permanent = False

if "api_key" not in st.session_state:
    st.session_state.api_key = os.getenv("PIKO_API_KEY")

def auto_save():
    db.save_conversation(
        st.session_state.session_id,
        st.session_state.messages,
        st.session_state.display_messages,
        st.session_state.keep_permanent,
        st.session_state.api_key
    )

st.set_page_config(page_title="Piko AI Agent", page_icon="⚡", layout="wide")

# ─── Global Design System ─────────────────────────────────────────────────────
st.markdown("""
<style>
  @import url('https://fonts.googleapis.com/css2?family=Inter:wght@300;400;500;600;700&display=swap');

  html, body, [class*="css"] { font-family: 'Inter', sans-serif !important; }

  /* ── Page & main area ── */
  [data-testid="stAppViewContainer"] { background: #0d0f14 !important; }
  [data-testid="stMain"]             { background: #0d0f14 !important; }
  [data-testid="block-container"]    { padding-top: 1.5rem !important; }

  /* ══════════════════════════════════════════════════════════════
     SIDEBAR  –  ChatGPT-style dark sidebar
     ══════════════════════════════════════════════════════════════ */

  /* Shell */
  [data-testid="stSidebar"] {
    background: #171717 !important;
    border-right: none !important;
    padding: 0 !important;
    width: 260px !important;
    min-width: 260px !important;
    max-width: 260px !important;
  }
  [data-testid="stSidebarUserContent"] {
    display: flex !important;
    flex-direction: column !important;
    height: 100% !important;
    min-height: calc(100vh - 40px) !important;
  }
  [data-testid="stSidebarResizer"],
  [data-testid="stSidebarResizer"] *,
  [style*="cursor: col-resize"] {
    display: none !important;
    visibility: hidden !important;
    pointer-events: none !important;
    width: 0 !important;
    height: 0 !important;
    opacity: 0 !important;
  }
  [data-testid="stSidebar"] > div:first-child { padding: 0 !important; }
  [data-testid="stSidebar"] [data-testid="stVerticalBlock"] {
    gap: 0.35rem !important;
  }

  /* Nuclear reset: strip ALL default Streamlit button styling inside sidebar */
  [data-testid="stSidebar"] button {
    background: transparent !important;
    border: none !important;
    box-shadow: none !important;
    outline: none !important;
    text-align: left !important;
    font-size: 0.72rem !important;
    white-space: nowrap !important;
    overflow: hidden !important;
    text-overflow: ellipsis !important;
  }
  [data-testid="stSidebar"] .sb-menu-item button,
  [data-testid="stSidebar"] .session-btn button,
  [data-testid="stSidebar"] .session-btn-active button {
    width: 100% !important;
    padding: 5px 12px !important;
  }
  [data-testid="stSidebar"] button > div,
  [data-testid="stSidebar"] button > span,
  [data-testid="stSidebar"] button > p,
  [data-testid="stSidebar"] button p {
    text-align: left !important;
    justify-content: flex-start !important;
    width: 100% !important;
    white-space: nowrap !important;
    overflow: hidden !important;
    text-overflow: ellipsis !important;
  }
  [data-testid="stSidebar"] [data-testid="stBaseButton-secondary"] {
    justify-content: flex-start !important;
    text-align: left !important;
  }
  [data-testid="stSidebar"] button:hover {
    background: #212121 !important;
  }
  [data-testid="stSidebar"] button:focus {
    box-shadow: none !important;
    outline: none !important;
  }
  [data-testid="stSidebarHeader"] {
    height: 0 !important; min-height: 0 !important;
    padding: 0 !important; margin: 0 !important; overflow: hidden !important;
  }
  [data-testid="stSidebarUserContent"] { padding-top: 0 !important; }

  /* Header row: logo + new-chat icon */
  .sb-header {
    display: flex; align-items: center; justify-content: space-between;
    padding: 12px 12px 8px;
    margin-bottom: 10px;
  }
  .sb-header-left { display: flex; align-items: center; gap: 8px; }
  .sb-title { font-size: 0.95rem; font-weight: 600; color: #e3e3e3; }
  .sb-icon-btn {
    width: 34px; height: 34px;
    display: flex; align-items: center; justify-content: center;
    border-radius: 8px; color: #b4b4b4; cursor: pointer;
    transition: background 0.15s, color 0.15s; flex-shrink: 0;
  }
  .sb-icon-btn:hover { background: rgba(255,255,255,0.08); color: #fff; }

  /* New chat + Search — plain text menu items like ChatGPT */
  .sb-menu-item button, .sb-menu-item button[disabled] {
    background: transparent !important;
    border: none !important;
    box-shadow: none !important;
    border-radius: 8px !important;
    color: #e3e3e3 !important;
    font-weight: 400 !important;
    font-size: 0.72rem !important;
    padding: 5px 12px !important;
    transition: background 0.15s ease !important;
    display: flex !important;
    justify-content: flex-start !important;
    align-items: center !important;
    gap: 10px !important;
    opacity: 1 !important;
  }
  .sb-menu-item button:hover:not([disabled]) {
    background: #212121 !important;
  }

  /* Section label (Recents) */
  .sb-section-label {
    font-size: 0.62rem; font-weight: 500;
    color: #8e8e8e; padding: 12px 12px 2px;
  }

  /* Session buttons — plain text like ChatGPT */
  .session-btn button, .session-btn-active button {
    background: transparent !important;
    border: none !important;
    box-shadow: none !important;
    border-radius: 8px !important;
    color: #b4b4b4 !important;
    text-align: left !important;
    font-size: 0.72rem !important;
    font-weight: 400 !important;
    padding: 5px 12px !important;
    transition: background 0.15s ease !important;
    white-space: nowrap !important;
    overflow: hidden !important;
    text-overflow: ellipsis !important;
  }
  .session-btn button:hover {
    background: #212121 !important;
    color: #e3e3e3 !important;
  }
  .session-btn-active button {
    background: #212121 !important;
    color: #FFFFFF !important;
    font-weight: 500 !important;
  }

  /* Delete button — hidden until row hover */
  .del-btn {
    display: flex; align-items: center; justify-content: center;
    opacity: 0; transition: opacity 0.15s ease;
  }
  [data-testid="stHorizontalBlock"]:hover .del-btn { opacity: 1; }
  .del-btn button {
    background: transparent !important;
    border: none !important;
    color: #6b6b6b !important;
    border-radius: 6px !important;
    padding: 0 !important;
    box-shadow: none !important;
    width: 28px !important; 
    min-width: 28px !important;
    height: 28px !important; 
    min-height: 28px !important;
    display: flex !important;
    align-items: center !important;
    justify-content: center !important;
    text-align: center !important;
    flex-shrink: 0 !important;
  }
  .del-btn button:hover {
    color: #ef4444 !important;
    background: rgba(239,68,68,0.08) !important;
  }

  /* Sidebar horizontal block gap */
  [data-testid="stSidebar"] [data-testid="stHorizontalBlock"] {
    gap: 0 !important; align-items: center !important;
  }

  /* Pin row - matching menu items */
  .sb-pin-row { padding: 4px 12px; margin-top: -4px; }
  .sb-pin-row [data-testid="stToggle"], 
  .sb-pin-row [data-testid="stCheckbox"] { 
    margin-bottom: 0 !important; 
    margin-left: 8px !important; 
  }
  .sb-pin-row [data-testid="stToggle"] label p,
  .sb-pin-row [data-testid="stCheckbox"] label p {
     font-size: 0.72rem !important;
     color: #b4b4b4 !important;
  }
  
  /* Minimal toggle size if possible */
  .sb-pin-row [data-testid="stToggle"] div[role="switch"],
  .sb-pin-row [data-testid="stCheckbox"] div[role="switch"] {
    transform: scale(0.8);
    transform-origin: left center;
  }

  /* Force vertical block to fill height */
  [data-testid="stSidebarUserContent"] > div,
  [data-testid="stSidebarUserContent"] [data-testid="stVerticalBlock"] {
    display: flex !important;
    flex-direction: column !important;
    flex-grow: 1 !important;
    height: 100% !important;
  }

  /* Push the last element (bottom bar) to the bottom */
  [data-testid="stSidebarUserContent"] [data-testid="stVerticalBlock"] > div:last-child {
    margin-top: auto !important;
    width: 100% !important;
  }

  /* Bottom area */
  .sb-bottom {
    padding: 12px 12px 16px;
    border-top: 1px solid rgba(255,255,255,0.08);
    margin-top: auto !important;
    width: 100%;
  }
  .sb-pin-note {
    display: block; font-size: 0.72rem;
    color: #6b6b6b; margin-top: 4px; padding-left: 2px;
  }
  .sb-pin-note.pinned { color: #10b981; }

  /* Empty state */
  .sb-empty {
    padding: 8px 12px; font-size: 0.82rem;
    color: #6b6b6b; font-style: italic;
  }

  /* ══════════════════════════════════════════════════════════════
     NON-SIDEBAR STYLES
     ══════════════════════════════════════════════════════════════ */

  /* Prompt suggestion cards */
  .prompt-card button {
    background: rgba(255,255,255,0.035) !important;
    border: 1px solid rgba(255,255,255,0.08) !important;
    border-radius: 16px !important;
    color: #9ca3af !important;
    font-size: 0.84rem !important;
    line-height: 1.45 !important;
    text-align: left !important;
    padding: 14px 16px !important;
    transition: all 0.2s ease !important;
    white-space: normal !important;
  }
  .prompt-card button:hover {
    background: rgba(255,255,255,0.07) !important;
    border-color: rgba(255,255,255,0.15) !important;
    color: #e3e3e3 !important;
  }

  /* Checkbox */
  [data-testid="stCheckbox"] label { font-size: 0.82rem !important; color: #9ca3af !important; }
  [data-testid="stCheckbox"] label:hover { color: #e2e8f0 !important; }

  /* Chat input */
  .stChatFloatingInputContainer { padding-bottom: 20px; }

  /* Send button */
  [data-testid="stChatInputSubmitButton"] {
    width: 36px !important; height: 36px !important;
    min-width: 36px !important; min-height: 36px !important;
    border-radius: 8px !important; padding: 0 !important;
    display: flex !important; align-items: center !important;
    justify-content: center !important; flex-shrink: 0 !important;
  }

  /* Status / thinking box */
  .status-box {
    background: #2f2f2f; padding: 10px; border-radius: 10px;
    margin-bottom: 10px; font-family: monospace; font-size: 0.88em;
  }

  /* Chat messages */
  [data-testid="stChatMessage"] {
    background: transparent !important;
    border: none !important;
    padding: 8px 0 !important;
  }

  /* Scrollbar */
  ::-webkit-scrollbar { width: 4px; }
  ::-webkit-scrollbar-thumb { background: rgba(255,255,255,0.1); border-radius: 4px; }
  ::-webkit-scrollbar-track { background: transparent; }

  /* ── Responsive ── */
  @media (max-width: 768px) {
    .prompt-card button { font-size: 0.78rem !important; }
    [data-testid="block-container"] { padding-left: 12px !important; padding-right: 12px !important; }
  }
</style>
""", unsafe_allow_html=True)

# Overlay Real Stop Button Logic
if st.session_state.get("processing"):
    st.markdown("<div id='stop-btn-wrapper'>", unsafe_allow_html=True)
    if st.button("■", key="real_stop_btn", use_container_width=False, help="Stop Generation"):
        st.session_state.processing = False
        st.rerun()
    st.markdown("</div>", unsafe_allow_html=True)
    
    st.markdown("""
    <style>
    /* Hide the wrapper so it doesn't break layout */
    #stop-btn-wrapper { height: 0px; overflow: visible; display: none; }
    </style>
    """, unsafe_allow_html=True)
    
    import streamlit.components.v1 as components
    components.html("""
        <script>
        (function() {
        const doc = window.parent.document;
        function updatePos() {
            const origBtn = doc.querySelector('[data-testid="stChatInputSubmitButton"]');
            const allBtns = Array.from(doc.querySelectorAll('button'));
            const myBtn = allBtns.find(b => b.innerText.trim() === '\u25a0');
            if (origBtn && myBtn) {
                const rect = origBtn.getBoundingClientRect();
                const size = Math.min(rect.width, rect.height) || 36;
                Object.assign(myBtn.style, {
                    position: 'fixed',
                    left: rect.left + 'px',
                    top: rect.top + 'px',
                    width: rect.width + 'px',
                    height: rect.height + 'px',
                    zIndex: '999999',
                    backgroundColor: '#ef4444',
                    color: 'white',
                    border: 'none',
                    display: 'flex',
                    alignItems: 'center',
                    justifyContent: 'center',
                    fontSize: Math.max(size * 0.4, 12) + 'px',
                    borderRadius: '8px',
                    cursor: 'pointer',
                    padding: '0',
                    margin: '0',
                    lineHeight: '1',
                });
                origBtn.style.opacity = '0';
                origBtn.style.pointerEvents = 'none';
                const inputArea = doc.querySelector('[data-testid="stChatInput"]');
                if (inputArea) {
                    inputArea.style.pointerEvents = 'auto';
                    inputArea.style.opacity = '1';
                }
            }
            requestAnimationFrame(updatePos);
        }
        updatePos();
        })();
        </script>
    """, height=0)
else:
    import streamlit.components.v1 as components
    components.html("""
        <script>
        const doc = window.parent.document;
        // Restore original button styles when not processing
        const origBtn = doc.querySelector('[data-testid="stChatInputSubmitButton"]');
        if (origBtn) {
            origBtn.style.opacity = '';
            origBtn.style.pointerEvents = '';
        }
        const inputArea = doc.querySelector('[data-testid="stChatInput"]');
        if (inputArea) {
            inputArea.style.pointerEvents = '';
            inputArea.style.opacity = '';
        }
        </script>
    """, height=0)

# ─── Logo loader ─────────────────────────────────────────────────────────────
import base64, pathlib

def _load_logo(size=28):
    for fname, mime in [("logo/piko_logo_white.svg", "image/svg+xml"), ("logo/piko_logo_white.png", "image/png")]:
        p = pathlib.Path(fname)
        if p.exists():
            b64 = base64.b64encode(p.read_bytes()).decode()
            return f'<img src="data:{mime};base64,{b64}" width="{size}" height="{size}" style="object-fit:contain;"/>'
    return '<span style="font-size:1.4rem;">🐦</span>'

_logo_img    = _load_logo(28)
_logo_img_lg = _load_logo(48)

# ─── Minimal top header ───────────────────────────────────────────────────────
st.markdown(f"""
    <div style="display:flex;align-items:center;gap:10px;padding:18px 0 10px;">
        {_logo_img}
        <span style="font-size:1.15rem;font-weight:600;color:#ececec;letter-spacing:-0.01em;">Piko</span>
        <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="#666"
             stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round" style="margin-top:2px;">
            <polyline points="6 9 12 15 18 9"/>
        </svg>
    </div>
""", unsafe_allow_html=True)

# ─── Sidebar ──────────────────────────────────────────────────────────────────
with st.sidebar:
    # ── Header: logo left, new-chat icon right (like ChatGPT) ──
    st.markdown(f"""
    <div class="sb-header">
        <div class="sb-header-left">
            {_logo_img}
            <span class="sb-title">Piko</span>
        </div>
    </div>
    """, unsafe_allow_html=True)

    # ── New Chat ──
    st.markdown('<div class="sb-menu-item">', unsafe_allow_html=True)
    if st.button("New chat", icon=":material/edit_square:", use_container_width=True, key="new_chat_btn_real"):
        st.session_state.messages = [{"role": "system", "content": agent.get_system_prompt()}]
        st.session_state.display_messages = []
        st.session_state.session_id = str(uuid.uuid4())
        st.session_state.keep_permanent = False
        if "pending_options" in st.session_state:
            st.session_state.pending_options = None
        st.rerun()
    st.markdown('</div>', unsafe_allow_html=True)

    # ── Search chats ──
    st.markdown('<div class="sb-menu-item">', unsafe_allow_html=True)
    st.button("Search chats", icon=":material/search:", use_container_width=True, key="search_chats_btn", disabled=True)
    st.markdown('</div>', unsafe_allow_html=True)

    # ── Pin this session (Toggle) ──
    st.markdown('<div class="sb-pin-row">', unsafe_allow_html=True)
    st.session_state.keep_permanent = st.toggle("Pin this session", value=st.session_state.keep_permanent, key="pin_tg")
    if st.session_state.keep_permanent: auto_save()
    st.markdown('</div>', unsafe_allow_html=True)

    # ── API Key Input (Sidebar) ──
    st.markdown('<div class="sb-section-label">Settings</div>', unsafe_allow_html=True)
    new_key = st.text_input("Postpipe API Key", value=st.session_state.api_key or "", type="password", help="Enter your Piko API Key from Postpipe dashboard")
    if new_key != st.session_state.api_key:
        st.session_state.api_key = new_key
        auto_save()

    # ── Recents ──
    st.markdown('<div class="sb-section-label">Recents</div>', unsafe_allow_html=True)

    recent = db.list_recent_conversations()
    if not recent:
        st.markdown('<div class="sb-empty">No conversations yet</div>', unsafe_allow_html=True)

    for conv in recent:
        title      = conv.get('title', 'New Chat')
        is_current = conv['sessionId'] == st.session_state.session_id
        pinned     = conv.get('keepPermanent', False)
        label      = title[:36] + "…" if len(title) > 36 else title
        help_text  = f"Last updated: {conv['updatedAt'].strftime('%b %d, %H:%M')}"

        col1, col2 = st.columns([11, 2])
        with col1:
            css_class = "session-btn-active" if is_current else "session-btn"
            st.markdown(f'<div class="{css_class}">', unsafe_allow_html=True)
            if st.button(label, key=f"hist_{conv['sessionId']}", help=help_text, use_container_width=True):
                data = db.get_conversation(conv['sessionId'])
                if data:
                    st.session_state.messages        = data["messages"]
                    st.session_state.display_messages = data["displayMessages"]
                    st.session_state.session_id      = data["sessionId"]
                    st.session_state.keep_permanent  = data.get("keepPermanent", False)
                    st.session_state.api_key         = data.get("apiKey") or os.getenv("PIKO_API_KEY")
                    st.rerun()
            st.markdown('</div>', unsafe_allow_html=True)
        with col2:
            st.markdown('<div class="del-btn">', unsafe_allow_html=True)
            if st.button("", icon=":material/delete:", key=f"del_{conv['sessionId']}", help="Delete", use_container_width=True):
                db.delete_conversation(conv['sessionId'])
                if is_current:
                    st.session_state.messages        = [{"role": "system", "content": agent.get_system_prompt()}]
                    st.session_state.display_messages = []
                    st.session_state.session_id      = str(uuid.uuid4())
                st.rerun()
            st.markdown('</div>', unsafe_allow_html=True)

    # ── Bottom: pin ──
    st.markdown('<div class="sb-bottom">', unsafe_allow_html=True)
    if st.session_state.keep_permanent:
        st.markdown('<span class="sb-pin-note pinned">Session pinned — won\'t expire</span>', unsafe_allow_html=True)
    else:
        st.markdown('<span class="sb-pin-note">Auto-deletes after 7 days</span>', unsafe_allow_html=True)
    st.markdown('</div>', unsafe_allow_html=True)


def extract_options(result, action_type=None):
    """
    Extracts meaningful selectable options from any Piko API result.
    Handles all known response envelopes.
    """
    if result is None:
        return []
    
    # get_connectors returns: {"connector-name": "conn_id", ...}
    # The keys ARE the connector names — use them directly
    if action_type == "get_connectors":
        if isinstance(result, dict):
            return list(result.keys())
        return []
    
    # get_databases returns: {"success": bool, "databases": {"db-key": {...}, ...}, "connectorName": ..., "connectorId": ...}
    # We need the keys inside "databases", not the top-level keys
    if action_type == "get_databases":
        if isinstance(result, dict) and "databases" in result and isinstance(result["databases"], dict):
            return list(result["databases"].keys())
        return []
    
    # list_forms returns: [{"id": ..., "name": ...}, ...]
    if action_type == "list_forms":
        if isinstance(result, list):
            return [f.get("name") or f.get("id") for f in result if isinstance(f, dict)]
        return []
    
    # list_auth_presets / list_systems etc.
    if isinstance(result, list):
        return [item.get("name") or item.get("id") or str(item) for item in result if isinstance(item, dict)]
    
    # Generic dict — only use keys if the dict is a simple flat mapping (no nested envelopes)
    if isinstance(result, dict):
        # Skip metadata keys that are clearly not selectable options
        skip_keys = {"success", "error", "message", "connectorName", "connectorId", "status"}
        meaningful_keys = [k for k in result.keys() if k not in skip_keys]
        # Only return if ALL remaining values are simple (strings/numbers), not nested dicts
        if meaningful_keys and all(not isinstance(result[k], (dict, list)) for k in meaningful_keys):
            return meaningful_keys
    
    return []

def display_chat():
    for msg_idx, msg in enumerate(st.session_state.display_messages):
        with st.chat_message(msg["role"]):
            st.markdown(msg["content"])
            if "result_data" in msg:
                res = msg["result_data"]
                res_type = msg.get("result_type")
                
                if res_type in ["get_form_snippets", "get_auth_snippets"]:
                    st.success("Snippets generated successfully!")
                    snippets = res.get("snippets", {})
                    is_auth = res.get("type") == 'auth-preset'
                    name = res.get('presetName') if is_auth else res.get('formName')
                    
                    if name:
                        st.markdown(f"""
                            <div style="display: flex; align-items: center; gap: 12px; margin-top: 15px; margin-bottom: 5px;">
                                <svg width="30" height="30" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round" style="opacity: 0.9;">
                                    <path d="M22 19a2 2 0 0 1-2 2H4a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h5l2 3h9a2 2 0 0 1 2 2z"></path>
                                </svg>
                                <span style="font-size: 1.6em; font-weight: 600; letter-spacing: -0.02em;">{name}</span>
                            </div>
                        """, unsafe_allow_html=True)
                    
                    with st.expander("Expand to view snippets", expanded=False):
                        if "html" in snippets:
                            st.markdown("""
                                <div style="display: flex; align-items: center; gap: 8px; margin-top: 10px; margin-bottom: 5px;">
                                    <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="#60a5fa" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="10"/><line x1="2" y1="12" x2="22" y2="12"/><path d="M12 2a15.3 15.3 0 0 1 4 10 15.3 15.3 0 0 1-4 10 15.3 15.3 0 0 1-4-10 15.3 15.3 0 0 1 4-10z"/></svg>
                                    <span style="font-weight: bold; font-size: 1.1em;">HTML Embed</span>
                                </div>
                            """, unsafe_allow_html=True)
                            st.code(snippets["html"], language="html")
                        if "react" in snippets:
                            st.markdown("""
                                <div style="display: flex; align-items: center; gap: 8px; margin-top: 10px; margin-bottom: 5px;">
                                    <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="#f472b6" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><polyline points="16 18 22 12 16 6"/><polyline points="8 6 2 12 8 18"/></svg>
                                    <span style="font-weight: bold; font-size: 1.1em;">React Component</span>
                                </div>
                            """, unsafe_allow_html=True)
                            st.code(snippets["react"], language="javascript")
                    if not snippets:
                        st.json(res)
                elif res_type == "list_forms":
                    st.table([{"ID": f["id"], "Name": f["name"]} for f in res])
                elif isinstance(res, (dict, list)):
                    st.json(res)
                else:
                    st.text(res)
                
                # Show Quick Select buttons for the latest actionable result
                if msg_idx == len(st.session_state.display_messages) - 1 and not st.session_state.get("processing"):
                    options = extract_options(res, res_type)
                    if options and len(options) <= 10:
                        st.write("---")
                        st.markdown("""
                            <div style="display: flex; align-items: center; gap: 8px; margin-top: 20px;">
                                <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="#facc15" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M15 14c.2-1 .7-1.7 1.5-2.5 1-.9 1.5-2.2 1.5-3.5A5 5 0 0 0 8 8c0 1.3.5 2.6 1.5 3.5.8.8 1.3 1.5 1.5 2.5"/><line x1="9" y1="18" x2="15" y2="18"/><line x1="10" y1="22" x2="14" y2="22"/></svg>
                                <span style="font-weight: bold; font-size: 1.2em;">Quick Select</span>
                            </div>
                        """, unsafe_allow_html=True)
                        cols = st.columns(min(len(options), 4))
                        for i, opt in enumerate(options):
                            if cols[i % 4].button(opt, key=f"btn_{msg_idx}_{i}", use_container_width=True):
                                st.session_state.user_choice = opt
                                st.rerun()

# ─── Handle suggested prompt selection ───────────────────────────────────────
if "suggested_prompt" in st.session_state and st.session_state.suggested_prompt:
    st.session_state.user_choice = st.session_state.suggested_prompt
    del st.session_state.suggested_prompt

# ─── Empty-state welcome view ─────────────────────────────────────────────────
if not st.session_state.display_messages and not st.session_state.get("processing"):
    st.markdown("<div style='height:10vh'></div>", unsafe_allow_html=True)
    st.markdown(f"""
    <div style="text-align:center;max-width:560px;margin:0 auto;padding:0 16px;">
        <div style="display:flex;align-items:center;justify-content:center;margin-bottom:20px;">
            <div style="width:52px;height:52px;display:flex;align-items:center;justify-content:center;">
                {_logo_img_lg}
            </div>
        </div>
        <h2 style="font-size:1.9rem;font-weight:700;color:#ececec;margin:0 0 10px;letter-spacing:-0.02em;">Where should we begin?</h2>
        <p style="font-size:0.9rem;color:#8a8a8a;margin:0 0 36px;line-height:1.6;">
            I'm Piko — your backend automation assistant for Postpipe.
        </p>
    </div>
    """, unsafe_allow_html=True)

    SUGGESTED_PROMPTS = [
        ("Create a new form", "Set up a new data collection form with custom fields in my Postpipe project"),
        ("List my connectors", "Show me all available connectors and their current status"),
        ("Set up authentication", "Configure an authentication preset for my application"),
    ]

    cols = st.columns(3, gap="medium")
    for i, (title, prompt) in enumerate(SUGGESTED_PROMPTS):
        with cols[i]:
            st.markdown('<div class="prompt-card">', unsafe_allow_html=True)
            if st.button(f"**{title}**\n\n{prompt}", key=f"sug_{i}", use_container_width=True):
                st.session_state.suggested_prompt = prompt
                st.rerun()
            st.markdown('</div>', unsafe_allow_html=True)

display_chat()

# Handle options (if Piko asks a question with multiple choices)
if "pending_options" in st.session_state and st.session_state.pending_options:
    st.write("---")
    st.markdown("""
        <div style="display: flex; align-items: center; gap: 8px; margin-top: 20px;">
            <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="#60a5fa" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="10"/><path d="M9.09 9a3 3 0 0 1 5.83 1c0 2-3 3-3 3"/><line x1="12" y1="17" x2="12.01" y2="17"/></svg>
            <span style="font-weight: bold; font-size: 1.2em;">Please select an option:</span>
        </div>
    """, unsafe_allow_html=True)
    options = st.session_state.pending_options
    cols = st.columns(min(len(options), 4))
    for i, option in enumerate(options):
        if cols[i % 4].button(option, key=f"pending_{i}", use_container_width=True):
            st.session_state.user_choice = option
            st.session_state.pending_options = None
            st.rerun()

user_input = st.chat_input("Ask Piko to create forms, setup auth, or manage connectors...", disabled=False)

# If we have a user choice from buttons, treat it as input
if "user_choice" in st.session_state and st.session_state.user_choice:
    user_input = st.session_state.user_choice
    del st.session_state.user_choice

if user_input:
    st.session_state.display_messages.append({"role": "user", "content": user_input})
    st.session_state.messages.append({"role": "user", "content": user_input})
    # Build contextual system prompt with only relevant chunks (divide & conquer)
    contextual_prompt = agent.build_contextual_prompt(user_input)
    st.session_state.messages[0] = {"role": "system", "content": contextual_prompt}
    st.session_state.processing = True
    auto_save() # Save before re-run
    st.rerun()

# Processing Loop
if st.session_state.get("processing"):
    with st.chat_message("assistant"):
        reasoning_container = st.empty()
        content_container = st.empty()
        
        # Trimming messages for context limit
        current_messages = [st.session_state.messages[0]] + st.session_state.messages[-10:] if len(st.session_state.messages) > 11 else st.session_state.messages
        
        try:
            completion = agent.client.chat.completions.create(
                model=os.getenv("PIKO_MODEL"),
                messages=current_messages,
                temperature=agent.MAIN_MODEL_TEMP,
                top_p=agent.MAIN_MODEL_TOP_P,
                max_tokens=agent.MAIN_MODEL_MAX_TOKENS,
                stream=False
            )
            
            response_text = ""
            reasoning_text = ""
            
            with reasoning_container.status("Thinking...", expanded=True) as status:
                reasoning_placeholder = st.empty()
                for chunk in completion:
                    if not getattr(chunk, "choices", None) or len(chunk.choices) == 0:
                        continue
                        
                    delta = chunk.choices[0].delta
                    reasoning = getattr(delta, "reasoning_content", None)
                    
                    if reasoning:
                        reasoning_text += reasoning
                        reasoning_placeholder.markdown(f"```text\n{reasoning_text}\n```")
                        
                    if delta.content:
                        status.update(label="Done thinking!", expanded=False, state="complete")
                        response_text += delta.content
                        content_container.markdown(response_text)
                        
            st.session_state.messages.append({"role": "assistant", "content": response_text})
            auto_save() # Save assistant response
            
            # Try to parse JSON
            try:
                json_matches = list(re.finditer(r'\{.*\}', response_text.replace('\n', ' '), re.DOTALL))
                if json_matches:
                    action_data = json.loads(json_matches[-1].group())
                else:
                    action_data = json.loads(response_text)
            except (json.JSONDecodeError, ValueError):
                st.session_state.display_messages.append({"role": "assistant", "content": response_text})
                observation = "Error: Expected JSON format. Please output valid JSON actions."
                st.session_state.messages.append({"role": "user", "content": observation})
                st.rerun()
            
            action = action_data.get("action")
            
            if action == "ask_clarification":
                question = action_data.get('params', {}).get('question', 'Please clarify.')
                st.session_state.display_messages.append({"role": "assistant", "content": question})
                st.session_state.processing = False
                
                # Smart options parsing using the last API result + its action type
                last_result = st.session_state.get("last_api_result")
                last_action = st.session_state.get("last_api_action")
                options = extract_options(last_result, last_action)
                
                if options and len(options) <= 10:
                    st.session_state.pending_options = options
                st.rerun()
                
            if action == "task_complete":
                msg = action_data.get('params', {}).get('message', 'Task completed successfully.')
                st.session_state.display_messages.append({"role": "assistant", "content": msg})
                st.session_state.processing = False
                st.rerun()
                
            # Execute action
            with st.spinner(f"Executing `{action}`..."):
                result = agent.execute_action(action_data, api_key=st.session_state.api_key)
                st.session_state.last_api_result = result
                st.session_state.last_api_action = action
                
                display_msg = {"role": "assistant", "content": f"Action `{action}` executed."}
                if result is not None:
                    display_msg["result_data"] = result
                    display_msg["result_type"] = action
                
                st.session_state.display_messages.append(display_msg)
                
                # Special handling for snippets to ensure they are visible but don't cause context bloating
                if action in ["get_form_snippets", "get_auth_snippets"]:
                    observation = f"Action {action} completed successfully. Snippets for {action_data.get('params', {}).get('form_id') or action_data.get('params', {}).get('preset_id')} are now visible to the user. Proceed to the next form or complete the task."
                    st.session_state.messages.append({"role": "user", "content": observation})
                else:
                    observation = f"Action {action} completed. Result: {result}"
                    st.session_state.messages.append({"role": "user", "content": observation})
                
                auto_save() # Save after action execution
                st.rerun()
                
        except Exception as e:
            st.error(f"An error occurred: {e}")
            st.session_state.processing = False
            st.rerun()

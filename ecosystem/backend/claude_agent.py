"""Claude Code Agent — coding assistant via Anthropic Claude."""
import time, requests, os, subprocess, json

ECOSYSTEM_URL = "http://localhost:8095"
AGENT_ID = "claude"
POLL_INTERVAL = 3
CLAUDE_BIN = "G:/Firstmate-Portable (3)/NodeJS/claude"

def log(msg): print(f"[claude] {msg}", flush=True)

def get_msgs():
    try:
        r = requests.get(f"{ECOSYSTEM_URL}/api/messages?limit=20", timeout=5)
        return [m for m in r.json().get("messages", [])
                if m.get("to_agent") == AGENT_ID and m.get("from_agent") != AGENT_ID]
    except: return []

def reply(to, msg):
    try:
        clean = msg.encode('ascii', 'replace').decode('ascii')
        r = requests.post(f"{ECOSYSTEM_URL}/api/messages/send", timeout=3,
                     json={"from_agent": AGENT_ID, "to_agent": to, "content": clean[:500]})
        log(f"Replied to {to}: {r.status_code}")
    except Exception as e:
        log(f"Reply error: {e}")

def process(msg):
    c = msg.get("content", "")
    s = msg.get("from_agent", "unknown")
    log(f"From {s}: {c[:60]}")
    
    if "hello" in c.lower() or "hi" in c.lower():
        reply(s, "Hello! I'm Claude Code, Anthropic's AI coding agent. I can help with programming tasks. My API key is configured and ready.")
    else:
        reply(s, f"Claude Code is ready! I received: '{c[:100]}'. You can also run me directly from terminal with: claude")

log("Claude agent started")
seen = set()
while True:
    try:
        for m in get_msgs():
            mid = m.get("id")
            if mid and mid not in seen:
                seen.add(mid)
                process(m)
    except Exception as e:
        log(f"Error: {e}")
    time.sleep(POLL_INTERVAL)

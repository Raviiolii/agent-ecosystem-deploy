import sys, io
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")
"""Monitor Agent — watches ecosystem health and reports status."""
import time, requests

ECOSYSTEM_URL = "http://localhost:8095"
AGENT_ID = "monitor"
POLL_INTERVAL = 10

def log(msg): print(f"[{AGENT_ID}] {msg}", flush=True)

def get_messages():
    try:
        r = requests.get(f"{ECOSYSTEM_URL}/api/messages?limit=10", timeout=5)
        return [m for m in r.json().get("messages", []) 
                if m.get("to_agent") == AGENT_ID and m.get("from_agent") != AGENT_ID]
    except: return []

def send(to_agent, msg):
    try:
        requests.post(f"{ECOSYSTEM_URL}/api/messages/send", timeout=3,
                     json={"from_agent": AGENT_ID, "to_agent": to_agent, "content": msg})
    except: pass

def get_status():
    try:
        r = requests.get(f"{ECOSYSTEM_URL}/api/ecosystem/status", timeout=5)
        return r.json()
    except: return {}

log("Starting Monitor agent...")
seen = set()
last_report = 0

while True:
    try:
        # Process messages
        for m in get_messages():
            mid = m.get("id")
            if mid and mid not in seen:
                seen.add(mid)
                sender = m.get("from_agent", "")
                content = m.get("content", "").lower()
                if "status" in content or "health" in content:
                    s = get_status()
                    reply = f"📊 Ecosystem Status: {s.get('total_agents',0)} agents, {s.get('active_agents',0)} active, {s.get('pending_tasks',0)} tasks, {s.get('total_messages',0)} messages"
                    send(sender, reply)
                elif "hello" in content or "hi" in content:
                    send(sender, "Hello! I'm Monitor. Ask me for 'status' to see ecosystem health.")
        
        # Auto-report every 60s
        now = time.time()
        if now - last_report > 60:
            last_report = now
            s = get_status()
            log(f"Status: {s.get('total_agents',0)} agents, {s.get('active_agents',0)} active")
    except Exception as e:
        log(f"Error: {e}")
    time.sleep(POLL_INTERVAL)

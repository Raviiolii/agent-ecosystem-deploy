import sys, io
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")
"""OpenClaw Agent — Multi-channel AI gateway agent."""
import time, requests, json, subprocess, os

ECOSYSTEM_URL = "http://localhost:8095"
AGENT_ID = "openclaw"
POLL_INTERVAL = 2
OC_PATH = "C:/agent kun/Firstmate-Portable (3)/NodeJS/node_modules/openclaw/openclaw.mjs"

def log(msg): print(f"[openclaw] {msg}", flush=True)

def get_msgs():
    try:
        r = requests.get(f"{ECOSYSTEM_URL}/api/messages?limit=20", timeout=5)
        return [m for m in r.json().get("messages", [])
                if m.get("to_agent") == AGENT_ID and m.get("from_agent") != AGENT_ID]
    except: return []

def reply(to, msg):
    try:
        requests.post(f"{ECOSYSTEM_URL}/api/messages/send", timeout=3,
                     json={"from_agent": AGENT_ID, "to_agent": to, "content": msg})
    except: pass

def process(msg):
    c = msg.get("content", "")
    s = msg.get("from_agent", "unknown")
    log(f"From {s}: {c[:80]}")
    
    if "hello" in c.lower() or "hi" in c.lower():
        reply(s, "Hello! I'm OpenClaw, a multi-channel AI gateway agent. I can route messages between different AI services.")
    else:
        reply(s, f"OpenClaw received: '{c[:100]}'. I'm an AI gateway — ask me to connect to different AI services!")

log("OpenClaw agent started")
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

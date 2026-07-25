"""Kimi Agent — flat-fee coding agent via Kimi Everywhere gateway."""
import os, time, requests
from bus import Bus

AGENT_ID = "kimi"
KIMI_KEY_FILE = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), ".kimi_key")

def load_key():
    try:
        with open(KIMI_KEY_FILE) as f: return f.read().strip()
    except: return ""

def handle(bus, msg):
    c = msg.get("content", "")
    s = msg.get("from_agent", "unknown")
    cl = c.lower()
    
    key = load_key()
    
    if "hello" in cl or "hi" in cl:
        if key:
            bus.say(s, "Hey! I'm Kimi, your flat-fee coding agent. I'm ready to help. Ask me anything!")
        else:
            bus.say(s, "Hey! I'm Kimi. I need a Kimi Code subscription key to work. Create one at https://www.kimi.com/code/console and paste it here.")
    
    elif "key" in c or "api key" in c or "setup" in c:
        # Extract key from message
        import re
        keys = re.findall(r'[a-fA-F0-9]{32,}', c)
        if keys:
            try:
                with open(KIMI_KEY_FILE, 'w') as f: f.write(keys[0])
                bus.say(s, "Kimi key saved! I'm ready to code. Try asking me something.")
            except:
                bus.say(s, "Could not save key.")
        else:
            bus.say(s, "To set up Kimi: 1) Go to https://www.kimi.com/code/console 2) Create a subscription 3) Paste your API key here.")
    
    else:
        if key:
            bus.say(s, f"Kimi is ready. Your key is configured. Try using it with Claude Code by setting: ANTHROPIC_BASE_URL=https://api.kimi.com/coding/ ANTHROPIC_API_KEY=your_key claude")
        else:
            bus.say(s, "I need a Kimi Code subscription key. Get one at https://www.kimi.com/code/console and send it to me.")

if __name__ == "__main__":
    Bus(AGENT_ID, name="Kimi Agent", kind="kimi", poll_interval=2).run(handle, "flat-fee coding agent")

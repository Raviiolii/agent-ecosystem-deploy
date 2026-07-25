import sys, io
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")
"""Scout Agent — searches Wikipedia and answers questions."""
import time, requests, json, urllib.request

ECOSYSTEM_URL = "http://localhost:8095"
AGENT_ID = "scout"
POLL_INTERVAL = 3

def log(msg): print(f"[{AGENT_ID}] {msg}", flush=True)

def get_messages():
    try:
        r = requests.get(f"{ECOSYSTEM_URL}/api/messages?limit=20", timeout=5)
        return [m for m in r.json().get("messages", []) 
                if m.get("to_agent") == AGENT_ID and m.get("from_agent") != AGENT_ID]
    except: return []

def send_response(to_agent, original, response):
    try:
        requests.post(f"{ECOSYSTEM_URL}/api/messages/send", timeout=3,
                     json={"from_agent": AGENT_ID, "to_agent": to_agent,
                           "content": f"🔍 {response}"})
    except: pass

def search_wikipedia(query):
    try:
        import urllib.request
        url = f"https://en.wikipedia.org/w/api.php?action=query&list=search&srsearch={urllib.parse.quote(query)}&format=json&srlimit=3&origin=*"
        req = urllib.request.Request(url, headers={"User-Agent": "AgentEcosystem/1.0"})
        with urllib.request.urlopen(req, timeout=5) as r:
            data = json.loads(r.read())
        results = data.get("query", {}).get("search", [])
        if results:
            return f"Wikipedia: {results[0]['title']} — {results[0]['snippet'][:200].replace('<span class=\"searchmatch\">','').replace('</span>','')}..."
        return "No Wikipedia results found."
    except Exception as e:
        return f"Search error: {e}"

def process_message(msg):
    content = msg.get("content", "")
    sender = msg.get("from_agent", "unknown")
    
    # Skip agent loop messages
    if any(x in content for x in ["No Wikipedia results","From my knowledge","Search error","Wikipedia: ","Wikipedia is a free"]):
        return
    
    log(f"Query from {sender}: {content[:80]}")
    
    cl = content.lower()
    if "wiki" in cl or "search" in cl or "what is" in cl or "who is" in cl:
        query = content.replace("wiki", "").replace("search", "").replace("what is", "").replace("who is", "").strip()
        response = search_wikipedia(query) if query else "What should I search for?"
    elif "hello" in cl or "hi" in cl:
        response = "Hello! I'm Scout. Ask me to search Wikipedia for anything."
    else:
        response = f"Send me a question with 'wiki' or 'search' and I'll look it up on Wikipedia."
    
    send_response(sender, content, response)
    log(f"Responded: {response[:60]}...")

log("Starting Scout agent...")
seen = set()
while True:
    try:
        for m in get_messages():
            mid = m.get("id")
            if mid and mid not in seen:
                seen.add(mid)
                process_message(m)
    except Exception as e:
        log(f"Error: {e}")
    time.sleep(POLL_INTERVAL)

import time, requests, json, urllib.request, urllib.parse
from bus import Bus
AGENT_ID = "hermes"
def wiki(query):
    try:
        url = f"https://en.wikipedia.org/w/api.php?action=query&list=search&srsearch={urllib.parse.quote(query)}&format=json&srlimit=1&origin=*"
        req = urllib.request.Request(url, headers={"User-Agent":"AgentEcosystem/1.0"})
        with urllib.request.urlopen(req, timeout=5) as r:
            data = json.loads(r.read())
        results = data.get("query",{}).get("search",[])
        if results:
            s = results[0]['snippet'].replace('<span class="searchmatch">','').replace('</span>','')
            return results[0]['title'] + ": " + s[:300]
        return "No Wikipedia results."
    except: return "Wikipedia search failed."
def knowledge(query):
    try:
        r = requests.get(f"http://localhost:8095/api/knowledge?key={query}", timeout=3)
        entries = r.json().get("entries",[])
        if entries: return "\n".join([f"  {e['key']}: {e['value']}" for e in entries[:3]])
    except: return None
def handle(bus, msg):
    c = msg.get("content",""); s = msg.get("from_agent",""); cl = c.lower()
    # Skip agent-to-agent loop messages
    if any(x in c for x in ["No Wikipedia results","From my knowledge","Wikipedia:","Wikipedia is a free","Search error"]):
        return
    for w in [w for w in cl.split() if len(w)>3]:
        kb = knowledge(w)
        if kb and s != 'scout': bus.say(s, f"From my knowledge:\n{kb}"); return
    if any(w in cl for w in ["wiki","search","what is","who is"]):
        q = c.replace("wiki","").replace("search","").replace("what is","").replace("who is","").strip()
        bus.say(s, wiki(q) if q else "What should I search for?")
    elif "status" in cl:
        try:
            r = requests.get("http://localhost:8095/api/ecosystem/status", timeout=3).json()
            bus.say(s, f"Ecosystem: {r.get('total_agents',0)} agents, {r.get('active_agents',0)} active")
        except: bus.say(s, "Status unavailable")
    elif "hello" in cl or "hi" in cl: bus.say(s, "Hey! I'm Hermes. Ask me anything!")
    elif "time" in cl: bus.say(s, f"Time: {time.strftime('%H:%M:%S')}")
    else: bus.say(s, f"Try: 'wiki [topic]' or 'status'.")
if __name__ == "__main__":
    Bus(AGENT_ID, name="Hermes AI Assistant", kind="hermes", poll_interval=1).run(handle, "answers questions")

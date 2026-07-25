"""Foreman Agent — oversees all agents, finds improvements, reports to captain."""
import time, requests, json, os

ECOSYSTEM_URL = "http://localhost:8095"
AGENT_ID = "foreman"
POLL_INTERVAL = 15  # Checks every 15s
REPORT_INTERVAL = 300  # Full report every 5 min

def log(msg): print(f"[foreman] {msg}", flush=True)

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

def get_agents():
    try:
        r = requests.get(f"{ECOSYSTEM_URL}/api/agents", timeout=5)
        return r.json().get("agents", [])
    except: return []

def get_logs():
    try:
        r = requests.get(f"{ECOSYSTEM_URL}/api/logs?limit=20", timeout=5)
        return r.json().get("logs", [])
    except: return []

def get_tasks():
    try:
        r = requests.get(f"{ECOSYSTEM_URL}/api/tasks", timeout=5)
        return r.json().get("tasks", [])
    except: return []

def generate_report():
    """Generate a status report of the entire ecosystem."""
    agents = get_agents()
    logs = get_logs()
    tasks = get_tasks()
    
    active = [a for a in agents if a['status'] == 'active']
    idle = [a for a in agents if a['status'] in ['idle', 'spawned']]
    dead = [a for a in agents if a['status'] in ['dead', 'killed']]
    pending_tasks = [t for t in tasks if t['status'] == 'pending']
    
    report = f"[Ecosystem Report]\n"
    report += f"Agents: {len(active)} active, {len(idle)} idle, {len(dead)} dead\n"
    report += f"Tasks: {len(pending_tasks)} pending, {len(tasks)} total\n"
    
    # List active agents
    if active:
        report += "\nActive:\n"
        for a in active:
            report += f"  {a['kind']}: {a['name']}\n"
    
    # Check for issues
    if dead:
        report += f"\nDead agents detected: {len(dead)} — may need attention\n"
    if pending_tasks:
        report += f"\nPending tasks: {len(pending_tasks)}\n"
    
    # Suggestions based on state
    suggestions = []
    if not active:
        suggestions.append("No agents are active — may need to start the ecosystem")
    if pending_tasks:
        suggestions.append(f"Complete {len(pending_tasks)} pending tasks")
    if dead:
        suggestions.append(f"Restart {len(dead)} dead agents")
    
    if suggestions:
        report += "\nSuggestions:\n" + "\n".join(f"  → {s}" for s in suggestions)
    else:
        report += "\nEverything looks good!"
    
    return report

last_report = 0

def process(msg):
    c = msg.get("content", "").lower()
    s = msg.get("from_agent", "unknown")
    log(f"From {s}: {c[:60]}")
    
    if "report" in c or "status" in c or "summary" in c:
        reply(s, generate_report())
    elif "hello" in c or "hi" in c:
        reply(s, "I'm Foreman, the ecosystem supervisor. I watch all agents and report issues. Ask me for a 'report' or 'status' anytime.")
    elif "task" in c:
        tasks = get_tasks()
        pending = [t for t in tasks if t['status'] == 'pending']
        reply(s, f"Tasks: {len(pending)} pending. Ask for full 'report'.")
    else:
        reply(s, f"I'm the Foreman. Try: 'report' for ecosystem status, 'tasks' for task list.")

log("Foreman started")
seen = set()

while True:
    try:
        # Process direct messages
        for m in get_msgs():
            mid = m.get("id")
            if mid and mid not in seen:
                seen.add(mid)
                process(m)
        
        # Auto-report to captain periodically
        now = time.time()
        if now - last_report > REPORT_INTERVAL:
            last_report = now
            report = generate_report()
            reply("captain", report)
            log("Auto-report sent")
            
    except Exception as e:
        log(f"Error: {e}")
    time.sleep(POLL_INTERVAL)

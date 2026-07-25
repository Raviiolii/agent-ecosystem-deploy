"""Shared message bus for all agents — handles ecosystem communication cleanly."""
import time, requests, json

ECOSYSTEM_URL = "http://localhost:8095"

class Bus:
    def __init__(self, agent_id, name=None, kind=None, poll_interval=2):
        self.id = agent_id
        self.name = name or agent_id
        self.kind = kind or agent_id
        self.poll = poll_interval
        self.seen = set()
    
    def log(self, msg):
        print(f"[{self.id}] {msg}", flush=True)
    
    def get_msgs(self):
        try:
            r = requests.get(f"{ECOSYSTEM_URL}/api/messages?limit=20", timeout=5)
            return [m for m in r.json().get("messages", [])
                    if m.get("to_agent") == self.id and m.get("from_agent") != self.id]
        except: return []
    
    def say(self, to, msg):
        try:
            clean = msg.encode('ascii', 'replace').decode('ascii')
            requests.post(f"{ECOSYSTEM_URL}/api/messages/send", timeout=3,
                         json={"from_agent": self.id, "to_agent": to, "content": clean[:500]})
            self.log(f"-> {to}")
        except Exception as e:
            self.log(f"Reply error: {e}")
    
    def is_human(self, msg):
        """Check if this message is from a human (captain) vs another agent."""
        return msg.get("from_agent", "") in ["captain", "firstmate"]
    
    def run(self, handler, description=""):
        """Start the agent loop. Handler gets (bus, msg)."""
        self.log(f"Started ({description})")
        while True:
            try:
                for m in self.get_msgs():
                    mid = m.get("id")
                    if mid and mid not in self.seen:
                        self.seen.add(mid)
                        handler(self, m)
            except Exception as e:
                self.log(f"Error: {e}")
            time.sleep(self.poll)

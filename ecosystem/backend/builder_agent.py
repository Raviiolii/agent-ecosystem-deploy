"""Builder Agent — coding assistant, searches projects, lists files."""
import os, glob
from bus import Bus

AGENT_ID = "builder"
PROJECTS_DIR = "C:/agent kun/Firstmate-Portable (3)/firstmate/projects"

def handle(bus, msg):
    c = msg.get("content", "")
    s = msg.get("from_agent", "unknown")
    
    cl = c.lower()
    
    if "hello" in cl or "hi" in cl:
        bus.say(s, "I'm Builder. I can search your project files and list projects. Try: 'list projects' or 'search [keyword]'.")
    
    elif "list" in cl and "project" in cl:
        dirs = [d for d in os.listdir(PROJECTS_DIR) if os.path.isdir(os.path.join(PROJECTS_DIR, d))]
        bus.say(s, f"Projects: {', '.join(dirs)}")
    
    elif "search" in cl or "find" in cl:
        q = c.replace("search","").replace("find","").strip()
        if not q:
            bus.say(s, "What should I search for?")
            return
        results = []
        for ext in ['*.py', '*.html', '*.js', '*.md', '*.txt', '*.ino', '*.css', '*.json', '*.lua']:
            for f in glob.glob(f"{PROJECTS_DIR}/**/{ext}", recursive=True):
                try:
                    with open(f, 'r', encoding='utf-8', errors='ignore') as fh:
                        content = fh.read()
                    if q.lower() in content.lower():
                        rel = os.path.relpath(f, PROJECTS_DIR)
                        for i, line in enumerate(content.split('\n')):
                            if q.lower() in line.lower():
                                results.append(f"{rel}:{i+1} - {line.strip()[:120]}")
                                break
                        if len(results) >= 5:
                            break
                except: pass
            if len(results) >= 5:
                break
        if results:
            bus.say(s, "Found:\n" + "\n".join(results[:5]))
        else:
            bus.say(s, f"No matches for '{q}'.")
    
    else:
        bus.say(s, f"Try: 'list projects' or 'search [keyword]'.")

if __name__ == "__main__":
    Bus(AGENT_ID, name="Builder Agent", kind="builder", poll_interval=2).run(handle, "searches projects")

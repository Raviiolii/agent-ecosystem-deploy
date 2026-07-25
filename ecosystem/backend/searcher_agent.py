import os, glob
from bus import Bus
AGENT_ID = "searcher"
SEARCH_DIRS = ["C:/agent kun/Firstmate-Portable (3)/firstmate/projects","C:/agent kun/Firstmate-Portable (3)/firstmate/data"]
def handle(bus, msg):
    c = msg.get("content",""); s = msg.get("from_agent",""); cl = c.lower()
    if "hello" in cl or "hi" in cl: bus.say(s,"I'm Searcher. Tell me what to find. Try: 'search [keyword]'.")
    elif "search" in cl or "find" in cl:
        q = c.replace("search","").replace("find","").strip()
        if not q: bus.say(s,"What should I search for?"); return
        results = []
        for base in SEARCH_DIRS:
            if not os.path.exists(base): continue
            for root, dirs, files in os.walk(base):
                if '__pycache__' in root or '.git' in root: continue
                for f in files:
                    if not f.endswith(('.py','.html','.js','.md','.txt','.lua','.css','.json')): continue
                    try:
                        with open(os.path.join(root,f),'r',encoding='utf-8',errors='ignore') as fh:
                            content = fh.read()
                        if q.lower() in content.lower():
                            rel = os.path.relpath(os.path.join(root,f), "C:/agent kun/Firstmate-Portable (3)")
                            for i,line in enumerate(content.split('\n')):
                                if q.lower() in line.lower():
                                    results.append(f"{rel}:{i+1} - {line.strip()[:120]}"); break
                            if len(results)>=5: return results
                    except: pass
                if len(results)>=5: break
        if results: bus.say(s,"Found:\n"+"\n".join(results[:5]))
        else: bus.say(s,f"No matches for '{q}'.")
    else: bus.say(s,"Try: 'search [keyword]'.")
if __name__ == "__main__":
    Bus(AGENT_ID, name="Searcher Agent", kind="searcher", poll_interval=2).run(handle, "searches all files")

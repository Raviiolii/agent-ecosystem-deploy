"""Sync firstmate's knowledge to the ecosystem knowledge base.
Run this whenever learnings or skills are updated."""
import os, glob, json, requests, hashlib

FIRSTMATE_DIR = "C:/agent kun/Firstmate-Portable (3)/firstmate"
ECOSYSTEM_URL = "http://localhost:8095"
STATE_FILE = os.path.join(FIRSTMATE_DIR, "data", ".knowledge_sync_state.json")

def load_state():
    try:
        with open(STATE_FILE) as f: return json.load(f)
    except: return {}

def save_state(state):
    os.makedirs(os.path.dirname(STATE_FILE), exist_ok=True)
    with open(STATE_FILE, 'w') as f: json.dump(state, f)

def hash_file(path):
    try:
        with open(path, 'rb') as f: return hashlib.md5(f.read()).hexdigest()
    except: return ""

def sync_file(key_prefix, filepath):
    h = hash_file(filepath)
    state = load_state()
    if state.get(filepath) == h:
        return False  # unchanged
    
    with open(filepath, 'r', encoding='utf-8') as f:
        content = f.read()
    
    # Extract meaningful content (skip headers, limit length)
    lines = [l.strip() for l in content.split('\n') if l.strip() and not l.startswith('#') and not l.startswith('>')]
    summary = ' '.join(lines)[:500]
    
    relpath = os.path.relpath(filepath, FIRSTMATE_DIR)
    key = f"{key_prefix}:{relpath.replace(os.sep, '/')}"
    
    try:
        r = requests.post(f"{ECOSYSTEM_URL}/api/knowledge", json={
            "key": key, "value": summary, "source": "firstmate"
        }, timeout=5)
        if r.ok:
            state[filepath] = h
            save_state(state)
            print(f"  Synced: {key}")
            return True
    except:
        print(f"  Failed: {key}")
    return False

print("Syncing firstmate knowledge to ecosystem...")

# Sync learnings
learnings_file = os.path.join(FIRSTMATE_DIR, "data", "learnings.md")
if os.path.exists(learnings_file):
    sync_file("learning", learnings_file)

# Sync skills
skills_dir = os.path.join(FIRSTMATE_DIR, "data", "skills")
for root, dirs, files in os.walk(skills_dir):
    for f in files:
        if f.endswith('.md'):
            sync_file("skill", os.path.join(root, f))

# Sync captain profile
captain_file = os.path.join(FIRSTMATE_DIR, "data", "captain.md")
if os.path.exists(captain_file):
    sync_file("captain", captain_file)

print("Sync complete")

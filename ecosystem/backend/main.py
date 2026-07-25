"""Agent Ecosystem — central hub for managing AI agents."""
import os, json, subprocess, sqlite3, time
from datetime import datetime
from fastapi import FastAPI, HTTPException
from fastapi.responses import HTMLResponse
from pydantic import BaseModel
from typing import Optional

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DB_PATH = os.path.join(BASE_DIR, "data", "ecosystem.db")
os.makedirs(os.path.join(BASE_DIR, "data"), exist_ok=True)

STATIC_DIR = os.path.join(BASE_DIR, "static")

app = FastAPI(title="Agent Ecosystem")

# ─── Database ────────────────────────────────────────────────────────
def get_db():
    conn = sqlite3.connect(DB_PATH, timeout=5)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    return conn

def init_db():
    conn = get_db()
    conn.executescript("""
        CREATE TABLE IF NOT EXISTS agents (
            id TEXT PRIMARY KEY,
            name TEXT NOT NULL,
            kind TEXT NOT NULL DEFAULT 'pi',
            status TEXT DEFAULT 'idle',
            tab_id TEXT DEFAULT '',
            pane_id TEXT DEFAULT '',
            created_at TEXT DEFAULT (datetime('now','localtime')),
            last_seen TEXT DEFAULT (datetime('now','localtime'))
        );
        CREATE TABLE IF NOT EXISTS messages (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            from_agent TEXT NOT NULL,
            to_agent TEXT,
            content TEXT NOT NULL,
            channel TEXT DEFAULT 'broadcast',
            created_at TEXT DEFAULT (datetime('now','localtime')),
            read INTEGER DEFAULT 0
        );
        CREATE TABLE IF NOT EXISTS tasks (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT NOT NULL,
            description TEXT DEFAULT '',
            assigned_to TEXT,
            status TEXT DEFAULT 'pending',
            priority INTEGER DEFAULT 0,
            created_at TEXT DEFAULT (datetime('now','localtime')),
            completed_at TEXT
        );
        CREATE TABLE IF NOT EXISTS knowledge (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            key TEXT UNIQUE NOT NULL,
            value TEXT NOT NULL,
            source TEXT DEFAULT 'manual',
            created_at TEXT DEFAULT (datetime('now','localtime')),
            updated_at TEXT DEFAULT (datetime('now','localtime'))
        );
        CREATE TABLE IF NOT EXISTS agent_logs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            agent_id TEXT NOT NULL,
            event TEXT NOT NULL,
            details TEXT DEFAULT '',
            created_at TEXT DEFAULT (datetime('now','localtime'))
        );
    """)
    conn.commit()
    conn.close()

init_db()

# ─── Models ──────────────────────────────────────────────────────────
class AgentSpawn(BaseModel):
    kind: str = "pi"
    name: Optional[str] = None
    cwd: Optional[str] = None

class MessageSend(BaseModel):
    from_agent: str
    to_agent: Optional[str] = None
    content: str
    channel: str = "broadcast"

class TaskCreate(BaseModel):
    title: str
    description: str = ""
    assigned_to: Optional[str] = None
    priority: int = 0

class KnowledgeEntry(BaseModel):
    key: str
    value: str
    source: str = "manual"

# ─── Agent Management ───────────────────────────────────────────────
def log_event(agent_id, event, details=""):
    conn = get_db()
    conn.execute("INSERT INTO agent_logs (agent_id, event, details) VALUES (?, ?, ?)",
                 (agent_id, event, details))
    conn.commit()
    conn.close()

@app.get("/api/agents")
def list_agents():
    conn = get_db()
    rows = conn.execute("SELECT * FROM agents ORDER BY created_at DESC").fetchall()
    
    # Also detect agents from message bus
    msg_agents = conn.execute("SELECT from_agent, MAX(id) as max_id FROM messages WHERE from_agent NOT LIKE 'captain%' GROUP BY from_agent ORDER BY max_id DESC").fetchall()
    for r in msg_agents:
        aid = r[0]
        existing = conn.execute("SELECT id FROM agents WHERE id = ?", (aid,)).fetchone()
        if not existing:
            kind = aid.split('_')[0] if '_' in aid else 'ai'
            conn.execute("INSERT INTO agents (id, name, kind, status) VALUES (?, ?, ?, 'active')",
                        (aid, aid, kind))
    conn.commit()
    rows = conn.execute("SELECT * FROM agents ORDER BY created_at DESC").fetchall()
    conn.close()
    
    herdr_agents = []
    try:
        r = subprocess.run(["herdr", "agent", "list"], capture_output=True, text=True, timeout=5,
                          env={**os.environ, "HERDR_ENV": ""})
        herdr_agents = json.loads(r.stdout).get("result", {}).get("agents", [])
    except: pass
    
    result = []
    for row in rows:
        ha = next((a for a in herdr_agents if a.get("pane_id") == row["pane_id"]), None)
        status = ha["agent_status"] if ha else row["status"]
        result.append({
            "id": row["id"], "name": row["name"], "kind": row["kind"],
            "status": status, "pane_id": row["pane_id"],
            "created_at": row["created_at"], "last_seen": row["last_seen"],
        })
    return {"agents": result}

@app.post("/api/agents/spawn")
def spawn_agent(data: AgentSpawn):
    conn = get_db()
    aid = f"agent_{int(time.time())}"
    name = data.name or f"{data.kind}_{int(time.time())}"
    cwd = data.cwd or BASE_DIR
    pane_id = ""
    tab_id = ""

    try:
        r = subprocess.run(["herdr", "tab", "create", "--label", name, "--cwd", cwd],
                          capture_output=True, text=True, timeout=10,
                          env={**os.environ, "HERDR_ENV": ""})
        out = json.loads(r.stdout)
        tab_id = out.get("result", {}).get("tab", {}).get("tab_id", "")
        pane_id = out.get("result", {}).get("root_pane", {}).get("pane_id", "")
        
        if pane_id:
            subprocess.run(["herdr", "agent", "start", name, "--kind", data.kind, "--pane", pane_id],
                          capture_output=True, timeout=15,
                          env={**os.environ, "HERDR_ENV": ""})
        conn.execute("INSERT INTO agents (id, name, kind, status, tab_id, pane_id) VALUES (?, ?, ?, 'spawned', ?, ?)",
                    (aid, name, data.kind, tab_id, pane_id))
        conn.commit()
        log_event(aid, "spawned", f"Agent {name} ({data.kind}) spawned")
    except Exception as e:
        conn.close()
        raise HTTPException(status_code=500, detail=str(e))
    conn.close()
    return {"ok": True, "id": aid, "name": name}

@app.post("/api/agents/{aid}/kill")
def kill_agent(aid: str):
    conn = get_db()
    row = conn.execute("SELECT * FROM agents WHERE id = ?", (aid,)).fetchone()
    if not row: raise HTTPException(status_code=404)
    try:
        if row["pane_id"]:
            subprocess.run(["herdr", "pane", "close", row["pane_id"]], capture_output=True, timeout=5,
                          env={**os.environ, "HERDR_ENV": ""})
    except: pass
    conn.execute("UPDATE agents SET status = 'killed' WHERE id = ?", (aid,))
    conn.commit()
    log_event(aid, "killed", "Agent terminated")
    conn.close()
    return {"ok": True}

# ─── Agent Communication ────────────────────────────────────────────
@app.get("/api/messages")
def get_messages(limit: int = 50, agent: str = ""):
    conn = get_db()
    if agent:
        rows = conn.execute("SELECT * FROM messages WHERE from_agent = ? OR to_agent = ? OR to_agent IS NULL ORDER BY id DESC LIMIT ?",
                          (agent, agent, limit)).fetchall()
    else:
        rows = conn.execute("SELECT * FROM messages ORDER BY id DESC LIMIT ?", (limit,)).fetchall()
    conn.close()
    return {"messages": [dict(r) for r in reversed(rows)]}

@app.post("/api/messages/send")
def send_message(data: MessageSend):
    conn = get_db()
    conn.execute("INSERT INTO messages (from_agent, to_agent, content, channel) VALUES (?, ?, ?, ?)",
                (data.from_agent, data.to_agent, data.content, data.channel))
    conn.commit()
    log_event(data.from_agent, "message", f"→ {data.to_agent or 'all'}: {data.content[:50]}")
    conn.close()
    return {"ok": True}

# ─── Task Management ────────────────────────────────────────────────
@app.get("/api/tasks")
def list_tasks(status: str = ""):
    conn = get_db()
    if status:
        rows = conn.execute("SELECT * FROM tasks WHERE status = ? ORDER BY priority DESC, created_at DESC", (status,)).fetchall()
    else:
        rows = conn.execute("SELECT * FROM tasks ORDER BY priority DESC, created_at DESC").fetchall()
    conn.close()
    return {"tasks": [dict(r) for r in rows]}

@app.post("/api/tasks")
def create_task(data: TaskCreate):
    conn = get_db()
    cur = conn.execute("INSERT INTO tasks (title, description, assigned_to, priority) VALUES (?, ?, ?, ?)",
                      (data.title, data.description, data.assigned_to, data.priority))
    conn.commit()
    log_event("system", "task_created", f"Task: {data.title}")
    conn.close()
    return {"ok": True, "id": cur.lastrowid}

@app.post("/api/tasks/{tid}/status")
def update_task_status(tid: int, data: dict):
    status = data.get("status", "")
    conn = get_db()
    if status == "completed":
        conn.execute("UPDATE tasks SET status = ?, completed_at = datetime('now','localtime') WHERE id = ?", (status, tid))
    else:
        conn.execute("UPDATE tasks SET status = ? WHERE id = ?", (status, tid))
    conn.commit()
    conn.close()
    return {"ok": True}

# ─── Knowledge Base ─────────────────────────────────────────────────
@app.get("/api/knowledge")
def get_knowledge(key: str = ""):
    conn = get_db()
    if key:
        row = conn.execute("SELECT * FROM knowledge WHERE key LIKE ?", (f"%{key}%",)).fetchall()
    else:
        row = conn.execute("SELECT * FROM knowledge ORDER BY key").fetchall()
    conn.close()
    return {"entries": [dict(r) for r in row]}

@app.post("/api/knowledge")
def add_knowledge(data: KnowledgeEntry):
    conn = get_db()
    try:
        conn.execute("INSERT OR REPLACE INTO knowledge (key, value, source, updated_at) VALUES (?, ?, ?, datetime('now','localtime'))",
                    (data.key, data.value, data.source))
        conn.commit()
    except: pass
    log_event("system", "knowledge_added", f"{data.key}")
    conn.close()
    return {"ok": True}

@app.delete("/api/knowledge/{kid}")
def delete_knowledge(kid: int):
    conn = get_db()
    conn.execute("DELETE FROM knowledge WHERE id = ?", (kid,))
    conn.commit()
    conn.close()
    return {"ok": True}

# ─── Agent Logs ─────────────────────────────────────────────────────
@app.get("/api/logs")
def get_logs(agent_id: str = "", limit: int = 50):
    conn = get_db()
    if agent_id:
        rows = conn.execute("SELECT * FROM agent_logs WHERE agent_id = ? ORDER BY id DESC LIMIT ?", (agent_id, limit)).fetchall()
    else:
        rows = conn.execute("SELECT * FROM agent_logs ORDER BY id DESC LIMIT ?", (limit,)).fetchall()
    conn.close()
    return {"logs": [dict(r) for r in reversed(rows)]}

# ─── Herdr Agent Sync ───────────────────────────────────────────────
@app.post("/api/agents/sync")
def sync_herdr_agents():
    """Sync herdr agents into our database."""
    try:
        r = subprocess.run(["herdr", "agent", "list"], capture_output=True, text=True, timeout=5,
                          env={**os.environ, "HERDR_ENV": ""})
        herdr_agents = json.loads(r.stdout).get("result", {}).get("agents", [])
        conn = get_db()
        for ha in herdr_agents:
            existing = conn.execute("SELECT * FROM agents WHERE pane_id = ?", (ha["pane_id"],)).fetchone()
            if existing:
                conn.execute("UPDATE agents SET status = ?, last_seen = datetime('now','localtime') WHERE pane_id = ?",
                           (ha["agent_status"], ha["pane_id"]))
            else:
                conn.execute("INSERT INTO agents (id, name, kind, status, pane_id) VALUES (?, ?, ?, ?, ?)",
                           (f"herdr_{ha['pane_id']}", ha.get("agent", "unknown"),
                            ha.get("agent", "unknown"), ha["agent_status"], ha["pane_id"]))
        conn.commit()
        conn.close()
    except: pass
    return {"ok": True}

# ─── Ecosystem Status ───────────────────────────────────────────────
@app.get("/api/ecosystem/status")
def ecosystem_status():
    conn = get_db()
    total = conn.execute("SELECT COUNT(*) FROM agents").fetchone()[0]
    active = conn.execute("SELECT COUNT(*) FROM agents WHERE status NOT IN ('killed','dead')").fetchone()[0]
    pending_tasks = conn.execute("SELECT COUNT(*) FROM tasks WHERE status = 'pending'").fetchone()[0]
    messages = conn.execute("SELECT COUNT(*) FROM messages").fetchone()[0]
    conn.close()
    return {
        "total_agents": total, "active_agents": active,
        "pending_tasks": pending_tasks, "total_messages": messages,
        "supported_kinds": ["pi", "hermes", "claude", "codex", "opencode", "grok", "gemini"],
    }

@app.get("/")
def dashboard():
    with open(os.path.join(STATIC_DIR, "dashboard.html"), "r", encoding="utf-8") as f:
        return HTMLResponse(f.read())

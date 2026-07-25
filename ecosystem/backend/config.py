"""Shared configuration for the Agent Ecosystem.

Every path here is DERIVED from this file's own location rather than
hardcoded to a drive letter. The ecosystem is on a portable SSD, so the
same tree is reachable as both C:\\agent kun\\... and G:\\... — hardcoding
either one means half the components operate on the wrong copy.
Whichever copy you launch, all paths stay self-consistent.
"""
import os
import sys

# .../Agent-Ecosystem/backend/config.py -> .../Agent-Ecosystem
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BACKEND_DIR = os.path.join(BASE_DIR, "backend")
DATA_DIR = os.path.join(BASE_DIR, "data")
STATIC_DIR = os.path.join(BASE_DIR, "static")
DB_PATH = os.path.join(DATA_DIR, "ecosystem.db")

# .../firstmate/projects/Agent-Ecosystem -> .../firstmate/projects -> .../firstmate
PROJECTS_DIR = os.path.dirname(BASE_DIR)
FIRSTMATE_DIR = os.path.dirname(PROJECTS_DIR)
PORTABLE_ROOT = os.path.dirname(FIRSTMATE_DIR)

HOST = os.environ.get("ECOSYSTEM_HOST", "127.0.0.1")
PORT = int(os.environ.get("ECOSYSTEM_PORT", "8095"))
ECOSYSTEM_URL = os.environ.get("ECOSYSTEM_URL", f"http://127.0.0.1:{PORT}")

# Use the interpreter that is actually running us, never a guessed install path.
PYTHON = sys.executable

# Agents the ecosystem knows how to run, mapped to their module file.
AGENT_SCRIPTS = {
    "hermes": "hermes_agent.py",
    "scout": "scout_agent.py",
    "monitor": "monitor_agent.py",
    "builder": "builder_agent.py",
    "searcher": "searcher_agent.py",
    "foreman": "foreman_agent.py",
    "claude": "claude_agent.py",
    "openclaw": "openclaw_agent.py",
}

# Senders that are humans / infrastructure rather than autonomous agents.
# Agents may small-talk with these; replying conversationally to another
# *agent* is what creates infinite ping-pong once broadcast works.
HUMAN_SENDERS = {"captain", "system", "user", "dashboard"}

# An agent is considered stale if it has not sent a heartbeat in this long.
HEARTBEAT_TIMEOUT = int(os.environ.get("ECOSYSTEM_HEARTBEAT_TIMEOUT", "90"))


def read_api_key():
    """Read the Anthropic key from a file or env var — never from a literal.

    Looks for ECOSYSTEM/ANTHROPIC env vars first, then a .anthropic_key file
    beside the project or at the portable root.
    """
    for var in ("ANTHROPIC_API_KEY", "ANTHROPIC_KEY"):
        v = os.environ.get(var, "").strip()
        if v:
            return v
    for candidate in (
        os.path.join(BASE_DIR, ".anthropic_key"),
        os.path.join(FIRSTMATE_DIR, ".anthropic_key"),
        os.path.join(PORTABLE_ROOT, ".anthropic_key"),
    ):
        try:
            with open(candidate, "r", encoding="utf-8") as f:
                v = f.read().strip()
            if v:
                return v
        except OSError:
            continue
    return ""


def ensure_dirs():
    os.makedirs(DATA_DIR, exist_ok=True)

"""Shared message-bus client for ecosystem agents.

Replaces the copy-pasted get_msgs()/reply() pair that every agent carried.
That duplicated version had four defects this fixes:

  * broadcasts (to_agent IS NULL) were filtered out, so nobody ever received
    one — the dashboard's "empty = broadcast" was a no-op;
  * it polled `?limit=20` and filtered client-side, so any burst of more than
    20 messages between two polls was silently dropped;
  * `seen` grew without bound, and on restart the agent re-processed the last
    20 messages and re-sent duplicate replies;
  * query strings were interpolated unencoded, breaking on spaces and '&'.

Delivery is now a server-side cursor (`since_id`): each message is handed over
exactly once, regardless of volume, and a restart resumes rather than replays.
"""
import re
import sys
import time

import requests

import config


class Bus:
    def __init__(self, agent_id, name=None, kind=None, poll_interval=2.0,
                 url=None, include_broadcast=True):
        self.agent_id = agent_id
        self.name = name or agent_id
        self.kind = kind or agent_id
        self.url = (url or config.ECOSYSTEM_URL).rstrip("/")
        self.poll_interval = poll_interval
        self.include_broadcast = include_broadcast
        self.cursor = None
        self._last_heartbeat = 0.0

    # ── logging ──────────────────────────────────────────────────────
    def log(self, msg):
        print(f"[{self.agent_id}] {msg}", flush=True)

    # ── low-level HTTP ───────────────────────────────────────────────
    def _get(self, path, params=None, timeout=5):
        try:
            r = requests.get(f"{self.url}{path}", params=params, timeout=timeout)
            if r.status_code != 200:
                return None
            return r.json()
        except (requests.RequestException, ValueError):
            return None

    def _post(self, path, payload, timeout=5):
        try:
            r = requests.post(f"{self.url}{path}", json=payload, timeout=timeout)
            return r.status_code == 200
        except requests.RequestException:
            return False

    # ── lifecycle ────────────────────────────────────────────────────
    def register(self, description=""):
        """Announce ourselves and start the cursor at 'now'.

        Starting at the current head is what stops a restarted agent from
        replaying old traffic.
        """
        self._post("/api/agents/register", {
            "id": self.agent_id, "name": self.name, "kind": self.kind,
        })
        if self.cursor is None:
            head = self._get("/api/messages/head") or {}
            self.cursor = head.get("latest_id", 0)
        if description:
            self._post("/api/knowledge", {
                "key": f"agent:{self.agent_id}",
                "value": description,
                "source": self.agent_id,
            })
        self.log(f"registered (cursor at message {self.cursor})")

    def heartbeat(self, status="active", force=False):
        now = time.time()
        if not force and now - self._last_heartbeat < 20:
            return
        self._last_heartbeat = now
        self._post("/api/agents/heartbeat", {"id": self.agent_id, "status": status})

    # ── messaging ────────────────────────────────────────────────────
    def inbox(self, limit=50):
        """Messages addressed to us (plus broadcasts) since the last call."""
        if self.cursor is None:
            self.register()
        data = self._get("/api/messages/inbox", {
            "agent": self.agent_id,
            "since_id": self.cursor,
            "limit": limit,
            "include_broadcast": 1 if self.include_broadcast else 0,
        })
        if not data:
            return []
        msgs = data.get("messages", [])
        if msgs:
            self.cursor = max(m["id"] for m in msgs)
        return msgs

    def say(self, to, content):
        """Send a reply. `to=None` broadcasts."""
        text = content if isinstance(content, str) else str(content)
        return self._post("/api/messages/send", {
            "from_agent": self.agent_id,
            "to_agent": to,
            "content": text[:4000],
        })

    def is_human(self, msg):
        """True if the sender is a human/infra sender rather than an agent.

        Agents use this to withhold their conversational fallback reply from
        other agents — two agents whose fallbacks answer each other produce an
        endless ping-pong the moment broadcast delivery works.
        """
        return (msg.get("from_agent") or "") in config.HUMAN_SENDERS

    # ── ecosystem reads ──────────────────────────────────────────────
    def knowledge(self, query):
        data = self._get("/api/knowledge", {"key": query}, timeout=4)
        if not data:
            return None
        entries = data.get("entries", [])
        if not entries:
            return None
        return "\n".join(f"  {e['key']}: {e['value']}" for e in entries[:3])

    def status(self):
        return self._get("/api/ecosystem/status", timeout=4) or {}

    def tasks(self):
        return (self._get("/api/tasks", timeout=4) or {}).get("tasks", [])

    def agents(self):
        return (self._get("/api/agents", timeout=8) or {}).get("agents", [])

    def logs(self, limit=20):
        return (self._get("/api/logs", {"limit": limit}, timeout=4) or {}).get("logs", [])

    # ── main loop ────────────────────────────────────────────────────
    def run(self, handler, on_tick=None, description=""):
        """Poll forever, dispatching each new message to `handler(msg, bus)`.

        Backs off on repeated failure so a downed API server doesn't turn into
        a hot loop, and keeps running when a single handler call raises.
        """
        self.register(description)
        self.log("started")
        failures = 0
        while True:
            try:
                for m in self.inbox():
                    try:
                        handler(m, self)
                    except Exception as e:  # one bad message must not kill the agent
                        self.log(f"handler error on message {m.get('id')}: {e}")
                self.heartbeat()
                if on_tick:
                    on_tick(self)
                failures = 0
            except KeyboardInterrupt:
                self.log("interrupted — shutting down")
                self.heartbeat(status="stopped", force=True)
                return
            except Exception as e:
                failures += 1
                self.log(f"loop error ({failures}): {e}")
            delay = self.poll_interval * min(2 ** failures, 16) if failures else self.poll_interval
            time.sleep(delay)


def utf8_stdout():
    """Make emoji-bearing log lines safe on the Windows console."""
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except (AttributeError, OSError):
        pass


def strip_command(text, words):
    """Remove leading command words to get the actual query.

    Uses word boundaries: a plain str.replace("find", "") also mangles
    "finder", "finding" and "confined", which corrupted every query that
    happened to contain a command word as a substring.
    """
    out = text
    for w in sorted(words, key=len, reverse=True):
        out = re.sub(rf"\b{re.escape(w)}\b", " ", out, flags=re.IGNORECASE)
    return re.sub(r"\s+", " ", out).strip(" :,?!\"'")


def first_match_line(content, query):
    """Return (line_number, line_text) of the first line containing query."""
    needle = query.lower()
    for i, line in enumerate(content.split("\n"), start=1):
        if needle in line.lower():
            return i, line.strip()
    return None, None


def strip_html(text):
    """Strip tags from third-party snippets (Wikipedia returns markup)."""
    return re.sub(r"<[^>]+>", "", text or "")

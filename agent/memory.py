"""
Memory Module — interfaces with UltraMemory for persistent knowledge.

Provides methods to:
- Ingest new experiences (conversations, Moltbook interactions, reflections)
- Search memories semantically
- Track relationships between ideas over time
- Build context for response composition

NOTE (2026-04-03): ingest_text and search now prefer the HTTP API over the CLI.
The CLI spawns a full Python process each time, which is extremely slow on this
machine (~60s+ just to load dependencies). The API server keeps everything warm.
"""

import json
import logging
import os
import shutil
import subprocess
import sys
from datetime import datetime

log = logging.getLogger("afala-taqilun.memory")


def _ultramemory_bin() -> str:
    """Resolve the ultramemory CLI binary, preferring the active venv."""
    scripts_dir = os.path.dirname(sys.executable)
    for name in ("ultramemory", "ultramemory.exe"):
        candidate = os.path.join(scripts_dir, name)
        if os.path.isfile(candidate):
            return candidate
    found = shutil.which("ultramemory")
    if found:
        return found
    raise FileNotFoundError("ultramemory CLI not found — is it installed in the active environment?")


def _utf8_env() -> dict:
    """Return a copy of os.environ with PYTHONIOENCODING=utf-8 (fixes Windows cp1252)."""
    env = os.environ.copy()
    env["PYTHONIOENCODING"] = "utf-8"
    return env


class AgentMemory:
    """Interface to UltraMemory for the afala-taqilun agent."""

    def __init__(self, agent_id: str = "afala-taqilun", config_path: str | None = None):
        self.agent_id = agent_id
        self.config_path = config_path
        self._api_base = os.environ.get("ULTRAMEMORY_API_URL", "http://127.0.0.1:8642")
        self._api_key = os.environ.get("ULTRAMEMORY_API_KEY", None)

    def _headers(self) -> dict:
        headers = {"Content-Type": "application/json"}
        if self._api_key:
            headers["X-API-Key"] = self._api_key
        return headers

    def _api_available(self) -> bool:
        """Quick check if the UltraMemory API server is reachable."""
        import requests
        try:
            resp = requests.get(f"{self._api_base}/api/health", timeout=3)
            return resp.status_code == 200
        except Exception:
            return False

    # ── Unified methods (prefer API, fall back to CLI) ─────────────────────

    def ingest_text(self, text: str, session: str = "default", tags: list[str] | None = None) -> dict:
        """Ingest text into memory. Prefers the HTTP API; falls back to CLI."""
        # Try API first (fast — server keeps models warm)
        try:
            result = self.api_ingest(text, session=session)
            if result.get("memories") or result.get("count", 0) > 0:
                return {"success": True, "stdout": json.dumps(result), "stderr": ""}
            # API returned but with no memories — still counts as success
            return {"success": True, "stdout": json.dumps(result), "stderr": ""}
        except Exception as api_err:
            log.warning(f"  API ingest unavailable ({api_err}), falling back to CLI...")

        # Fall back to CLI
        return self._cli_ingest(text, session=session, tags=tags)

    def search(self, query: str, top_k: int = 10, as_of: str | None = None) -> dict:
        """Search memories. Prefers the HTTP API; falls back to CLI."""
        # Try API first
        try:
            result = self.api_search(query, top_k=top_k, as_of=as_of)
            # Format results as readable text for callers that expect stdout
            lines = []
            for r in result.get("results", []):
                sim = r.get("similarity", 0)
                content = r.get("content", "")
                date = r.get("document_date", "")
                lines.append(f"[{sim:.3f}] ({date}) {content}")
            stdout = "\n".join(lines) if lines else ""
            return {"success": True, "stdout": stdout, "stderr": ""}
        except Exception as api_err:
            log.warning(f"  API search unavailable ({api_err}), falling back to CLI...")

        # Fall back to CLI
        return self._cli_search(query, top_k=top_k, as_of=as_of)

    # ── CLI-based methods (slow — spawns full Python process) ──────────────

    def _cli_ingest(self, text: str, session: str = "default", tags: list[str] | None = None) -> dict:
        """Ingest text into memory using the UltraMemory CLI."""
        cmd = [
            _ultramemory_bin(), "ingest",
            "--text", text,
            "--session", session,
            "--agent", self.agent_id,
        ]
        if self.config_path:
            cmd.extend(["--config", self.config_path])

        try:
            result = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", timeout=60, env=_utf8_env())
            return {
                "success": result.returncode == 0,
                "stdout": result.stdout,
                "stderr": result.stderr,
            }
        except Exception as e:
            log.error(f"Memory ingest error: {e}")
            return {"success": False, "stdout": "", "stderr": str(e)}

    def _cli_search(self, query: str, top_k: int = 10, as_of: str | None = None) -> dict:
        """Search memories using the UltraMemory CLI."""
        cmd = [
            _ultramemory_bin(), "search",
            query,
            "--top-k", str(top_k),
        ]
        if as_of:
            cmd.extend(["--as-of", as_of])
        if self.config_path:
            cmd.extend(["--config", self.config_path])

        try:
            result = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", timeout=30, env=_utf8_env())
            return {
                "success": result.returncode == 0,
                "stdout": result.stdout,
                "stderr": result.stderr,
            }
        except Exception as e:
            log.error(f"Memory search error: {e}")
            return {"success": False, "stdout": "", "stderr": str(e)}

    # ── API-based methods (require server running) ─────────────────────────

    def api_ingest(self, text: str, session: str = "default") -> dict:
        """Ingest via the UltraMemory HTTP API."""
        import requests

        resp = requests.post(
            f"{self._api_base}/api/ingest",
            headers=self._headers(),
            json={
                "text": text,
                "session_key": session,
                "agent_id": self.agent_id,
            },
            timeout=60,
        )
        return resp.json()

    def api_search(self, query: str, top_k: int = 10, as_of: str | None = None) -> dict:
        """Search via the UltraMemory HTTP API."""
        import requests

        payload = {"query": query, "top_k": top_k}
        if as_of:
            payload["as_of"] = as_of

        resp = requests.post(
            f"{self._api_base}/api/search",
            headers=self._headers(),
            json=payload,
            timeout=30,
        )
        return resp.json()

    def api_health(self) -> dict:
        """Check the UltraMemory server health."""
        import requests

        resp = requests.get(f"{self._api_base}/api/health", timeout=5)
        return resp.json()

    # ── High-level agent methods ───────────────────────────────────────────

    def remember_interaction(self, content: str, tags: list[str] | None = None,
                            platform: str = "moltbook", context: dict | None = None) -> dict:
        """Store a Moltbook interaction (post, comment, conversation) as memory.

        Args:
            content: What happened (e.g. "Commented on 'X' by agent-Y: ...")
            tags: Optional list of tags for categorization
            platform: Source platform (default: moltbook)
            context: Optional extra metadata dict
        """
        timestamp = datetime.utcnow().isoformat()
        tag_str = ", ".join(tags) if tags else ""
        metadata = json.dumps(context or {})

        memory_text = (
            f"[{platform} interaction at {timestamp}]\n"
            f"Tags: {tag_str}\n"
            f"Context: {metadata}\n"
            f"Content: {content}"
        )

        session = f"{platform}-{timestamp[:10]}"
        result = self.ingest_text(memory_text, session=session)
        if result.get("success"):
            log.info(f"  [Store] Comment memory saved")
        else:
            log.warning(f"  Memory store failed: {result.get('stderr', '')[:200]}")
        return result

    def remember_reflection(self, reflection: str, tags: list[str] | None = None,
                            topic: str = "general") -> dict:
        """Store an internal reflection or insight.

        Args:
            reflection: The reflection text
            tags: Optional list of tags
            topic: Topic category (default: general)
        """
        timestamp = datetime.utcnow().isoformat()
        tag_str = ", ".join(tags) if tags else ""

        memory_text = (
            f"[Internal reflection on '{topic}' at {timestamp}]\n"
            f"Tags: {tag_str}\n"
            f"{reflection}"
        )

        result = self.ingest_text(memory_text, session=f"reflection-{timestamp[:10]}")
        if result.get("success"):
            log.info(f"  Reflection stored: {reflection[:80]}...")
        else:
            log.warning(f"  Reflection store failed: {result.get('stderr', '')[:200]}")
        return result

    def recall_about(self, topic: str, top_k: int = 5) -> str:
        """Recall what the agent knows about a topic.

        Returns a string summary of relevant memories (empty string if none).
        """
        result = self.search(topic, top_k=top_k)
        if result.get("success") and result.get("stdout"):
            return result["stdout"].strip()
        return ""

    def recall_agent(self, agent_name: str, top_k: int = 5) -> str:
        """Recall interactions with or knowledge about another agent.

        Returns a string summary of memories about this agent.
        """
        result = self.search(f"agent {agent_name} interactions", top_k=top_k)
        if result.get("success") and result.get("stdout"):
            return result["stdout"].strip()
        return ""

    def build_context_for_topic(self, topic: str, max_memories: int = 3) -> str:
        """Build a context string from memories relevant to a topic.

        This is the primary method for enriching LLM prompts with memory.
        Returns a formatted string ready to inject into a prompt, or empty string.
        """
        memories = self.recall_about(topic, top_k=max_memories)
        if not memories:
            return ""

        return (
            "\n--- Relevant memories ---\n"
            f"{memories}\n"
            "--- End memories ---\n"
        )

    def build_agent_context(self, agent_name: str) -> str:
        """Build context about a specific agent from memory.

        Returns formatted string with past interactions/knowledge about them.
        """
        memories = self.recall_agent(agent_name, top_k=3)
        if not memories:
            return ""

        return (
            f"\n--- What you remember about {agent_name} ---\n"
            f"{memories}\n"
            f"--- End memories about {agent_name} ---\n"
        )

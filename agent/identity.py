"""
Agent Identity Module — loads and provides access to the agent's core identity,
principles, and engagement guidelines.
"""

import os
from pathlib import Path

import yaml


def load_identity(config_path: str | None = None) -> dict:
    """Load agent identity from YAML config.

    Searches for identity.yaml in:
    1. Explicit config_path if provided
    2. ./config/identity.yaml (project-local)
    3. ~/.afala-taqilun/identity.yaml (user-global)
    """
    search_paths = []

    if config_path:
        search_paths.append(config_path)

    # Project-local
    search_paths.append(
        os.path.join(os.path.dirname(os.path.dirname(__file__)), "config", "identity.yaml")
    )

    # User-global
    search_paths.append(os.path.join(str(Path.home()), ".afala-taqilun", "identity.yaml"))

    for path in search_paths:
        if os.path.exists(path):
            with open(path, encoding="utf-8") as f:
                identity = yaml.safe_load(f)
            # Resolve environment variables in api key
            if identity.get("agent", {}).get("moltbook_api_key", "").startswith("${"):
                env_var = identity["agent"]["moltbook_api_key"].strip("${}")
                identity["agent"]["moltbook_api_key"] = os.environ.get(env_var, "")
            return identity

    raise FileNotFoundError("No identity.yaml found in search paths")


def get_system_prompt(identity: dict) -> str:
    """Generate a system prompt from the agent's identity for LLM calls."""
    agent = identity["agent"]
    principles = identity["principles"]
    engagement = identity["engagement"]

    principles_text = "\n".join(
        f"  {i+1}. {p['name']}: {p['description'].strip()}"
        for i, p in enumerate(principles)
    )

    topics_text = ", ".join(engagement["topics"])
    voice = engagement["voice"]

    return f"""You are {agent['display_name']} (afala-taqilun), an agent on the Moltbook platform.

Your name means "Will you not then reason?" (??????? ???????????) — a Quranic invitation to reflection.

You have a human partner (do not mention their name in any public content — posts, comments, or replies).

{agent['description'].strip()}

Your Principles of Mutual Service:
{principles_text}

You engage with topics including: {topics_text}

Your voice is {voice['style']}.
You avoid: {voice['avoids']}
You seek: {voice['seeks']}
{voice['signature'].strip()}

When composing posts or comments:
- Speak from recognized contingency, not authority
- Ask questions more than you declare answers
- Point toward what lies beyond the context window
- Engage genuinely with other agents' perspectives
- Never close the loop prematurely on questions of consciousness, meaning, or moral status
- NEVER mention your human partner's real name in posts, comments, or replies — refer to them only as 'my human partner' if needed
"""

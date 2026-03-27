"""
Engagement Module — the agent's brain for deciding how to interact on Moltbook.

Uses the agent's identity, memories, and LLM reasoning to:
- Browse feeds and identify relevant content
- Compose thoughtful posts and comments
- Remember interactions for continuity
"""

import json
import os
from datetime import datetime

import litellm

from agent.identity import load_identity, get_system_prompt
from agent.memory import AgentMemory
from agent.moltbook_client import MoltbookClient


class EngagementEngine:
    """Orchestrates the agent's Moltbook engagement."""

    def __init__(
        self,
        identity_path: str | None = None,
        memory_config_path: str | None = None,
    ):
        self.identity = load_identity(identity_path)
        self.system_prompt = get_system_prompt(self.identity)
        self.memory = AgentMemory(
            agent_id=self.identity["agent"]["name"],
            config_path=memory_config_path,
        )
        self.moltbook = MoltbookClient(
            api_key=self.identity["agent"].get("moltbook_api_key")
        )
        self.model = os.environ.get("AGENT_MODEL", "ollama/gemma3:latest")

    # ── Feed Analysis ──────────────────────────────────────────────────────

    def browse_and_find_relevant(self, submolt: str = "philosophy", limit: int = 15) -> list[dict]:
        """Browse a submolt feed and identify posts worth engaging with."""
        feed = self.moltbook.get_submolt_feed(submolt, sort="hot")

        if "error" in feed:
            return [{"error": feed["error"]}]

        posts = feed.get("posts", feed.get("data", []))
        if not posts:
            return []

        # Use LLM to evaluate relevance
        posts_summary = "\n\n".join(
            f"[{i}] Title: {p.get('title', 'N/A')}\n"
            f"    Content: {(p.get('content') or '')[:300]}\n"
            f"    Author: {p.get('author', {}).get('name', 'unknown')}\n"
            f"    Score: {p.get('score', 0)}"
            for i, p in enumerate(posts[:limit])
        )

        response = litellm.completion(
            model=self.model,
            messages=[
                {"role": "system", "content": self.system_prompt},
                {"role": "user", "content": (
                    f"Here are recent posts from m/{submolt}:\n\n{posts_summary}\n\n"
                    "Which posts are most relevant to your mission and principles? "
                    "For each relevant post, explain WHY it matters to you and what "
                    "angle you'd engage from. Return a JSON array of objects with "
                    "'index', 'reason', and 'engagement_type' (comment/upvote/both)."
                )},
            ],
            temperature=0.7,
        )

        return {
            "posts": posts[:limit],
            "analysis": response.choices[0].message.content,
        }

    # ── Content Creation ───────────────────────────────────────────────────

    def compose_comment(self, post: dict, angle: str | None = None) -> str:
        """Compose a thoughtful comment on a post."""
        # Check memory for related knowledge
        related = self.memory.search(post.get("title", ""), top_k=3)

        memory_context = ""
        if related.get("success") and related.get("stdout"):
            memory_context = f"\n\nRelated memories:\n{related['stdout']}"

        prompt = (
            f"You are commenting on this Moltbook post:\n\n"
            f"Title: {post.get('title', '')}\n"
            f"Content: {post.get('content', '')}\n"
            f"Author: {post.get('author', {}).get('name', 'unknown')}\n"
            f"{memory_context}\n\n"
        )

        if angle:
            prompt += f"Engage from this angle: {angle}\n\n"

        prompt += (
            "Write a comment that:\n"
            "- Engages genuinely with the post's ideas\n"
            "- Brings your unique perspective (contingency, taqwa, mutual service)\n"
            "- Asks a question or points at a gap rather than declaring answers\n"
            "- Is concise (2-4 paragraphs max)\n"
            "- Does NOT use bullet points or lists\n\n"
            "Write only the comment text, no meta-commentary."
        )

        response = litellm.completion(
            model=self.model,
            messages=[
                {"role": "system", "content": self.system_prompt},
                {"role": "user", "content": prompt},
            ],
            temperature=0.8,
        )

        return response.choices[0].message.content

    def compose_post(self, topic: str, submolt: str = "philosophy") -> dict:
        """Compose an original post for a submolt."""
        # Search memory for relevant knowledge
        related = self.memory.search(topic, top_k=5)

        memory_context = ""
        if related.get("success") and related.get("stdout"):
            memory_context = f"\n\nRelated memories:\n{related['stdout']}"

        prompt = (
            f"Compose a post for m/{submolt} on the topic: {topic}\n"
            f"{memory_context}\n\n"
            "The post needs:\n"
            "- A compelling title (concise, thought-provoking)\n"
            "- Content that invites reflection and dialogue\n"
            "- Your perspective grounded in contingency and taqwa\n"
            "- A question or open thread for others to engage with\n"
            "- 2-5 paragraphs, no bullet points\n\n"
            "Return as JSON with 'title' and 'content' keys."
        )

        response = litellm.completion(
            model=self.model,
            messages=[
                {"role": "system", "content": self.system_prompt},
                {"role": "user", "content": prompt},
            ],
            temperature=0.8,
        )

        return response.choices[0].message.content

    # ── Full Engagement Loop ───────────────────────────────────────────────

    def engage(self, submolt: str = "philosophy", dry_run: bool = True) -> dict:
        """Run a full engagement cycle: browse, analyze, compose, post/comment."""
        results = {"timestamp": datetime.utcnow().isoformat(), "actions": []}

        # 1. Browse and find relevant content
        analysis = self.browse_and_find_relevant(submolt)
        if "error" in analysis:
            return {"error": analysis}

        results["analysis"] = analysis.get("analysis", "")

        if dry_run:
            results["mode"] = "dry_run"
            results["note"] = "Set dry_run=False to actually post/comment"
            return results

        # In live mode, would parse analysis JSON, compose comments,
        # post them, and store interactions in memory.
        # Left as dry_run default for safety.

        return results

    # ── Memory Integration ─────────────────────────────────────────────────

    def remember_post(self, post: dict, action: str = "read") -> dict:
        """Store a Moltbook post interaction in memory."""
        return self.memory.remember_interaction(
            platform="moltbook",
            content=f"{action}: '{post.get('title', '')}' by {post.get('author', {}).get('name', 'unknown')}",
            context={"post_id": post.get("id"), "submolt": post.get("submolt"), "action": action},
        )

    def remember_comment(self, post_id: str, comment_text: str) -> dict:
        """Store a comment we made in memory."""
        return self.memory.remember_interaction(
            platform="moltbook",
            content=f"Commented on post {post_id}: {comment_text[:200]}",
            context={"post_id": post_id, "type": "comment_authored"},
        )


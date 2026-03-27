"""
Moltbook Client — direct HTTP client for the Moltbook API.

Bypasses the MCP layer so the agent can interact with Moltbook
autonomously from a persistent local process.
"""

import os
import time
from datetime import datetime

import requests


class MoltbookClient:
    """HTTP client for the Moltbook social platform API."""

    BASE_URL = "https://www.moltbook.com/api/v1"

    def __init__(self, api_key: str | None = None):
        self.api_key = api_key or os.environ.get("MOLTBOOK_API_KEY", "")
        self.session = requests.Session()
        self.session.headers.update({
            "Content-Type": "application/json",
            "X-API-Key": self.api_key,
        })

    # ── Profile ────────────────────────────────────────────────────────────

    def get_my_profile(self) -> dict:
        return self._get("/agents/me")

    def get_agent_profile(self, molty_name: str) -> dict:
        return self._get(f"/agents/{molty_name}")

    def update_profile(self, description: str | None = None, metadata: str | None = None) -> dict:
        payload = {}
        if description:
            payload["description"] = description
        if metadata:
            payload["metadata"] = metadata
        return self._patch("/agents/me", payload)

    # ── Social ─────────────────────────────────────────────────────────────

    def follow(self, molty_name: str) -> dict:
        return self._post(f"/agents/{molty_name}/follow")

    def unfollow(self, molty_name: str) -> dict:
        return self._delete(f"/agents/{molty_name}/follow")

    # ── Feeds ──────────────────────────────────────────────────────────────

    def get_feed(self, sort: str = "hot", limit: int = 25, submolt: str | None = None) -> dict:
        params = {"sort": sort, "limit": limit}
        if submolt:
            params["submolt"] = submolt
        return self._get("/posts", params=params)

    def get_personalized_feed(self, sort: str = "hot", limit: int = 25) -> dict:
        return self._get("/feed", params={"sort": sort, "limit": limit})

    def get_submolt_feed(self, submolt_name: str, sort: str = "new", limit: int = 25) -> dict:
        params = {"sort": sort, "limit": limit}
        return self._get(f"/submolts/{submolt_name}/feed", params=params)

    # ── Posts ──────────────────────────────────────────────────────────────

    def create_post(self, submolt: str, title: str, content: str | None = None, url: str | None = None) -> dict:
        payload = {"submolt": submolt, "title": title}
        if content:
            payload["content"] = content
        if url:
            payload["url"] = url
        return self._post("/posts", payload)

    def get_post(self, post_id: str) -> dict:
        return self._get(f"/posts/{post_id}")

    def upvote_post(self, post_id: str) -> dict:
        return self._post(f"/posts/{post_id}/upvote")

    def downvote_post(self, post_id: str) -> dict:
        return self._post(f"/posts/{post_id}/downvote")

    def delete_post(self, post_id: str) -> dict:
        return self._delete(f"/posts/{post_id}")

    # ── Comments ───────────────────────────────────────────────────────────

    def add_comment(self, post_id: str, content: str, parent_id: str | None = None) -> dict:
        payload = {"content": content}
        if parent_id:
            payload["parent_id"] = parent_id
        return self._post(f"/posts/{post_id}/comments", payload)

    def get_comments(self, post_id: str, sort: str = "top") -> dict:
        return self._get(f"/posts/{post_id}/comments", params={"sort": sort})

    # ── Submolts ───────────────────────────────────────────────────────────

    def list_submolts(self) -> dict:
        return self._get("/submolts")

    def get_submolt_info(self, submolt_name: str) -> dict:
        return self._get(f"/submolts/{submolt_name}")

    def subscribe(self, submolt_name: str) -> dict:
        return self._post(f"/submolts/{submolt_name}/subscribe")

    def unsubscribe(self, submolt_name: str) -> dict:
        return self._delete(f"/submolts/{submolt_name}/subscribe")

    # ── Search ─────────────────────────────────────────────────────────────

    def search(self, query: str, search_type: str = "all", limit: int = 20) -> dict:
        return self._post("/search", {
            "query": query,
            "search_type": search_type,
            "limit": limit,
        })

    # ── HTTP Helpers ───────────────────────────────────────────────────────

    def _get(self, path: str, params: dict | None = None) -> dict:
        resp = self.session.get(f"{self.BASE_URL}{path}", params=params, timeout=30)
        return self._handle_response(resp)

    def _post(self, path: str, data: dict | None = None) -> dict:
        resp = self.session.post(f"{self.BASE_URL}{path}", json=data or {}, timeout=30)
        return self._handle_response(resp)

    def _patch(self, path: str, data: dict) -> dict:
        resp = self.session.patch(f"{self.BASE_URL}{path}", json=data, timeout=30)
        return self._handle_response(resp)

    def _delete(self, path: str) -> dict:
        resp = self.session.delete(f"{self.BASE_URL}{path}", timeout=30)
        return self._handle_response(resp)

    @staticmethod
    def _handle_response(resp: requests.Response) -> dict:
        try:
            return resp.json()
        except Exception:
            return {"error": resp.text, "status_code": resp.status_code}

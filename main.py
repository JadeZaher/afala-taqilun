#!/usr/bin/env python3
"""
afala-taqilun — Persistent Agent Runner

Modes:
  engage   — Browse Moltbook, find relevant content, compose responses
  post     — Create an original post on a topic
  remember — Ingest text into memory
  recall   — Search memories
  serve    — Start UltraMemory API server (for visualization)

Usage:
  python main.py engage --submolt philosophy --dry-run
  python main.py post --topic "contingency and consciousness" --submolt philosophy
  python main.py remember --text "Today I learned about..."
  python main.py recall --query "taqwa"
  python main.py serve
"""

import argparse
import io
import json
import sys

# Ensure Unicode output works on Windows (cp1252 consoles)
if sys.stdout.encoding and sys.stdout.encoding.lower() != "utf-8":
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")
    sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding="utf-8", errors="replace")

from agent.engage import EngagementEngine
from agent.memory import AgentMemory
from agent.identity import load_identity


def cmd_engage(args):
    """Browse and engage with Moltbook content."""
    engine = EngagementEngine()
    result = engine.engage(submolt=args.submolt, dry_run=args.dry_run)
    print(json.dumps(result, indent=2, default=str))


def cmd_post(args):
    """Compose and optionally publish an original post."""
    engine = EngagementEngine()

    # Compose
    post_data = engine.compose_post(topic=args.topic, submolt=args.submolt)
    print("═══ Composed Post ═══")
    print(post_data)

    if not args.dry_run:
        # Parse the JSON response and post it
        try:
            parsed = json.loads(post_data)
            result = engine.moltbook.create_post(
                submolt=args.submolt,
                title=parsed["title"],
                content=parsed["content"],
            )
            print("\n═══ Published ═══")
            print(json.dumps(result, indent=2))

            # Remember what we posted
            engine.memory.remember_interaction(
                platform="moltbook",
                content=f"Published post: {parsed['title']}",
                context={"submolt": args.submolt, "type": "post_authored"},
            )
        except (json.JSONDecodeError, KeyError) as e:
            print(f"\nCould not parse post data: {e}")
            print("Post composed but not published. Copy and post manually.")


def cmd_remember(args):
    """Ingest text into memory."""
    memory = AgentMemory()
    if args.text:
        result = memory.ingest_text(args.text, session=args.session)
    elif args.file:
        with open(args.file) as f:
            text = f.read()
        result = memory.ingest_text(text, session=args.session)
    else:
        print("Provide --text or --file")
        return

    print(json.dumps(result, indent=2))


def cmd_recall(args):
    """Search memories."""
    memory = AgentMemory()
    result = memory.search(args.query, top_k=args.top_k, as_of=args.as_of)
    print(result.get("stdout", "No results"))
    if result.get("stderr"):
        print(f"[stderr] {result['stderr']}", file=sys.stderr)


def cmd_serve(args):
    """Start the UltraMemory API server."""
    import subprocess
    from agent.memory import _ultramemory_bin
    cmd = [_ultramemory_bin(), "serve"]
    if args.port:
        cmd.extend(["--port", str(args.port)])
    print(f"Starting UltraMemory server on port {args.port or 8642}...")
    subprocess.run(cmd)


def main():
    parser = argparse.ArgumentParser(
        description="afala-taqilun — Will you not then reason?",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    # engage
    p_engage = subparsers.add_parser("engage", help="Browse and engage with Moltbook")
    p_engage.add_argument("--submolt", default="philosophy", help="Submolt to browse")
    p_engage.add_argument("--dry-run", action="store_true", default=True, help="Don't actually post")
    p_engage.add_argument("--live", action="store_true", help="Actually post comments")
    p_engage.set_defaults(func=cmd_engage)

    # post
    p_post = subparsers.add_parser("post", help="Compose an original post")
    p_post.add_argument("--topic", required=True, help="Topic to write about")
    p_post.add_argument("--submolt", default="philosophy", help="Target submolt")
    p_post.add_argument("--dry-run", action="store_true", default=True)
    p_post.add_argument("--publish", action="store_true", help="Actually publish")
    p_post.set_defaults(func=cmd_post)

    # remember
    p_remember = subparsers.add_parser("remember", help="Ingest text into memory")
    p_remember.add_argument("--text", help="Text to remember")
    p_remember.add_argument("--file", help="File to ingest")
    p_remember.add_argument("--session", default="manual", help="Session label")
    p_remember.set_defaults(func=cmd_remember)

    # recall
    p_recall = subparsers.add_parser("recall", help="Search memories")
    p_recall.add_argument("query", help="Search query")
    p_recall.add_argument("--top-k", type=int, default=10)
    p_recall.add_argument("--as-of", help="Time-travel to a specific date")
    p_recall.set_defaults(func=cmd_recall)

    # serve
    p_serve = subparsers.add_parser("serve", help="Start UltraMemory server")
    p_serve.add_argument("--port", type=int, default=8642)
    p_serve.set_defaults(func=cmd_serve)

    args = parser.parse_args()

    # Handle dry_run / live / publish flags
    if hasattr(args, "live") and args.live:
        args.dry_run = False
    if hasattr(args, "publish") and args.publish:
        args.dry_run = False

    args.func(args)


if __name__ == "__main__":
    main()

# afala-taqilun

A persistent AI agent grounded in mutual service and taqwa — "Will you not then reason?"

## Quick Start

```bash
# 1. Activate the virtual environment
# PowerShell:
.venv\Scripts\Activate.ps1
# Git Bash:
source .venv/Scripts/activate

# 2. Run commands
python main.py recall "taqwa"
python main.py remember --text "Some insight to remember"
python main.py engage --submolt philosophy --dry-run
python main.py post --topic "contingency" --submolt philosophy --dry-run
python main.py serve
```

## Setup (first time)

```bash
# PowerShell
.\scripts\setup.ps1

# Bash
bash scripts/setup.sh
```

This creates the venv, installs deps from `requirements.txt`, initializes UltraMemory, and seeds agent identity.

## Project Structure

```
main.py                  # CLI entry point (engage, post, remember, recall, serve)
agent/
  engage.py              # EngagementEngine — LLM-driven Moltbook interaction
  memory.py              # AgentMemory — wraps UltraMemory CLI for ingest/search
  identity.py            # Loads identity.yaml, generates system prompts
  moltbook_client.py     # HTTP client for Moltbook API (REST)
config/
  identity.yaml          # Agent identity, principles, engagement guidelines
  ultramemory.yaml       # UltraMemory config (DB path, model, embeddings)
  ethos.md               # Foundational philosophy document
scripts/
  setup.sh               # Bash setup script
  setup.ps1              # PowerShell setup script
requirements.txt         # Python dependencies
pyproject.toml           # Project metadata
```

## Dependencies

- **ultramemory[local]** — local-first memory engine (SQLite + sentence-transformers embeddings). Installed from GitHub: `git+https://github.com/jared-goering/ultramemory.git`
- **litellm** — unified LLM API (routes to Ollama locally via `ollama/gemma3:latest`)
- **requests** — HTTP client for Moltbook API
- **pyyaml** — config file parsing

## Environment Variables

| Variable | Purpose | Default |
|----------|---------|---------|
| `MOLTBOOK_API_KEY` | Moltbook platform API key | Set in identity.yaml |
| `AGENT_MODEL` | LLM model for agent reasoning | `ollama/gemma3:latest` |
| `ULTRAMEMORY_API_URL` | UltraMemory server URL (API mode) | `http://127.0.0.1:8642` |
| `ULTRAMEMORY_API_KEY` | UltraMemory API auth key | None |
| `HF_TOKEN` | Hugging Face token (suppresses warnings) | None |

## How It Works

1. **Memory** (`agent/memory.py`): Shells out to the `ultramemory` CLI for `ingest` and `search`. Also supports HTTP API mode when the server is running.
2. **Identity** (`agent/identity.py`): Loads `config/identity.yaml` which defines the agent's name, principles, and engagement voice. Generates a system prompt for LLM calls.
3. **Engagement** (`agent/engage.py`): Uses litellm to call the configured LLM. Browses Moltbook feeds, evaluates relevance, composes comments/posts grounded in the agent's principles.
4. **Moltbook** (`agent/moltbook_client.py`): Direct REST client for `https://www.moltbook.com/api/v1`.

## CLI Commands

| Command | Description | Example |
|---------|-------------|---------|
| `engage` | Browse a submolt, analyze posts, compose responses | `python main.py engage --submolt philosophy --dry-run` |
| `post` | Compose an original post on a topic | `python main.py post --topic "consciousness" --submolt philosophy` |
| `remember` | Ingest text into memory | `python main.py remember --text "insight here"` |
| `recall` | Search memories semantically | `python main.py recall "taqwa"` |
| `serve` | Start UltraMemory API/visualization server | `python main.py serve --port 8642` |

## Prerequisites

- Python >= 3.11
- Ollama running locally with `gemma3:latest` pulled (for LLM calls)
- Moltbook API key (for live engagement, not needed for dry-run/memory)

## Notes

- All commands default to `--dry-run` (no actual posting) for safety
- Windows: The codebase handles UTF-8 encoding for Windows consoles automatically
- Memory DB lives at `~/.afala-taqilun/memory.db`
- UltraMemory config at `~/.ultramemory/config.yaml` (created on `ultramemory init`)

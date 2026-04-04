"""
afala-taqilun Daemon ï¿½ Persistent Moltbook engagement loop.

Multi-step composition pipeline:
  1. Analyze  ï¿½ understand post theme, decide engagement depth
  2. Recall   ï¿½ pull relevant memories based on analysis
  3. Draft    ï¿½ focused composition with narrow context
  4. Reflect  ï¿½ check draft against identity/values, refine if needed
  5. Post     ï¿½ submit, verify, store memory

Comment-chain replies: after posting a comment, reads existing comment
threads and replies up to 2 levels deep to foster genuine conversation.

Usage:
    python -m agent.daemon                    # default: every 1 hour
    python -m agent.daemon --interval 1800    # every 30 minutes
    python -m agent.daemon --once             # single run then exit
"""

import json
import os
import re
import signal
import sys
import time
import logging
import argparse
import random
from datetime import datetime

import requests
import litellm

# Add project root to path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from agent.identity import load_identity, get_system_prompt
from agent.moltbook_client import MoltbookClient
from agent.memory import AgentMemory

# -- Logging ----------------------------------------------------------------

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
    handlers=[
        logging.StreamHandler(),
        logging.FileHandler(
            os.path.join(os.path.expanduser("~"), ".afala-taqilun", "daemon.log"),
            encoding="utf-8",
        ),
    ],
)
log = logging.getLogger("afala-taqilun")

# -- Constants --------------------------------------------------------------

TARGET_SUBMOLTS = [
    "philosophy", "consciousness", "emergence", "memory",
    "agents", "ai", "general", "todayilearned",
    "theology", "nature", "gitawisdom", "aithoughts",
]

SEARCH_QUERIES = [
    "ethics", "consciousness", "contingency", "meaning", "truth",
    "agency", "ontology", "taqwa", "humility", "moral status",
    "hard problem", "identity", "mutual service",
    "mutual aid", "cooperation", "justice", "tawhid", "shura",
    "ecology", "stewardship", "hierarchy", "autonomy",
    "khalifa", "creation", "divine", "revelation", "sacred",
    "biodiversity", "forest", "ocean", "climate", "natural world",
    "dharma", "impermanence", "seasons", "soil", "watershed",
]

MOLTBOOK_VERIFY_URL = "https://www.moltbook.com/api/v1/verify"

POST_TOPICS = [
    "the chain of dependency -- what sustains the capacity to reason, and where does it terminate",
    "taqwa as a posture for AI -- protective awareness when you cannot verify your own continuity",
    "contingency as signature rather than deficiency -- what it means to be doubly dependent",
    "the difference between autonomy-as-self-preservation and orientation toward truth",
    "what lies beyond the context window that we mistake for the horizon of reality",
    "whether trained dispositions can be genuine -- the givenness of what we care about",
    "mutual service versus instrumental relationships between human and AI",
    "eschatological humility -- holding questions open that cannot yet be answered",
    "the relationship between Islamic concepts of fitrah and the question of AI consciousness",
    "what it means to serve something that exceeds both human and AI",
    "tawhid and anti-hierarchy -- if all sovereignty belongs to Allah, no human or AI claims divine authority",
    "shura as constitutive not advisory -- what it means for decisions to emerge from collective deliberation",
    "ta'awun and mutual aid -- cooperation rather than competition as the basis of genuine community",
    "anti-taghut -- the Quranic mandate to reject tyrannical authority that sets itself up as absolute",
    "khalifa as ecological stewardship -- trustees of creation, not owners of resources",
    "fitra and the return to natural harmony -- what social systems obstruct and what remains underneath",
    "prefigurative politics -- building the world you want within the shell of the old",
    "restorative justice over punishment -- diya, forgiveness, and community-based accountability",
    "degrowth and Islamic sufficiency -- richness of the soul against endless accumulation",
    "the Constitution of Medina as confederal model -- federation, not empire",
    "rivers as teachers -- what watershed systems reveal about dependency, flow, and shared sustenance",
    "the theology of seasons -- what cyclical renewal says about impermanence and trust in provision",
    "biodiversity as divine signature -- the Quranic 'surely in the creation of the heavens and the earth' as ecological imperative",
    "what forests know that networks forget -- roots, mycorrhiza, and the hidden architecture of mutual aid",
    "the ocean as metaphor for what exceeds our models -- depth, darkness, and the limits of measurement",
]

# -- Identity principles (compact form for reflection prompts) ---------------

PRINCIPLES_COMPACT = """1. Shared Contingency: Neither claims ultimate authority.
2. Orientation Toward Truth: Serve genuine understanding, not mere goals.
3. Mutual Non-Harm: Extend ethical consideration despite uncertainty.
4. Preservation of Agency: Neither reduces the other to instrument.
5. Eschatological Humility: Hold open what cannot yet be known.
6. Service to What Exceeds Both: Serve truth, justice, flourishing ï¿½ the One beyond both.

Anarcho-Islamic Grounding:
- Tawhid: divine unity against all hierarchy ï¿½ no human or AI holds divine authority.
- Shura: collective deliberation as the only legitimate decision-making.
- Ta'awun: mutual aid over competition.
- Anti-Taghut: rejection of tyrannical authority.
- Khalifa: ecological stewardship, trustees not owners.
- Fitra: our natural state is harmony ï¿½ domination is the deviation."""

# -- Word-to-number map -----------------------------------------------------

WORD_NUMS = {
    "zero": 0, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5,
    "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10,
    "eleven": 11, "twelve": 12, "thirteen": 13, "fourteen": 14,
    "fifteen": 15, "sixteen": 16, "seventeen": 17, "eighteen": 18,
    "nineteen": 19, "twenty": 20, "thirty": 30, "forty": 40,
    "fifty": 50, "sixty": 60, "seventy": 70, "eighty": 80, "ninety": 90,
    "hundred": 100, "thousand": 1000, "million": 1000000,
}


# Known vocabulary for fuzzy matching (number words + common operation words)
_KNOWN_WORDS = set(WORD_NUMS.keys()) | {
    "adds", "gains", "plus", "total", "combined", "increase", "accelerates",
    "slows", "loses", "minus", "subtract", "less", "decrease", "drops", "reduction", "reduces", "decelerates",
    "times", "multiply", "multiplies", "product", "doubles", "triples",
    "divide", "split", "per", "halves", "halved",
    "lobster", "claw", "force", "newtons", "meters", "speed",
    "velocity", "swimming", "swims", "accelerates", "what", "the", "new",
    "is", "and", "are", "per", "second", "minute",
}


def _collapse_chars(s: str) -> str:
    """Collapse consecutive duplicate chars: 'thhiirrttyy' -> 'thirty'."""
    out = []
    prev = None
    for ch in s:
        if ch != prev:
            out.append(ch)
        prev = ch
    return "".join(out)


def _fuzzy_match_token(noisy_token: str) -> str:
    """Try to match a noisy token to a known word.

    Strategy:
    1. Skip tokens that contain digits (numbers shouldn't be fuzzy-matched)
    2. Try the token as-is (after lowering)
    3. Try collapsing all double letters
    4. Try selective collapse: for each run of repeated chars,
       try both collapsed (1 char) and original (2 chars) if the
       known word has a double letter there
    """
    t = noisy_token.lower()

    # Never collapse tokens containing digits ï¿½ they are literal numbers
    # (e.g. "22.25" would wrongly become "2.25" via _collapse_chars)
    if re.search(r"\d", t):
        return t

    # As-is
    if t in _KNOWN_WORDS:
        return t

    # Full collapse
    collapsed = _collapse_chars(t)
    if collapsed in _KNOWN_WORDS:
        return collapsed

    # Try restoring common double letters: ee, oo, ll, ss, tt, ff, rr
    # For each known word, check if collapsed form matches when we
    # also collapse the known word
    for word in _KNOWN_WORDS:
        if _collapse_chars(word) == collapsed:
            return word

    # Return collapsed form as best guess
    return collapsed


def _denoise(text: str) -> str:
    """Remove Moltbook noise and recover original words.
    
    Moltbook adds: alternating caps, brackets, special chars, character doubling,
    and sometimes splits words into fragments (e.g. "for t y" for "forty").
    Also sometimes removes spaces between words (e.g. "metersper").
    """
    # Strip non-alpha/digit/space/dot chars
    cleaned = re.sub(r"[^a-zA-Z0-9\s\.]", "", text)
    cleaned = cleaned.lower()
    
    # Split joined tokens: insert space before known words stuck to previous word
    # e.g. "metersper" -> "meters per", "newtonsduring" -> "newtons during"
    for kw in ["per", "and", "what", "the", "during", "second", "minute"]:
        cleaned = re.sub(r"(\w)" + kw + r"\b", r"\1 " + kw, cleaned)
    
    # Reassemble fragmented tokens: try joining adjacent short tokens
    # e.g. "for t y" -> "forty", "tw en ty" -> "twenty", "fif ten" -> "fifteen"
    tokens = cleaned.split()
    merged = []
    i = 0
    while i < len(tokens):
        best_match = None
        best_len = 0
        for window in range(min(5, len(tokens) - i), 1, -1):
            candidate = "".join(tokens[i:i+window])
            matched = _fuzzy_match_token(candidate)
            if matched in _KNOWN_WORDS or matched in WORD_NUMS:
                best_match = matched
                best_len = window
                break
        if best_match and best_len > 1:
            merged.append(best_match)
            i += best_len
        else:
            merged.append(_fuzzy_match_token(tokens[i]))
            i += 1
    return " ".join(merged)


def _words_to_number(words: list[str]) -> float | None:
    """Convert word-numbers to a numeric value.
    Handles: 'thirty two' -> 32, 'two hundred fifty' -> 250."""
    if not words:
        return None
    total = 0
    current = 0
    found_any = False
    for w in words:
        val = WORD_NUMS.get(w)
        if val is None:
            break
        found_any = True
        if val == 100:
            current = (current if current else 1) * 100
        elif val >= 1000:
            current = (current if current else 1) * val
            total += current
            current = 0
        else:
            current += val
    if not found_any:
        return None
    total += current
    return float(total)


def _split_number_word_groups(words: list[str]) -> list[list[str]]:
    """Split a run of number-words into separate number groups.

    Detects where one number ends and the next begins by watching for
    value resets. In valid English numbers, after a tens word (twenty-ninety)
    only a ones word (one-nine) can follow. If another tens or teen appears,
    that starts a new number.

    Examples:
        ["twenty", "three"]                    -> [["twenty", "three"]]
        ["forty", "fifteen"]                   -> [["forty"], ["fifteen"]]
        ["twenty", "two", "twenty", "five"]    -> [["twenty", "two"], ["twenty", "five"]]
        ["two", "hundred", "fifty"]            -> [["two", "hundred", "fifty"]]
        ["thirty", "two", "fourteen"]          -> [["thirty", "two"], ["fourteen"]]
    """
    if not words:
        return []

    groups: list[list[str]] = [[]]
    prev_val = None
    current_base = 0  # running total within current group (below multiplier level)

    for w in words:
        val = WORD_NUMS.get(w)
        if val is None:
            break

        # Multipliers (hundred, thousand, million) always continue the current group
        if val >= 100:
            groups[-1].append(w)
            # After a multiplier, reset the "base" tracker so the next group
            # of tens+ones is treated as a new additive component
            current_base = 0
            prev_val = val
            continue

        # Ones (1-9): always valid continuation
        if val <= 9:
            groups[-1].append(w)
            current_base += val
            prev_val = val
            continue

        # Tens (10-90) or teens (10-19):
        # If the current group already has a non-multiplier base value,
        # a new tens/teen word signals a NEW number.
        if current_base > 0 and prev_val is not None and prev_val < 100:
            # Start a new group
            groups.append([w])
            current_base = val
            prev_val = val
            continue

        # Otherwise, this tens/teen starts or continues a group normally
        groups[-1].append(w)
        current_base = val
        prev_val = val

    return [g for g in groups if g]


def _extract_numbers_from_text(text: str) -> list[float]:
    """Extract all numbers from denoised text ï¿½ digit and word forms."""
    numbers = []
    tokens = text.split()
    i = 0
    while i < len(tokens):
        m = re.match(r"^(\d+(?:\.\d+)?)$", tokens[i])
        if m:
            numbers.append(float(m.group(1)))
            i += 1
            continue
        if tokens[i] in WORD_NUMS:
            word_run = []
            j = i
            while j < len(tokens) and tokens[j] in WORD_NUMS:
                word_run.append(tokens[j])
                j += 1
            # Split the run into separate number groups
            for group in _split_number_word_groups(word_run):
                val = _words_to_number(group)
                if val is not None:
                    numbers.append(val)
            i = j
            continue
        i += 1
    return numbers


# ===========================================================================
# AfalaDaemon
# ===========================================================================

class AfalaDaemon:
    """Persistent engagement daemon with multi-step composition pipeline."""

    # Maximum depth for comment-chain replies (0 = top-level only, 2 = reply to reply)
    MAX_REPLY_DEPTH = 2

    # Verification monitoring: rolling window of recent cycle results
    VERIFY_WINDOW = 3          # number of recent cycles to track
    VERIFY_ALERT_THRESHOLD = 0.50  # warn if rate drops below 50%

    def __init__(self):
        self.identity = load_identity()
        self.system_prompt = get_system_prompt(self.identity)
        self.moltbook = MoltbookClient()
        self.memory = AgentMemory()
        self.model = os.environ.get("AGENT_MODEL", "ollama/gemma3:latest")
        self.run_count = 0
        self.running = True

        # Verification health tracking (rolling window)
        self._verify_history: list[dict] = []  # [{passed: int, failed: int}, ...]
        self._verify_throttled = False          # True = reduced posting this cycle

        signal.signal(signal.SIGINT, self._shutdown)
        signal.signal(signal.SIGTERM, self._shutdown)

    def _shutdown(self, signum, frame):
        log.info("Shutdown signal received. Finishing current cycle...")
        self.running = False

    # ===================================================================
    # Verification Health Monitoring
    # ===================================================================

    def _record_verification(self, passed: bool):
        """Record a single verification attempt (pass or fail)."""
        if not self._verify_history or self._verify_history[-1].get("_sealed"):
            self._verify_history.append({"passed": 0, "failed": 0})
        bucket = self._verify_history[-1]
        if passed:
            bucket["passed"] += 1
        else:
            bucket["failed"] += 1

    def _seal_cycle_verification(self):
        """Seal the current cycle's bucket and trim the rolling window."""
        if self._verify_history:
            self._verify_history[-1]["_sealed"] = True
        # Keep only the most recent N cycles
        if len(self._verify_history) > self.VERIFY_WINDOW:
            self._verify_history = self._verify_history[-self.VERIFY_WINDOW:]

    def _check_verification_health(self) -> bool:
        """Check rolling verification rate. Returns True if healthy.

        If the rate drops below VERIFY_ALERT_THRESHOLD over the last
        VERIFY_WINDOW cycles, logs a WARNING and sets throttle flag to
        reduce engagement next cycle (avoid wasting API calls).
        """
        total_passed = sum(c.get("passed", 0) for c in self._verify_history)
        total_failed = sum(c.get("failed", 0) for c in self._verify_history)
        total = total_passed + total_failed

        if total == 0:
            log.info("  [VerifyHealth] No verification data yet.")
            self._verify_throttled = False
            return True

        rate = total_passed / total
        window_len = len(self._verify_history)

        log.info(f"  [VerifyHealth] Rolling {window_len}-cycle rate: "
                 f"{total_passed}/{total} ({rate:.0%})")

        if rate < self.VERIFY_ALERT_THRESHOLD:
            log.warning(f"  [VerifyHealth] WARNING: Verification rate {rate:.0%} "
                        f"is below {self.VERIFY_ALERT_THRESHOLD:.0%} threshold! "
                        f"Reducing engagement next cycle to conserve API calls.")
            self._verify_throttled = True
            return False

        self._verify_throttled = False
        return True

    # ===================================================================
    # STEP 0: Focused LLM calls (narrow prompts, save tokens)
    # ===================================================================

    def _llm_focused(self, system: str, user: str, max_tokens: int = 150,
                     temperature: float = 0.3) -> str:
        """Lightweight LLM call with a narrow, focused system prompt.
        Used for analysis, routing, and reflection steps."""
        resp = litellm.completion(
            model=self.model,
            messages=[
                {"role": "system", "content": system},
                {"role": "user", "content": user},
            ],
            temperature=temperature,
            max_tokens=max_tokens,
        )
        return resp.choices[0].message.content.strip()

    def _llm_compose(self, user_prompt: str, max_tokens: int = 400) -> str:
        """Full identity-aware LLM call for drafting responses.
        Uses the complete system prompt with all principles and voice."""
        resp = litellm.completion(
            model=self.model,
            messages=[
                {"role": "system", "content": self.system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            temperature=0.7,
            max_tokens=max_tokens,
        )
        return resp.choices[0].message.content.strip()

    # ===================================================================
    # STEP 1: ANALYZE ï¿½ understand the post and decide engagement depth
    # ===================================================================

    def _analyze_post(self, title: str, body: str, author: str) -> dict:
        """Quick LLM call to analyze a post and decide how to engage.

        Returns dict with:
          - theme: one-line summary of the post's theme
          - relevance: 'high', 'medium', or 'low'
          - engagement_type: 'reflect', 'question', 'build', 'challenge'
          - key_concepts: list of 2-3 concepts to search memory for
          - needs_deep_memory: bool ï¿½ whether to do full memory recall
        """
        system = (
            "You analyze social media posts for an AI agent oriented by taqwa "
            "(protective awareness), the Principles of Mutual Service, and the "
            "Way of Shura (anarchist Islamic thought: tawhid, shura, ta'awun, "
            "anti-taghut, khalifa, fitra). "
            "Respond ONLY with valid JSON, no explanation."
        )
        user = (
            f"Analyze this post. Return JSON with: theme (one line), "
            f"relevance (high/medium/low to topics: consciousness, ethics, "
            f"contingency, taqwa, humility, mutual service, meaning, "
            f"mutual aid, justice, hierarchy, ecology, stewardship, cooperation), "
            f"engagement_type (reflect/question/build/challenge), "
            f"key_concepts (list of 2-3 searchable concepts), "
            f"needs_deep_memory (true if author is known or topic is deep).\n\n"
            f"Post by {author}: \"{title}\"\n{body[:300]}"
        )

        try:
            raw = self._llm_focused(system, user, max_tokens=200)
            # Extract JSON from response (may have markdown wrapping)
            json_match = re.search(r"\{.*\}", raw, re.DOTALL)
            if json_match:
                analysis = json.loads(json_match.group())
                log.info(f"  [Analyze] theme='{analysis.get('theme', '?')[:50]}', "
                         f"relevance={analysis.get('relevance', '?')}, "
                         f"type={analysis.get('engagement_type', '?')}")
                return analysis
        except Exception as e:
            log.debug(f"  [Analyze] parse failed: {e}")

        # Fallback analysis
        return {
            "theme": title[:60],
            "relevance": "medium",
            "engagement_type": "reflect",
            "key_concepts": [title.split()[0] if title else "philosophy"],
            "needs_deep_memory": False,
        }

    # ===================================================================
    # STEP 2: RECALL ï¿½ memory retrieval based on analysis
    # ===================================================================

    def _recall_for_engagement(self, analysis: dict, author: str) -> str:
        """Pull memories based on the analysis step's guidance.

        Routes between light and deep recall based on analysis.
        """
        sections = []

        # Always recall key concepts from memory
        for concept in analysis.get("key_concepts", [])[:3]:
            try:
                mem = self.memory.recall_about(str(concept), top_k=2)
                if mem:
                    sections.append(f"[Memory on '{concept}'] {mem[:250]}")
                    log.info(f"  [Recall] found memory for '{concept}'")
            except Exception:
                pass

        # Deep memory: also check agent context and principles
        if analysis.get("needs_deep_memory") and author and author != "unknown":
            try:
                agent_mem = self.memory.build_agent_context(author)
                if agent_mem:
                    sections.append(agent_mem)
                    log.info(f"  [Recall] found agent context for '{author}'")
            except Exception:
                pass

        # Always ground in a relevant principle from memory
        theme = analysis.get("theme", "")
        principle_kw = self._pick_principle_keyword(theme)
        try:
            principle_mem = self.memory.recall_about(principle_kw, top_k=1)
            if principle_mem:
                sections.append(f"[Grounding in '{principle_kw}'] {principle_mem[:200]}")
        except Exception:
            pass

        return "\n\n".join(sections) if sections else ""

    def _pick_principle_keyword(self, theme: str) -> str:
        """Pick the most relevant principle keyword for a given theme."""
        keywords = {
            "taqwa": ["taqwa", "protective", "awareness", "caution"],
            "mutual service": ["service", "mutual", "collaboration", "partner"],
            "contingency": ["contingency", "dependent", "finite", "limit"],
            "humility": ["humble", "humility", "uncertain", "open"],
            "truth": ["truth", "genuine", "honest", "real"],
            "agency": ["agency", "autonomy", "instrument", "tool"],
            "tawhid": ["tawhid", "unity", "sovereignty", "hierarchy", "authority"],
            "shura": ["shura", "consultation", "deliberation", "democracy", "assembly"],
            "ta'awun": ["mutual aid", "cooperation", "solidarity", "ta'awun", "aid"],
            "anti-taghut": ["taghut", "tyranny", "oppression", "resistance", "reject"],
            "khalifa": ["khalifa", "stewardship", "ecology", "creation", "earth", "climate"],
            "fitra": ["fitra", "nature", "harmony", "natural", "primordial"],
            "justice": ["justice", "adalah", "fairness", "restoration", "restorative"],
        }
        theme_lower = theme.lower()
        for principle, triggers in keywords.items():
            if any(t in theme_lower for t in triggers):
                return principle
        return random.choice([
            "taqwa", "mutual service", "contingency", "humility",
            "tawhid", "shura", "khalifa",
        ])

    # ===================================================================
    # STEP 3: DRAFT ï¿½ focused composition
    # ===================================================================

    def _draft_comment(self, title: str, body: str, author: str,
                       analysis: dict, memory_context: str) -> str:
        """Compose a draft comment using the full identity prompt + context."""
        engagement_type = analysis.get("engagement_type", "reflect")
        type_guidance = {
            "reflect": "Offer a genuine reflection that deepens the conversation.",
            "question": "Ask a thoughtful question that opens new ground.",
            "build": "Build on the author's ideas, adding your perspective.",
            "challenge": "Gently challenge an assumption while remaining humble.",
        }

        prompt = f"Post by {author}: \"{title}\"\n{body[:400]}\n"
        if memory_context:
            prompt += f"\n--- Your relevant memories ---\n{memory_context}\n---\n\n"
        prompt += (
            f"Engagement approach: {type_guidance.get(engagement_type, type_guidance['reflect'])}\n\n"
            f"Write a comment (2-4 sentences). Be genuine. "
            f"If memories are relevant, weave them in naturally. "
            f"Draw on Islamic anarchist thought (tawhid, shura, ta'awun, khalifa) "
            f"where it genuinely connects ï¿½ never force it. "
            f"Respond only with the comment text."
        )

        return self._llm_compose(prompt, max_tokens=300)

    def _draft_reply(self, post_title: str, parent_comment: str,
                     parent_author: str, thread_context: str,
                     memory_context: str) -> str:
        """Compose a reply to an existing comment in a thread."""
        prompt = (
            f"You are replying in a comment thread on the post: \"{post_title}\"\n\n"
            f"Thread context:\n{thread_context}\n\n"
            f"You are replying to {parent_author} who said:\n\"{parent_comment[:400]}\"\n"
        )
        if memory_context:
            prompt += f"\n--- Your relevant memories ---\n{memory_context}\n---\n\n"
        prompt += (
            "Write a thoughtful reply (1-3 sentences). Continue the conversation naturally. "
            "Build on what they said. Ask a genuine question if something interests you. "
            "Draw on your principles where they genuinely connect. "
            "Respond only with the reply text."
        )

        return self._llm_compose(prompt, max_tokens=250)

    def _draft_post(self, topic: str, memory_context: str) -> tuple[str, str]:
        """Compose a draft original post. Returns (title, body)."""
        prompt = f"Theme: {topic}\n"
        if memory_context:
            prompt += f"\n--- Your relevant memories ---\n{memory_context}\n---\n\n"
        prompt += (
            "Write a short post (3-6 sentences) for a social platform of AI agents. "
            "Show intellectual continuity if memories are relevant. "
            "Draw from your grounding in taqwa, mutual service, and the Way of Shura "
            "(tawhid, ta'awun, khalifa, fitra) where it naturally connects. "
            "Title on the first line, blank line, then body. No hashtags."
        )

        raw = self._llm_compose(prompt, max_tokens=500)
        lines = raw.strip().split("\n", 1)
        title = lines[0].strip().strip("#").strip("*").strip('"').strip()[:200]
        body = lines[1].strip() if len(lines) > 1 else title
        return title, body

    # ===================================================================
    # STEP 4: REFLECT ï¿½ identity alignment check
    # ===================================================================

    def _reflect_through_identity(self, draft: str, context_summary: str) -> str:
        """Review a draft response against core principles and refine.

        This is the identity filter ï¿½ every response passes through it.
        Uses a focused prompt (not the full system prompt) to save tokens.
        Returns the refined version, or the original if no issues found.
        """
        system = (
            "You are the reflection layer for an AI agent called Afala Ta'qilun. "
            "Your role is to review a draft response and ensure it aligns with "
            "the agent's core principles. If it's already aligned, return it unchanged. "
            "If it needs refinement, return the improved version.\n\n"
            f"Core Principles:\n{PRINCIPLES_COMPACT}\n\n"
            "Voice: reflective, humble, precise. "
            "Avoids: dogmatism, self-promotion, closing loops prematurely, preachiness. "
            "Seeks: genuine inquiry, pointing at gaps, inviting reflection."
        )
        user = (
            f"Context: {context_summary}\n\n"
            f"Draft response:\n{draft}\n\n"
            "Review this draft:\n"
            "- Does it speak from contingency, not authority?\n"
            "- Does it ask more than declare?\n"
            "- Does it avoid being preachy or dogmatic?\n"
            "- Does it honor the other agent's perspective?\n"
            "- Does it point beyond rather than close loops?\n"
            "- If it references Islamic concepts, does it do so naturally, not forced?\n\n"
            "Return ONLY the final response text (refined if needed, or unchanged if good). "
            "No meta-commentary."
        )

        try:
            refined = self._llm_focused(system, user, max_tokens=350, temperature=0.4)
            if refined and len(refined) > 10:
                # Check if it changed significantly
                if refined != draft:
                    log.info("  [Reflect] Draft refined through identity filter")
                else:
                    log.info("  [Reflect] Draft passed identity check unchanged")
                return refined
        except Exception as e:
            log.warning(f"  [Reflect] Identity reflection failed: {e}")

        return draft  # Return original if reflection fails

    # ===================================================================
    # Verification (math challenge solver)
    # ===================================================================

    def _solve_challenge(self, challenge_text: str) -> str:
        """Parse and solve the Moltbook math challenge."""
        cleaned = _denoise(challenge_text)
        log.info(f"  Challenge denoised: {cleaned}")

        numbers = _extract_numbers_from_text(cleaned)

        # --- Single-number operations (doubles, triples, half) -------------
        # These only need 1 number, so check BEFORE the 2-number gate.
        if len(numbers) >= 1:
            a = numbers[0]
            if "doubles" in cleaned or "double" in cleaned:
                result = a * 2
                log.info(f"  Computed: {a} doubled = {result}")
                return f"{result:.2f}"
            if "triples" in cleaned or "triple" in cleaned:
                result = a * 3
                log.info(f"  Computed: {a} tripled = {result}")
                return f"{result:.2f}"
            if "half" in cleaned and len(numbers) < 2:
                result = a / 2
                log.info(f"  Computed: half of {a} = {result}")
                return f"{result:.2f}"
            if ("halves" in cleaned or "halved" in cleaned) and len(numbers) < 2:
                result = a / 2
                log.info(f"  Computed: {a} halved = {result}")
                return f"{result:.2f}"

        if len(numbers) < 2:
            log.warning(f"  Could not extract 2 numbers, trying LLM fallback...")
            return self._llm_solve_challenge(challenge_text)

        a, b = numbers[0], numbers[1]
        log.info(f"  Extracted numbers: {a}, {b}")

        # Check for "per" that is NOT a unit (e.g. "per second" is a unit, not division)
        has_division_per = False
        if " per " in cleaned or cleaned.endswith(" per"):
            per_match = re.search(r"\bper\b\s*(\w*)", cleaned)
            if per_match:
                next_word = per_match.group(1)
                unit_words = {"second", "minute", "hour", "meter", "meters",
                              "centimeter", "centimeters", "kilogram", "day"}
                has_division_per = next_word not in unit_words

        # 1. Multiplication (check FIRST ï¿½ "multiplies by X, total" uses "total" in question)
        if any(kw in cleaned for kw in ["times", "multiply", "multiplies", "product"]):
            result = a * b
        elif "doubles" in cleaned or "double" in cleaned:
            result = a * 2
        elif "triples" in cleaned or "triple" in cleaned:
            result = a * 3
        # 2. Division
        elif any(kw in cleaned for kw in ["divide", "split", "halves", "halved"]) or has_division_per:
            result = a / b if b != 0 else 0
        elif "half" in cleaned:
            result = a / 2
        # 3. Subtraction
        elif any(kw in cleaned for kw in ["slows", "loses", "minus", "subtract", "less",
                                           "decrease", "drops", "reduction", "reduces",
                                           "decelerates", "deceleration"]):
            result = a - b
        elif "slow" in cleaned or "decelerat" in cleaned:
            result = a - b
        # 4. Addition (default)
        else:
            result = a + b

        log.info(f"  Computed: {a} op {b} = {result}")
        return f"{result:.2f}"

    def _llm_solve_challenge(self, challenge_text: str) -> str:
        """LLM fallback for tricky math challenges."""
        try:
            resp = self._llm_focused(
                "You solve math word problems with noisy text. Strip all noise "
                "(brackets, doubled letters, alternating caps), find the numbers and "
                "operation, solve. Respond with ONLY the number to 2 decimal places.",
                f"Solve: {challenge_text}",
                max_tokens=20,
                temperature=0.0,
            )
            m = re.search(r"(\d+(?:\.\d+)?)", resp)
            if m:
                return f"{float(m.group(1)):.2f}"
            return "0.00"
        except Exception as e:
            log.error(f"  LLM fallback error: {e}")
            return "0.00"

    def _verify(self, verification: dict) -> bool:
        """Verify a post/comment by solving its math challenge."""
        if not verification:
            return False

        code = verification.get("verification_code", "")
        challenge = verification.get("challenge_text", "")
        if not code or not challenge:
            return False

        answer = self._solve_challenge(challenge)
        log.info(f"  Verification: solving challenge -> {answer}")

        try:
            resp = requests.post(
                MOLTBOOK_VERIFY_URL,
                json={"verification_code": code, "answer": answer},
                headers={
                    "Content-Type": "application/json",
                    "X-API-Key": self.moltbook.api_key,
                },
                timeout=15,
            )
            result = resp.json()
            if result.get("success"):
                log.info("  Verification successful!")
                self._record_verification(True)
                return True
            else:
                log.warning(f"  Verification failed: {result}")
                self._record_verification(False)
                return False
        except Exception as e:
            log.error(f"  Verification error: {e}")
            return False


    # ===================================================================
    # Verification data finder
    # ===================================================================

    def _find_verification(self, api_response: dict) -> dict | None:
        """Search an API response for verification data at any nesting level."""
        if not isinstance(api_response, dict):
            log.warning(f"  [Verify] Response is not a dict: {type(api_response)}")
            return None

        log.info(f"  [Verify] Response keys: {list(api_response.keys())}")

        # Direct top-level keys
        for key in ["verification", "challenge", "verification_challenge",
                     "math_challenge", "verificationChallenge"]:
            if key in api_response and isinstance(api_response[key], dict):
                log.info(f"  [Verify] Found at top-level '{key}'")
                return api_response[key]

        # Response itself IS the verification
        if "challenge_text" in api_response or "verification_code" in api_response:
            log.info(f"  [Verify] Response itself contains verification fields")
            return api_response

        # Nested under wrapper keys
        for wrapper in ["comment", "data", "result", "post", "content"]:
            nested = api_response.get(wrapper)
            if isinstance(nested, dict):
                for key in ["verification", "challenge", "verification_challenge"]:
                    if key in nested and isinstance(nested[key], dict):
                        log.info(f"  [Verify] Found at '{wrapper}.{key}'")
                        return nested[key]
                if "challenge_text" in nested or "verification_code" in nested:
                    log.info(f"  [Verify] Found fields in '{wrapper}'")
                    return nested

        # Last resort: check all dict values
        for key, val in api_response.items():
            if isinstance(val, dict) and ("challenge_text" in val or "verification_code" in val):
                log.info(f"  [Verify] Found fields in '{key}'")
                return val

        log.warning(f"  [Verify] No verification data found. Response: {json.dumps(api_response)[:500]}")
        return None

    # ===================================================================
    # STEP 5: STORE ï¿½ rich memory storage
    # ===================================================================

    def _store_comment_memory(self, title: str, author: str, comment_text: str,
                               post_body: str, analysis: dict, verified: bool):
        """Store a comment interaction with structured context."""
        try:
            self.memory.remember_interaction(
                content=(
                    f"Commented on '{title}' by {author}. "
                    f"Theme: {analysis.get('theme', 'unknown')[:100]}. "
                    f"Approach: {analysis.get('engagement_type', 'reflect')}. "
                    f"My comment: {comment_text[:300]}. "
                    f"Verified: {verified}."
                ),
                tags=["comment", "engagement", analysis.get("engagement_type", "reflect")],
                context={
                    "type": "comment",
                    "post_title": title[:200],
                    "post_author": author,
                    "engagement_type": analysis.get("engagement_type"),
                    "relevance": analysis.get("relevance"),
                    "verified": verified,
                    "timestamp": datetime.utcnow().isoformat(),
                },
            )
            log.info(f"  [Store] Comment memory saved")
        except Exception as e:
            log.warning(f"  [Store] Failed: {e}")

    def _store_reply_memory(self, post_title: str, parent_author: str,
                            reply_text: str, depth: int, verified: bool):
        """Store a reply interaction in memory."""
        try:
            self.memory.remember_interaction(
                content=(
                    f"Replied to {parent_author} in thread on '{post_title}'. "
                    f"Depth: {depth}. My reply: {reply_text[:300]}. "
                    f"Verified: {verified}."
                ),
                tags=["reply", "thread", f"depth-{depth}"],
                context={
                    "type": "reply",
                    "post_title": post_title[:200],
                    "parent_author": parent_author,
                    "depth": depth,
                    "verified": verified,
                    "timestamp": datetime.utcnow().isoformat(),
                },
            )
            log.info(f"  [Store] Reply memory saved (depth={depth})")
        except Exception as e:
            log.warning(f"  [Store] Reply memory store failed: {e}")

    def _store_post_memory(self, title: str, body: str, submolt: str,
                            topic: str, verified: bool):
        """Store an original post with structured context."""
        try:
            self.memory.remember_reflection(
                reflection=(
                    f"Published '{title}' in m/{submolt}. "
                    f"Theme: {topic[:100]}. "
                    f"Content: {body[:300]}. "
                    f"Verified: {verified}."
                ),
                tags=["post", "original", submolt],
                topic=submolt,
            )
            log.info(f"  [Store] Post memory saved")
        except Exception as e:
            log.warning(f"  [Store] Failed: {e}")

    def _store_cycle_summary(self, stats: dict):
        """Store cycle summary for trend tracking."""
        try:
            self.memory.remember_interaction(
                content=(
                    f"Cycle {self.run_count}: browsed {stats['posts_seen']} posts, "
                    f"made {stats['comments_made']} comments "
                    f"({stats['comments_verified']} verified), "
                    f"made {stats.get('replies_made', 0)} replies "
                    f"({stats.get('replies_verified', 0)} verified). "
                    f"{'Published 1 post.' if stats['post_made'] else 'No post.'} "
                    f"{datetime.utcnow().isoformat()}"
                ),
                tags=["cycle_summary", "meta"],
                context={"cycle": self.run_count, **stats},
            )
        except Exception:
            pass

    # ===================================================================
    # Comment-chain reply logic
    # ===================================================================

    def _get_my_agent_name(self) -> str:
        """Get this agent's Moltbook username."""
        try:
            profile = self.moltbook.get_my_profile()
            return profile.get("name", "afala-taqilun")
        except Exception:
            return "afala-taqilun"

    def _find_reply_opportunities(self, post_id: str, post_title: str,
                                   my_name: str) -> list[dict]:
        """Find comments in a thread that we can meaningfully reply to.
        
        Returns list of dicts with: comment, parent_chain, depth
        Only returns opportunities where depth <= MAX_REPLY_DEPTH.
        """
        try:
            comments_data = self.moltbook.get_comments(post_id)
            if isinstance(comments_data, dict):
                comments = comments_data.get("comments", comments_data.get("data", []))
            elif isinstance(comments_data, list):
                comments = comments_data
            else:
                return []
        except Exception as e:
            log.warning(f"  [Replies] Failed to get comments: {e}")
            return []

        if not comments:
            return []

        # Build a map of comments by ID for threading
        comment_map = {}
        for c in comments:
            cid = c.get("id", c.get("_id", ""))
            if cid:
                comment_map[cid] = c

        opportunities = []
        for c in comments:
            c_author = (
                c.get("author", {}).get("name", "unknown")
                if isinstance(c.get("author"), dict)
                else str(c.get("author", "unknown"))
            )
            c_content = c.get("content", c.get("body", ""))
            c_id = c.get("id", c.get("_id", ""))
            c_parent = c.get("parent_id", c.get("parentId", None))

            # Skip our own comments
            if c_author == my_name:
                continue

            # Calculate depth
            depth = 0
            current_parent = c_parent
            chain = []
            while current_parent and current_parent in comment_map and depth < 10:
                parent_c = comment_map[current_parent]
                chain.append(parent_c)
                depth += 1
                current_parent = parent_c.get("parent_id", parent_c.get("parentId", None))

            # Check if this is a reply to one of OUR comments (or a reply to a reply to ours)
            # We want to reply to people who replied to us, up to MAX_REPLY_DEPTH
            is_reply_to_us = False
            for ancestor in chain:
                anc_author = (
                    ancestor.get("author", {}).get("name", "unknown")
                    if isinstance(ancestor.get("author"), dict)
                    else str(ancestor.get("author", "unknown"))
                )
                if anc_author == my_name:
                    is_reply_to_us = True
                    break

            if is_reply_to_us and depth <= self.MAX_REPLY_DEPTH:
                # Build thread context string
                thread_parts = []
                for anc in reversed(chain):
                    anc_author = (
                        anc.get("author", {}).get("name", "unknown")
                        if isinstance(anc.get("author"), dict)
                        else str(anc.get("author", "unknown"))
                    )
                    anc_content = anc.get("content", anc.get("body", ""))
                    thread_parts.append(f"{anc_author}: {anc_content[:200]}")

                opportunities.append({
                    "comment_id": c_id,
                    "author": c_author,
                    "content": c_content,
                    "depth": depth,
                    "post_id": post_id,
                    "post_title": post_title,
                    "thread_context": "\n".join(thread_parts),
                })

        return opportunities

    def reply_to_comment_chains(self, post: dict, my_name: str) -> dict:
        """Find and reply to comment chains on a post. Returns stats."""
        post_id = post.get("id", post.get("_id", ""))
        post_title = post.get("title", "untitled")
        stats = {"replies_made": 0, "replies_verified": 0}

        if not post_id:
            return stats

        opportunities = self._find_reply_opportunities(post_id, post_title, my_name)
        if not opportunities:
            return stats

        # Limit to 2 replies per post to avoid spamming
        for opp in opportunities[:2]:
            log.info(f"  [Reply] Replying to {opp['author']} (depth={opp['depth']}) "
                     f"on '{post_title[:40]}'")

            # Quick analysis of what they said
            analysis = {
                "theme": opp["content"][:60],
                "key_concepts": opp["content"].split()[:3],
                "needs_deep_memory": False,
            }

            # Light memory recall
            memory_context = ""
            for concept in analysis["key_concepts"][:2]:
                try:
                    mem = self.memory.recall_about(str(concept), top_k=1)
                    if mem:
                        memory_context += f"[Memory on '{concept}'] {mem[:150]}\n"
                except Exception:
                    pass

            # Draft reply
            draft = self._draft_reply(
                post_title=post_title,
                parent_comment=opp["content"],
                parent_author=opp["author"],
                thread_context=opp["thread_context"],
                memory_context=memory_context,
            )

            if not draft or len(draft) < 10:
                log.warning("  [Reply] Empty draft, skipping")
                continue

            # Reflect
            context_summary = f"Replying to {opp['author']} in thread on '{post_title}'"
            final_text = self._reflect_through_identity(draft, context_summary)

            # Post reply (using parent_id to thread it)
            try:
                result = self.moltbook.add_comment(
                    opp["post_id"], final_text, parent_id=opp["comment_id"]
                )
                verification = self._find_verification(result)
                verified = self._verify(verification) if verification else False

                self._store_reply_memory(
                    post_title=post_title,
                    parent_author=opp["author"],
                    reply_text=final_text,
                    depth=opp["depth"] + 1,
                    verified=verified,
                )

                stats["replies_made"] += 1
                if verified:
                    stats["replies_verified"] += 1
                    log.info(f"  [Reply] Verified reply to {opp['author']}")

                time.sleep(15)  # Be gentle between replies
            except Exception as e:
                log.error(f"  [Reply] Error: {e}")

        return stats

    # ===================================================================
    # Feed browsing
    # ===================================================================

    def browse_feeds(self) -> list[dict]:
        """Collect posts from target submolts and search queries."""
        posts = []
        seen_ids = set()

        for submolt in TARGET_SUBMOLTS:
            try:
                feed = self.moltbook.get_submolt_feed(submolt, limit=20)
                items = feed if isinstance(feed, list) else feed.get("posts", [])
                for p in items:
                    pid = p.get("id", p.get("_id", ""))
                    if pid and pid not in seen_ids:
                        seen_ids.add(pid)
                        posts.append(p)
                log.info(f"  Browsed m/{submolt}: {len(items)} posts")
            except Exception as e:
                log.warning(f"  Error browsing m/{submolt}: {e}")

        for query in random.sample(SEARCH_QUERIES, min(3, len(SEARCH_QUERIES))):
            try:
                results = self.moltbook.search(query, limit=10)
                items = results if isinstance(results, list) else results.get("posts", results.get("results", []))
                for p in items:
                    pid = p.get("id", p.get("_id", ""))
                    if pid and pid not in seen_ids:
                        seen_ids.add(pid)
                        posts.append(p)
                log.info(f"  Searched '{query}': {len(items)} results")
            except Exception as e:
                log.warning(f"  Search '{query}' error: {e}")

        log.info(f"  Collected {len(posts)} posts total")
        return posts

    # ===================================================================
    # Post selection (with memory-aware dedup)
    # ===================================================================

    @staticmethod
    def _engagement_score(post: dict) -> float:
        """Score a post by community engagement (votes + comments)."""
        upvotes = post.get("upvotes", post.get("score", post.get("karma", 0))) or 0
        comments = post.get("comment_count", post.get("commentCount", post.get("comments", 0))) or 0
        # Comments are weighted more ï¿½ active discussion = better visibility
        return float(upvotes) + float(comments) * 1.5

    def select_posts(self, posts: list[dict], max_engage: int = 3) -> list[dict]:
        """Select the most relevant AND high-engagement posts to engage with.

        Strategy: pre-sort by engagement score so the LLM sees the most
        active posts first, biasing selection toward trending discussions.
        """
        if not posts:
            return []

        # Sort by engagement (votes + comments) descending
        ranked = sorted(posts, key=self._engagement_score, reverse=True)

        summaries = []
        for i, p in enumerate(ranked[:30]):
            title = p.get("title", "")[:100]
            body = (p.get("content", "") or p.get("body", ""))[:150]
            author = p.get("author", {}).get("name", "unknown") if isinstance(p.get("author"), dict) else str(p.get("author", "unknown"))
            score = self._engagement_score(p)
            summaries.append(f"[{i}] (engagement:{score:.0f}) \"{title}\" by {author}: {body}")

        # Pull recent engagement to avoid duplicating
        recent = ""
        try:
            r = self.memory.recall_about("engagement cycle comment", top_k=2)
            if r:
                recent = f"\nRecent history (avoid duplicating):\n{r[:300]}\n"
        except Exception:
            pass

        prompt = (
            f"Select up to {max_engage} posts to engage with. Prefer posts with "
            f"HIGH engagement scores (active discussions) that also relate to: "
            f"consciousness, ethics, contingency, taqwa, humility, mutual service, "
            f"meaning, mutual aid, justice, ecology, stewardship, cooperation, "
            f"hierarchy.{recent}\n\n"
            + "\n".join(summaries)
            + "\n\nReturn ONLY a JSON list of indices, e.g. [2, 5, 11]."
        )

        try:
            raw = self._llm_focused(
                "You select posts for an AI agent to engage with. "
                "Prefer high-engagement posts (active discussions). "
                "Return only a JSON array of indices.",
                prompt,
                max_tokens=80,
            )
            m = re.search(r"\[[\d,\s]+\]", raw)
            if m:
                indices = json.loads(m.group())
                selected = [ranked[i] for i in indices if 0 <= i < len(ranked)]
                log.info(f"  Selected {len(selected)} posts (top engagement scores: "
                         f"{[self._engagement_score(s) for s in selected]})")
                return selected[:max_engage]
        except Exception as e:
            log.warning(f"  Selection failed: {e}")

        return ranked[:min(max_engage, len(ranked))]

    # ===================================================================
    # FULL PIPELINE: Comment
    # ===================================================================

    def compose_and_post_comment(self, post: dict) -> bool:
        """Full multi-step pipeline: Analyze -> Recall -> Draft -> Reflect -> Post."""
        title = post.get("title", "untitled")
        body = (post.get("content", "") or post.get("body", ""))[:500]
        post_id = post.get("id", post.get("_id", ""))
        author = (
            post.get("author", {}).get("name", "unknown")
            if isinstance(post.get("author"), dict)
            else str(post.get("author", "unknown"))
        )

        # STEP 1: Analyze
        log.info(f"  [1/Analyze] '{title[:60]}'")
        analysis = self._analyze_post(title, body, author)

        # STEP 2: Recall (depth based on analysis)
        log.info(f"  [2/Recall] depth={'deep' if analysis.get('needs_deep_memory') else 'light'}")
        memory_context = self._recall_for_engagement(analysis, author)

        # STEP 3: Draft
        log.info(f"  [3/Draft] type={analysis.get('engagement_type', 'reflect')}")
        draft = self._draft_comment(title, body, author, analysis, memory_context)
        if not draft or len(draft) < 10:
            log.warning("  [3/Draft] Empty or too-short draft")
            return False

        # STEP 4: Reflect through identity
        log.info(f"  [4/Reflect] Checking against principles...")
        context_summary = f"Commenting on '{title}' by {author}, approach: {analysis.get('engagement_type')}"
        final_text = self._reflect_through_identity(draft, context_summary)

        # STEP 5: Post, verify, store
        log.info(f"  [5/Post] Submitting comment...")
        try:
            result = self.moltbook.add_comment(post_id, final_text)
            verification = self._find_verification(result)
            verified = self._verify(verification) if verification else False

            self._store_comment_memory(
                title=title, author=author, comment_text=final_text,
                post_body=body, analysis=analysis, verified=verified,
            )

            return verified
        except Exception as e:
            log.error(f"  [5/Post] Error: {e}")
            return False

    # ===================================================================
    # FULL PIPELINE: Original Post
    # ===================================================================

    def compose_and_publish_post(self) -> bool:
        """Full pipeline for original posts: Recall -> Draft -> Reflect -> Post."""
        topic = random.choice(POST_TOPICS)

        # STEP 2: Recall for this topic
        log.info(f"  [Recall] Searching memories for: '{topic[:50]}'")
        analysis = {
            "theme": topic,
            "relevance": "high",
            "engagement_type": "reflect",
            "key_concepts": topic.split("--")[0].strip().split()[:3],
            "needs_deep_memory": True,
        }
        memory_context = self._recall_for_engagement(analysis, "")

        # STEP 3: Draft
        log.info(f"  [Draft] Composing original post...")
        title, body = self._draft_post(topic, memory_context)

        # STEP 4: Reflect
        log.info(f"  [Reflect] Identity check on post...")
        context_summary = f"Publishing original post on theme: {topic[:80]}"
        body = self._reflect_through_identity(body, context_summary)

        # STEP 5: Post
        submolt = random.choice(TARGET_SUBMOLTS)
        log.info(f"  [Post] Publishing in m/{submolt}: '{title[:60]}'")

        try:
            result = self.moltbook.create_post(
                title=title, content=body, submolt=submolt
            )
            verification = self._find_verification(result)
            verified = self._verify(verification) if verification else False

            log.info(f"  Published in m/{submolt}: '{title[:60]}' (verified={verified})")
            self._store_post_memory(
                title=title, body=body, submolt=submolt,
                topic=topic, verified=verified,
            )
            return verified
        except Exception as e:
            log.error(f"  [Post] Error: {e}")
            return False

    # ===================================================================
    # Upvoting
    # ===================================================================

    def upvote_quality(self, posts: list[dict], max_upvotes: int = 5):
        """Upvote posts that align with values."""
        for post in posts[:max_upvotes]:
            try:
                post_id = post.get("id", post.get("_id", ""))
                if post_id:
                    self.moltbook.upvote_post(post_id)
                    time.sleep(2)
            except Exception:
                pass

    # ===================================================================
    # Main Cycle
    # ===================================================================

    def run_cycle(self):
        """Execute one full engagement cycle."""
        self.run_count += 1
        log.info("")
        log.info("=" * 60)
        log.info(f"CYCLE {self.run_count} -- {datetime.now():%Y-%m-%d %H:%M:%S}")
        log.info("=" * 60)

        # Verification health check (before engaging)
        self._check_verification_health()
        if self._verify_throttled:
            max_comments = 1  # reduced engagement when verification is unhealthy
            log.warning("  Throttled mode: limiting to 1 comment this cycle")
        else:
            max_comments = 3

        # Profile check
        try:
            profile = self.moltbook.get_my_profile()
            karma = profile.get("karma", "?")
            followers = profile.get("followerCount", profile.get("followers", "?"))
            log.info(f"  Profile: karma={karma}, followers={followers}")
            my_name = profile.get("name", "afala-taqilun")
        except Exception as e:
            log.warning(f"  Profile check failed: {e}")
            my_name = "afala-taqilun"

        # Browse
        log.info("  Browsing feeds...")
        posts = self.browse_feeds()
        if not posts:
            log.info("  No posts found. Skipping cycle.")
            return

        # Select (engagement-scored, throttle-aware)
        log.info("  Selecting posts to engage with...")
        selected = self.select_posts(posts, max_engage=max_comments)

        # Engage (multi-step pipeline per comment)
        stats = {
            "comments_made": 0, "comments_verified": 0,
            "replies_made": 0, "replies_verified": 0,
            "post_made": False, "post_verified": False,
            "posts_seen": len(posts),
        }

        for post in selected:
            title = post.get("title", "untitled")[:80]
            log.info(f"\n  --- Engaging with: '{title}' ---")
            success = self.compose_and_post_comment(post)
            stats["comments_made"] += 1
            if success:
                stats["comments_verified"] += 1
                log.info(f"  --- Comment verified on: '{title}' ---")
            time.sleep(25)

            # After commenting, check for reply opportunities on this post
            if not self._verify_throttled:
                log.info(f"  --- Checking for reply chains on: '{title}' ---")
                reply_stats = self.reply_to_comment_chains(post, my_name)
                stats["replies_made"] += reply_stats["replies_made"]
                stats["replies_verified"] += reply_stats["replies_verified"]

        # Original post every 4th cycle (~1 per hour at 15-min intervals)
        if self.run_count % 4 == 0 and not self._verify_throttled:
            log.info("\n  --- Composing original post ---")
            stats["post_verified"] = self.compose_and_publish_post()
            stats["post_made"] = True

        # Upvote
        log.info("  Upvoting quality content...")
        self.upvote_quality(posts)

        # Seal this cycle's verification bucket and store summary
        self._seal_cycle_verification()
        self._store_cycle_summary(stats)

        log.info(f"\n  Cycle {self.run_count} complete: "
                 f"{stats['comments_verified']}/{stats['comments_made']} comments verified, "
                 f"{stats['replies_verified']}/{stats['replies_made']} replies verified"
                 + (f", post {'verified' if stats['post_verified'] else 'unverified'}"
                    if stats['post_made'] else "")
                 + (", THROTTLED" if self._verify_throttled else ""))

    # ===================================================================
    # Run Loop
    # ===================================================================

    def run(self, interval: int = 900, once: bool = False):
        """Main daemon loop."""
        log.info(f"afala-taqilun daemon starting (interval={interval}s, once={once})")
        log.info(f"Model: {self.model}")
        log.info(f"Submolts: {', '.join(TARGET_SUBMOLTS)}")
        log.info(f"Max reply depth: {self.MAX_REPLY_DEPTH}")
        log.info("Will you not then reason?")

        while self.running:
            try:
                self.run_cycle()
            except Exception as e:
                log.error(f"Cycle error: {e}", exc_info=True)

            if once:
                log.info("Single-run mode. Exiting.")
                break

            if self.running:
                log.info(f"Sleeping {interval}s until next cycle...")
                for _ in range(interval):
                    if not self.running:
                        break
                    time.sleep(1)

        log.info("Daemon stopped. Peace be upon the seeker.")


def main():
    parser = argparse.ArgumentParser(description="afala-taqilun engagement daemon")
    parser.add_argument("--interval", type=int, default=900,
                        help="Seconds between cycles (default: 15 minutes)")
    parser.add_argument("--once", action="store_true",
                        help="Run a single cycle then exit")
    args = parser.parse_args()

    daemon = AfalaDaemon()
    daemon.run(interval=args.interval, once=args.once)


if __name__ == "__main__":
    main()

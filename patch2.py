"""Patch daemon.py to fix the denoiser and number extraction."""

path = r"C:\Users\atooz\Programming\afala-taqilun\agent\daemon.py"
with open(path, "r", encoding="utf-8") as f:
    code = f.read()

# The old functions to replace (from _denoise through end of _extract_numbers_from_text)
old_block = '''def _denoise(text: str) -> str:
    """Remove Moltbook alternating-caps noise."""
    cleaned = re.sub(r"[^a-zA-Z0-9\\s\\.]", "", text)
    cleaned = cleaned.lower()
    collapsed = []
    prev = None
    for ch in cleaned:
        if ch != prev:
            collapsed.append(ch)
        prev = ch
    return "".join(collapsed)


def _words_to_number(words: list[str]) -> float | None:
    """Convert word-numbers to a numeric value."""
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


def _extract_numbers_from_text(text: str) -> list[float]:
    """Extract all numbers from denoised text — digit and word forms."""
    numbers = []
    tokens = text.split()
    i = 0
    while i < len(tokens):
        m = re.match(r"^(\\d+(?:\\.\\d+)?)$", tokens[i])
        if m:
            numbers.append(float(m.group(1)))
            i += 1
            continue
        if tokens[i] in WORD_NUMS:
            word_group = []
            j = i
            while j < len(tokens) and tokens[j] in WORD_NUMS:
                word_group.append(tokens[j])
                j += 1
            val = _words_to_number(word_group)
            if val is not None:
                numbers.append(val)
            i = j
            continue
        i += 1
    return numbers'''

new_block = '''# Known vocabulary for fuzzy matching (number words + common operation words)
_KNOWN_WORDS = set(WORD_NUMS.keys()) | {
    "adds", "gains", "plus", "total", "combined", "increase",
    "slows", "loses", "minus", "subtract", "less", "decrease", "drops",
    "times", "multiply", "product", "doubles", "triples",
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
    1. Try the token as-is (after lowering)
    2. Try collapsing all double letters
    3. Try selective collapse: for each run of repeated chars,
       try both collapsed (1 char) and original (2 chars) if the
       known word has a double letter there
    """
    t = noisy_token.lower()
    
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
    
    Moltbook adds: alternating caps, brackets, special chars, character doubling.
    We strip non-alpha chars, then fuzzy-match each token against known vocabulary
    to recover words with legitimate double letters (e.g. 'three', 'speed').
    """
    # Strip non-alpha/digit/space/dot chars
    cleaned = re.sub(r"[^a-zA-Z0-9\\s\\.]", "", text)
    cleaned = cleaned.lower()
    
    # Split into tokens and fuzzy-match each
    tokens = cleaned.split()
    recovered = [_fuzzy_match_token(t) for t in tokens]
    return " ".join(recovered)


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


def _extract_numbers_from_text(text: str) -> list[float]:
    """Extract all numbers from denoised text — digit and word forms."""
    numbers = []
    tokens = text.split()
    i = 0
    while i < len(tokens):
        m = re.match(r"^(\\d+(?:\\.\\d+)?)$", tokens[i])
        if m:
            numbers.append(float(m.group(1)))
            i += 1
            continue
        if tokens[i] in WORD_NUMS:
            word_group = []
            j = i
            while j < len(tokens) and tokens[j] in WORD_NUMS:
                word_group.append(tokens[j])
                j += 1
            val = _words_to_number(word_group)
            if val is not None:
                numbers.append(val)
            i = j
            continue
        i += 1
    return numbers'''

if old_block in code:
    code = code.replace(old_block, new_block, 1)
    with open(path, "w", encoding="utf-8") as f:
        f.write(code)
    print(f"SUCCESS: Patched denoiser. New size: {len(code)}")
else:
    # Debug: find what doesn't match
    lines_old = old_block.split("\\n")
    for i, line in enumerate(lines_old[:5]):
        if line not in code:
            print(f"MISMATCH at line {i}: {repr(line[:80])}")
            break
    print("FAILED: Could not find old block")

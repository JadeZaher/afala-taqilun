"""Quick test of the challenge solver logic — no heavy imports."""
import re

# Copy the exact code from daemon.py to test in isolation
WORD_NUMS = {
    "zero": 0, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5,
    "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10,
    "eleven": 11, "twelve": 12, "thirteen": 13, "fourteen": 14,
    "fifteen": 15, "sixteen": 16, "seventeen": 17, "eighteen": 18,
    "nineteen": 19, "twenty": 20, "thirty": 30, "forty": 40,
    "fifty": 50, "sixty": 60, "seventy": 70, "eighty": 80, "ninety": 90,
    "hundred": 100, "thousand": 1000, "million": 1000000,
}

_KNOWN_WORDS = set(WORD_NUMS.keys()) | {
    "adds", "gains", "plus", "total", "combined", "increase", "accelerates",
    "slows", "loses", "minus", "subtract", "less", "decrease", "drops",
    "reduction", "reduces", "decelerates", "deceleration",
    "times", "multiply", "multiplies", "product", "doubles", "triples",
    "divide", "split", "per", "halves", "halved",
    "lobster", "claw", "force", "newtons", "notons", "meters", "speed",
    "velocity", "swimming", "swims", "what", "the", "new",
    "is", "and", "are", "per", "second", "minute", "hour",
    "centimeters", "during", "molting", "exerts", "strikes", "burst",
}

def _collapse_chars(s):
    out = []
    prev = None
    for ch in s:
        if ch != prev:
            out.append(ch)
        prev = ch
    return "".join(out)

def _fuzzy_match_token(noisy_token):
    t = noisy_token.lower()
    if t in _KNOWN_WORDS:
        return t
    collapsed = _collapse_chars(t)
    if collapsed in _KNOWN_WORDS:
        return collapsed
    for word in _KNOWN_WORDS:
        if _collapse_chars(word) == collapsed:
            return word
    return collapsed

def _denoise(text):
    cleaned = re.sub(r"[^a-zA-Z0-9\s\.]", "", text)
    cleaned = cleaned.lower()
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

def _words_to_number(words):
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

def _extract_numbers_from_text(text):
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
    return numbers

def solve(cleaned):
    numbers = _extract_numbers_from_text(cleaned)
    if len(numbers) < 2:
        return None, numbers
    a, b = numbers[0], numbers[1]
    
    has_division_per = False
    if "per" in cleaned:
        per_match = re.search(r"\bper\b\s*(\w*)", cleaned)
        if per_match:
            next_word = per_match.group(1)
            unit_words = {"second", "minute", "hour", "meter", "meters",
                          "centimeter", "centimeters", "kilogram", "day"}
            has_division_per = next_word not in unit_words

    if any(kw in cleaned for kw in ["times", "multiply", "multiplies", "product"]):
        result = a * b
    elif "doubles" in cleaned or "double" in cleaned:
        result = a * 2
    elif "triples" in cleaned or "triple" in cleaned:
        result = a * 3
    elif any(kw in cleaned for kw in ["divide", "split", "halves", "halved"]) or has_division_per:
        result = a / b if b != 0 else 0
    elif "half" in cleaned:
        result = a / 2
    elif any(kw in cleaned for kw in ["slows", "loses", "minus", "subtract", "less",
                                       "decrease", "drops", "reduction", "reduces",
                                       "decelerates", "deceleration"]):
        result = a - b
    elif "slow" in cleaned or "decelerat" in cleaned:
        result = a - b
    else:
        result = a + b
    
    return result, numbers

# ============ TEST CASES FROM REAL FAILURES ============
print("=" * 60)
tests = [
    # (raw challenge text from log, expected answer)
    ("a lobster swims like um swims at twenty three meters per second seven reduction whats new speed",
     16.0, "subtraction: 'reduction' keyword, 'per second' is unit not division"),
    ("a lobster swims at twenty three centimeters per second and accelerates by seven whats the n ew speed",
     30.0, "addition: 'accelerates' means speed increase, 'per second' is unit"),
    ("a lobs ters claw exer ts sixteen neutons and du ring dominance lunge it multiplies force by three what is the total force",
     48.0, "multiplication: 'multiplies' takes priority over 'total'"),
    ("a lo bs ter c la w ex erts for t y notons and then gains fif ten dur ing mo lt in g what is the tot al for ce",
     55.0, "addition: fragmented 'forty' and 'fifteen', gains = addition"),
    ("a lo bs ter lxobqstwer c la w f or ce is tw en ty s ix notons and um sec ond c la w a ds fourteen notons wh at is total f or ce",
     40.0, "addition: fragmented 'twenty six' + 'fourteen'"),
    # Successful cases that should still work
    ("a lobster clawum exerts thirty two newtons and another claw adds fourteen how much total",
     46.0, "addition: 'adds' keyword"),
    ("a lobster claw exerts forty notons and molting adds twenty five notons what is the total force",
     65.0, "addition: 'adds' keyword"),
    ("a lobster swims at twenty three meters per second and gains seven cmeters per second what is the new speed",
     30.0, "addition: 'gains' keyword, 'per second' is unit"),
]

passed = 0
failed = 0
for raw, expected, desc in tests:
    cleaned = _denoise(raw)
    result, nums = solve(cleaned)
    status = "PASS" if result == expected else "FAIL"
    if status == "PASS":
        passed += 1
    else:
        failed += 1
    print(f"\n[{status}] {desc}")
    print(f"  Raw:      {raw[:80]}...")
    print(f"  Denoised: {cleaned}")
    print(f"  Numbers:  {nums}")
    print(f"  Got: {result}, Expected: {expected}")

print(f"\n{'=' * 60}")
print(f"Results: {passed} passed, {failed} failed out of {len(tests)}")

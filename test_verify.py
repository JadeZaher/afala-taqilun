"""Diagnostic script to test the full comment + verification flow.
Run: python test_verify.py
"""
import json
import os
import re
import requests

API_KEY = os.environ.get("MOLTBOOK_API_KEY", "moltbook_sk_Cn7a-s3RCFP_rdf2vSQIbuN528cRUYL-")
BASE = "https://www.moltbook.com/api/v1"
HEADERS = {"Content-Type": "application/json", "X-API-Key": API_KEY}

print("=" * 60)
print("afala-taqilun verification diagnostic")
print("=" * 60)

# Step 1: Get a post to comment on
print("\n[1] Fetching a post from m/philosophy...")
try:
    r = requests.get(f"{BASE}/submolts/philosophy/feed?sort=new", headers=HEADERS, timeout=15)
    print(f"    Status: {r.status_code}")
    data = r.json()
    
    posts = data if isinstance(data, list) else data.get("posts", [])
    if not posts:
        print("    No posts found! Raw response:")
        print(f"    {json.dumps(data, indent=2)[:500]}")
        exit(1)
    
    post = posts[0]
    post_id = post.get("id", post.get("_id"))
    print(f"    Post: '{post.get('title', '?')[:60]}' (id={post_id})")
except Exception as e:
    print(f"    ERROR: {e}")
    exit(1)

# Step 2: Post a comment and capture FULL response
print("\n[2] Posting test comment...")
comment = "Testing verification flow — a brief diagnostic comment."
try:
    r = requests.post(
        f"{BASE}/posts/{post_id}/comments",
        headers=HEADERS,
        json={"content": comment},
        timeout=15,
    )
    print(f"    Status: {r.status_code}")
    result = r.json()
    print(f"    FULL RESPONSE KEYS: {list(result.keys())}")
    print(f"    FULL RESPONSE:")
    print(json.dumps(result, indent=2)[:2000])
except Exception as e:
    print(f"    ERROR: {e}")
    exit(1)

# Step 3: Find verification data
print("\n[3] Looking for verification data...")
verification = None

# Check common key locations
for key in ["verification", "challenge", "verification_challenge", "math_challenge"]:
    if key in result:
        verification = result[key]
        print(f"    Found at top-level key: '{key}'")
        break

# Check nested in comment/data
if not verification:
    for wrapper in ["comment", "data", "result"]:
        if wrapper in result and isinstance(result[wrapper], dict):
            for key in ["verification", "challenge", "verification_challenge"]:
                if key in result[wrapper]:
                    verification = result[wrapper][key]
                    print(f"    Found at '{wrapper}.{key}'")
                    break

if not verification:
    print("    NOT FOUND! Verification data not in response.")
    print("    This means comments may not require verification, OR")
    print("    the verification data is at an unexpected location.")
    exit(0)

print(f"    Verification data: {json.dumps(verification, indent=2)[:500]}")

# Step 4: Try to solve and verify
print("\n[4] Solving challenge...")
challenge = verification.get("challenge_text", verification.get("challenge", ""))
code = verification.get("verification_code", verification.get("code", ""))

print(f"    Challenge: {challenge[:200]}")
print(f"    Code: {code}")

# Denoise
cleaned = re.sub(r"[^a-zA-Z0-9\s\.]", "", challenge).lower()
collapsed = []
prev = None
for ch in cleaned:
    if ch != prev:
        collapsed.append(ch)
    prev = ch
denoised = "".join(collapsed)
print(f"    Denoised: {denoised}")

# Extract numbers (digit form)
numbers = re.findall(r'\b(\d+(?:\.\d+)?)\b', denoised)
print(f"    Digit numbers found: {numbers}")

# Word numbers
WORD_NUMS = {
    "zero": 0, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5,
    "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10,
    "eleven": 11, "twelve": 12, "thirteen": 13, "fourteen": 14,
    "fifteen": 15, "sixteen": 16, "seventeen": 17, "eighteen": 18,
    "nineteen": 19, "twenty": 20, "thirty": 30, "forty": 40,
    "fifty": 50, "sixty": 60, "seventy": 70, "eighty": 80, "ninety": 90,
    "hundred": 100, "thousand": 1000,
}
tokens = denoised.split()
word_nums = [t for t in tokens if t in WORD_NUMS]
print(f"    Word numbers found: {word_nums}")

# Step 5: Verify
if code:
    answer = input("    Enter answer (or press enter to skip): ").strip()
    if answer:
        print(f"\n[5] Verifying with answer: {answer}")
        r = requests.post(
            f"{BASE}/verify",
            headers=HEADERS,
            json={"verification_code": code, "answer": answer},
            timeout=15,
        )
        print(f"    Status: {r.status_code}")
        print(f"    Response: {r.json()}")

print("\nDone.")

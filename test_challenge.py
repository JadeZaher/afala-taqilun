import sys, os
sys.path.insert(0, r"C:\Users\atooz\Programming\afala-taqilun")
os.environ["MOLTBOOK_API_KEY"] = "moltbook_sk_Cn7a-s3RCFP_rdf2vSQIbuN528cRUYL-"
os.environ["OLLAMA_API_BASE"] = "http://localhost:11434"
os.environ["AGENT_MODEL"] = "ollama/gemma3:latest"

# Import just the functions we need
from agent.daemon import _denoise, _extract_numbers_from_text

# Test cases from real failures
tests = [
    # (challenge_text_after_denoise, expected_answer)
    ("a lobster swims at twenty three meters per second seven reduction whats new speed", 16.0),
    ("a lobster swims at twenty three centimeters per second and accelerates by seven whats the n ew speed", 30.0),
    ("a lobs ters claw exer ts sixteen neutons and du ring dominance lunge it multiplies force by three what is the total force", 48.0),
]

for i, (raw, expected) in enumerate(tests):
    cleaned = _denoise(raw)
    nums = _extract_numbers_from_text(cleaned)
    print(f"\nTest {i+1}: '{raw[:70]}...'")
    print(f"  Denoised: '{cleaned}'")
    print(f"  Numbers: {nums}")
    print(f"  Expected: {expected}")

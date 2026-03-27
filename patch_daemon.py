"""Patch daemon.py to fix verification flow."""
import re

path = r"C:\Users\atooz\Programming\afala-taqilun\agent\daemon.py"
with open(path, "r", encoding="utf-8") as f:
    code = f.read()

# 1. Add _find_verification helper before "STEP 5: STORE"
find_verification_method = '''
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
                log.info(f"  [Verify] Found at top-level \\'{key}\\'")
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
                        log.info(f"  [Verify] Found at \\'{wrapper}.{key}\\'")
                        return nested[key]
                if "challenge_text" in nested or "verification_code" in nested:
                    log.info(f"  [Verify] Found fields in \\'{wrapper}\\'")
                    return nested

        # Last resort: check all dict values
        for key, val in api_response.items():
            if isinstance(val, dict) and ("challenge_text" in val or "verification_code" in val):
                log.info(f"  [Verify] Found fields in \\'{key}\\'")
                return val

        log.warning(f"  [Verify] No verification data found. Response: {json.dumps(api_response)[:500]}")
        return None

'''

marker = "    # ===================================================================\n    # STEP 5: STORE"
if marker in code:
    code = code.replace(marker, find_verification_method + marker, 1)
    print("Inserted _find_verification method")
else:
    print("ERROR: Could not find STEP 5 marker")

# 2. Replace verification lookups in comment posting
old_comment = 'result.get("verification") if isinstance(result, dict) else None\n            verified = self._verify(verification) if verification else True'
new_comment = 'self._find_verification(result)\n            verified = self._verify(verification) if verification else False'
count = code.count(old_comment)
code = code.replace(old_comment, new_comment)
print(f"Replaced {count} verification lookups")

with open(path, "w", encoding="utf-8") as f:
    f.write(code)

print(f"Done. New size: {len(code)} bytes")

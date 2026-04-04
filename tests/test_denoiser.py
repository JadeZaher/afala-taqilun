"""
Tests for _denoise() — the text cleanup pipeline.

Covers:
  - Basic noise removal (brackets, special chars, caps)
  - Character doubling recovery (thhiirrttyy -> thirty)
  - Fragment reassembly (for t y -> forty, tw en ty -> twenty)
  - Stuck-token splitting (metersper -> meters per)
  - Heavy multi-type noise combinations
  - Decimal number preservation through denoising
  - Real challenge strings from daemon logs
"""

from agent.daemon import _denoise, _fuzzy_match_token, _collapse_chars


# ── Collapse Chars ──────────────────────────────────────────────────────

class TestCollapseChars:
    def test_basic_doubles(self):
        assert _collapse_chars("thhiirrttyy") == "thirty"

    def test_no_doubles(self):
        assert _collapse_chars("speed") == "sped"
        # NOTE: this collapses the legitimate 'ee' — expected behavior,
        # _fuzzy_match_token handles restoring it via cross-match

    def test_triple_chars(self):
        assert _collapse_chars("aaabbb") == "ab"

    def test_empty(self):
        assert _collapse_chars("") == ""

    def test_single_char(self):
        assert _collapse_chars("a") == "a"


# ── Fuzzy Match Token ──────────────────────────────────────────────────

class TestFuzzyMatchToken:
    def test_exact_match(self):
        assert _fuzzy_match_token("forty") == "forty"

    def test_doubled_chars(self):
        assert _fuzzy_match_token("ffoorrttyy") == "forty"

    def test_speed_with_doubles(self):
        """Words with legitimate double letters (speed -> ee) should recover."""
        assert _fuzzy_match_token("sppeed") == "speed"

    def test_unknown_word_returns_collapsed(self):
        result = _fuzzy_match_token("xyzxyz")
        assert result == _collapse_chars("xyzxyz")

    def test_lobster_noisy(self):
        assert _fuzzy_match_token("llobbsteerr") == "lobster"

    def test_newtons_noisy(self):
        assert _fuzzy_match_token("nneewwttoonnss") == "newtons"


# ── Denoise: Basic Cleanup ─────────────────────────────────────────────

class TestDenoiseBasic:
    def test_strip_brackets(self):
        result = _denoise("[lobster] claw force")
        assert "lobster" in result
        assert "[" not in result

    def test_strip_special_chars(self):
        result = _denoise("lo$bst#er cl@aw")
        assert "lobster" in result
        assert "$" not in result

    def test_lowercase(self):
        result = _denoise("LOBSTER CLAW FORCE")
        assert result == result.lower()

    def test_preserve_digits(self):
        result = _denoise("force is 23 newtons")
        assert "23" in result

    def test_preserve_decimal_digits(self):
        """Digit decimals like 22.25 should survive denoising."""
        result = _denoise("force is 22.25 newtons")
        assert "22.25" in result


# ── Denoise: Fragment Reassembly ───────────────────────────────────────

class TestDenoiseFragments:
    def test_forty_fragmented(self):
        result = _denoise("for t y newtons")
        assert "forty" in result

    def test_twenty_fragmented(self):
        result = _denoise("tw en ty meters")
        assert "twenty" in result

    def test_fifteen_fragmented(self):
        result = _denoise("fif ten lobsters")
        assert "fifteen" in result

    def test_thirty_fragmented(self):
        result = _denoise("th ir ty claw")
        assert "thirty" in result

    def test_lobster_fragmented(self):
        result = _denoise("a lo bs ter swims")
        assert "lobster" in result

    def test_multiply_fragmented(self):
        result = _denoise("mul ti ply the forces")
        assert "multiply" in result


# ── Denoise: Stuck Token Splitting ─────────────────────────────────────

class TestDenoiseStuckTokens:
    def test_metersper(self):
        result = _denoise("metersper second")
        assert "meters" in result
        assert "per" in result

    def test_newtonsduring(self):
        result = _denoise("newtonsduring the test")
        assert "newtons" in result

    def test_velocityand(self):
        result = _denoise("velocityand speed")
        assert "velocity" in result
        assert "and" in result


# ── Denoise: Real Challenge Strings from Logs ──────────────────────────

class TestDenoiseRealChallenges:
    def test_log_challenge_1(self):
        """From daemon log: combined velocity challenge."""
        raw = ("a l obers swims in water lixobqster velawcite at twenty "
               "three centimeters per second um anhother l ober swims up "
               "by seven how much is t heir combined velocity")
        result = _denoise(raw)
        assert "twenty" in result
        assert "three" in result
        assert "seven" in result
        assert "combined" in result

    def test_log_challenge_2(self):
        """From daemon log: product of forces challenge."""
        raw = ("a lobsters claws pul at the same time the first claw exerts "
               "twenty three newtons and the second claw is said to be "
               "multiplied by four newtons what is the product of the forces "
               "lo.b st er lobster um uh lxobqstwer")
        result = _denoise(raw)
        assert "twenty" in result
        assert "three" in result
        assert "four" in result
        assert "product" in result

    def test_log_challenge_3_ambiguous_decimal(self):
        """From daemon log: the failing challenge with ambiguous numbers.

        'thirty two newtons and t her rival claw hits with twenty two twenty five'
        The intended reading might be 32 + 22.25 = 54.25, but the denoiser
        has no way to detect '22.25' from 'twenty two twenty five'.

        This test documents the CURRENT behavior (which produces wrong output)
        so we can track when a fix resolves it.
        """
        raw = ("a lobster swims lobster like but the claw force is thirty two "
               "newtons and t her rival claw hits with twenty two twenty five "
               "how much total force um")
        result = _denoise(raw)
        # The denoiser should at minimum recover the number words
        assert "thirty" in result
        assert "two" in result
        assert "twenty" in result

    def test_heavy_noise_combination(self):
        """Multiple noise types combined: brackets, doubles, fragments, special chars."""
        raw = "[a] lo$bs#ter c!la@w ex%%erts ffoorrttyy n&ew*tons"
        result = _denoise(raw)
        assert "lobster" in result
        assert "forty" in result

    def test_decimal_in_noisy_context(self):
        """BUG CASE: Decimal numbers written as words should ideally be parsed.

        'twenty two point five' or '22.5' should both survive.
        Currently 'twenty two point five' won't produce 22.5 since 'point'
        isn't in WORD_NUMS or _KNOWN_WORDS.
        """
        # Digit form should survive
        result_digits = _denoise("the force is 22.5 newtons")
        assert "22.5" in result_digits

        # Word form — 'point' is NOT in vocabulary, so this will break apart
        result_words = _denoise("the force is twenty two point five newtons")
        # This test documents current (broken) behavior:
        # 'point' will not be recognized and will disrupt number grouping
        assert "twenty" in result_words
        assert "two" in result_words
        # 'point' and 'five' likely won't form 22.5 — this is the known gap


# ── Denoise: Edge Cases ────────────────────────────────────────────────

class TestDenoiseEdgeCases:
    def test_empty_string(self):
        assert _denoise("") == ""

    def test_only_noise(self):
        result = _denoise("[!@#$%^&*()]")
        assert result.strip() == ""

    def test_single_number_word(self):
        result = _denoise("forty")
        assert "forty" in result

    def test_all_digits(self):
        result = _denoise("23 plus 7")
        assert "23" in result
        assert "7" in result

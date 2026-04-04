"""
Tests for _words_to_number() and _extract_numbers_from_text().

Covers:
  - Single word numbers (five, forty, hundred)
  - Multi-word numbers (twenty three, two hundred fifty)
  - Multiplier words (hundred, thousand)
  - Digit-form extraction (23, 32.5)
  - Mixed digit + word extraction
  - Edge cases: no numbers, single number, decimals in word form
  - BUG CASE: 'twenty two twenty five' ambiguity (22 + 25 vs 22.25)
"""

from agent.daemon import _words_to_number, _extract_numbers_from_text


# ── Words to Number ────────────────────────────────────────────────────

class TestWordsToNumber:
    def test_single_digit(self):
        assert _words_to_number(["five"]) == 5.0

    def test_teen(self):
        assert _words_to_number(["fifteen"]) == 15.0

    def test_tens(self):
        assert _words_to_number(["forty"]) == 40.0

    def test_compound(self):
        """twenty three -> 23"""
        assert _words_to_number(["twenty", "three"]) == 23.0

    def test_hundred(self):
        assert _words_to_number(["two", "hundred"]) == 200.0

    def test_hundred_compound(self):
        """two hundred fifty -> 250"""
        assert _words_to_number(["two", "hundred", "fifty"]) == 250.0

    def test_thousand(self):
        assert _words_to_number(["three", "thousand"]) == 3000.0

    def test_thousand_compound(self):
        """three thousand two hundred -> 3200"""
        assert _words_to_number(["three", "thousand", "two", "hundred"]) == 3200.0

    def test_zero(self):
        assert _words_to_number(["zero"]) == 0.0

    def test_empty(self):
        assert _words_to_number([]) is None

    def test_non_number_word(self):
        assert _words_to_number(["lobster"]) is None

    def test_hundred_alone(self):
        """'hundred' without preceding number = 100"""
        assert _words_to_number(["hundred"]) == 100.0


# ── Extract Numbers from Text ──────────────────────────────────────────

class TestExtractNumbers:
    def test_two_digit_numbers(self):
        numbers = _extract_numbers_from_text("force is 23 newtons and 7 more")
        assert numbers == [23.0, 7.0]

    def test_decimal_digit(self):
        numbers = _extract_numbers_from_text("velocity is 22.5 meters per second")
        assert numbers == [22.5]

    def test_word_numbers(self):
        numbers = _extract_numbers_from_text("twenty three newtons and seven more")
        assert numbers == [23.0, 7.0]

    def test_mixed_digit_and_word(self):
        numbers = _extract_numbers_from_text("the claw exerts 32 newtons and gains fourteen")
        assert numbers == [32.0, 14.0]

    def test_compound_word_numbers(self):
        numbers = _extract_numbers_from_text("forty newtons combined with fifteen more")
        assert numbers == [40.0, 15.0]

    def test_large_word_numbers(self):
        numbers = _extract_numbers_from_text("two hundred fifty meters and three thousand newtons")
        assert numbers == [250.0, 3000.0]

    def test_no_numbers(self):
        numbers = _extract_numbers_from_text("the lobster swims in water")
        assert numbers == []

    def test_single_number(self):
        numbers = _extract_numbers_from_text("force is twenty three newtons")
        assert numbers == [23.0]

    def test_three_numbers(self):
        numbers = _extract_numbers_from_text("force is 10 newtons plus 20 newtons and 30 newtons")
        assert numbers == [10.0, 20.0, 30.0]

    # ── BUG CASES ──────────────────────────────────────────────────────

    def test_ambiguous_twenty_two_twenty_five(self):
        """BUG: 'twenty two twenty five' — is it [22, 25] or [22.25]?

        Moltbook sometimes embeds decimal numbers as 'twenty two twenty five'
        meaning 22.25. But the current parser groups all consecutive number-words
        together, producing a single number:
            twenty + two + twenty + five = 20 + 2 + 20 + 5 = 47

        This test documents the current (buggy) behavior.
        Expected fix: detect when number decreases (20→2→20→5 has 20→2 reset)
        and split into separate numbers, OR support 'point' as decimal separator.
        """
        numbers = _extract_numbers_from_text(
            "thirty two newtons and twenty two twenty five more"
        )
        # Current behavior: "thirty two" -> 32, "twenty two twenty five" -> 47
        # Desired behavior: "thirty two" -> 32, "twenty two" -> 22, "twenty five" -> 25
        # OR ideally: "thirty two" -> 32, "twenty two point twenty five" -> 22.25
        #
        # We assert what SHOULD happen (two separate numbers 22 and 25),
        # which will FAIL with current code, exposing the bug.
        assert 32.0 in numbers
        # The second group should NOT be 47 — it should be split
        assert 47.0 not in numbers, (
            "BUG: 'twenty two twenty five' was merged into 47 instead of "
            "being split into [22, 25] or parsed as 22.25"
        )

    def test_consecutive_number_words_should_split_on_decrease(self):
        """When number words reset (e.g., twenty->five), they're likely separate numbers.

        'forty ... fifteen' should be [40, 15], not [55].
        This works because they're separated by non-number words.
        But 'forty fifteen' back-to-back would be grouped as 55.
        """
        # Separated by non-number word — should work
        numbers = _extract_numbers_from_text("forty newtons and fifteen more")
        assert numbers == [40.0, 15.0]

        # Back-to-back — current code groups them
        numbers_adjacent = _extract_numbers_from_text("forty fifteen")
        # Current behavior: 40 + 15 = 55 (single number)
        # Desired behavior: [40, 15] (two numbers, since 15 < 40 = reset)
        assert numbers_adjacent != [55.0], (
            "BUG: 'forty fifteen' should be [40, 15] not [55]"
        )

    def test_digit_decimal_extraction(self):
        """Digit decimals should be extracted correctly."""
        numbers = _extract_numbers_from_text("velocity is 22.25 meters per second and 30 newtons")
        assert numbers == [22.25, 30.0]

"""
Tests for _solve_challenge() — the full denoising + math pipeline.

Covers:
  - All four operations: addition, subtraction, multiplication, division
  - Operation keyword detection and priority ordering
  - 'per' disambiguation (unit vs division)
  - 'doubles' / 'triples' special cases
  - Real failing challenges from daemon logs
  - Edge cases: zero division, single number fallback
"""

import pytest
from unittest.mock import patch, MagicMock


# ── Helper to call _solve_challenge without full daemon init ───────────

def solve(challenge_text: str) -> str:
    """Call _solve_challenge on a mock daemon instance."""
    # We need a daemon instance for _solve_challenge (it's a method),
    # but we can mock out the LLM fallback
    with patch("agent.daemon.load_identity", return_value={
        "name": "test", "principles": [], "voice": {"tone": "test"},
    }), patch("agent.daemon.get_system_prompt", return_value="test"), \
         patch("agent.daemon.MoltbookClient"), \
         patch("agent.daemon.AgentMemory"):
        from agent.daemon import AfalaDaemon
        daemon = AfalaDaemon()
        # Mock LLM fallback so it never gets called (we test deterministic paths)
        daemon._llm_solve_challenge = MagicMock(return_value="0.00")
        return daemon._solve_challenge(challenge_text)


# ── Addition ───────────────────────────────────────────────────────────

class TestSolverAddition:
    def test_basic_addition(self):
        assert solve("twenty three plus seven") == "30.00"

    def test_combined_keyword(self):
        assert solve("the claw exerts twenty three newtons combined with seven more") == "30.00"

    def test_adds_keyword(self):
        assert solve("a lobster adds thirty two newtons and fourteen more") == "46.00"

    def test_gains_keyword(self):
        assert solve("velocity is twenty three and gains seven") == "30.00"

    def test_increase_keyword(self):
        assert solve("force is 40 newtons with an increase of 15") == "55.00"

    def test_default_addition(self):
        """No operation keyword → defaults to addition."""
        assert solve("the claw exerts twenty three newtons and seven newtons") == "30.00"

    def test_digit_addition(self):
        assert solve("force is 32 newtons and 14 newtons total") == "46.00"


# ── Subtraction ────────────────────────────────────────────────────────

class TestSolverSubtraction:
    def test_reduction_keyword(self):
        assert solve("velocity twenty three with a reduction of seven") == "16.00"

    def test_slows_keyword(self):
        assert solve("lobster swims at forty and slows by fifteen") == "25.00"

    def test_loses_keyword(self):
        assert solve("force of thirty newtons loses ten") == "20.00"

    def test_minus_keyword(self):
        assert solve("twenty three minus seven") == "16.00"

    def test_decrease_keyword(self):
        assert solve("velocity fifty with a decrease of twenty") == "30.00"

    def test_drops_keyword(self):
        assert solve("force forty drops by fifteen") == "25.00"

    def test_deceleration_keyword(self):
        assert solve("speed is thirty with deceleration of ten") == "20.00"


# ── Multiplication ─────────────────────────────────────────────────────

class TestSolverMultiplication:
    def test_times_keyword(self):
        assert solve("twenty three times four") == "92.00"

    def test_product_keyword(self):
        assert solve("what is the product of twenty three and four") == "92.00"

    def test_multiplies_keyword(self):
        assert solve("the claw multiplies sixteen by three") == "48.00"

    def test_multiply_keyword(self):
        assert solve("multiply twenty by five") == "100.00"

    def test_doubles_keyword(self):
        assert solve("the force of twenty three doubles") == "46.00"

    def test_triples_keyword(self):
        assert solve("velocity of ten triples") == "30.00"

    def test_multiplication_priority_over_total(self):
        """'product' should trigger multiplication even if 'total' is present."""
        assert solve("the product of twenty three and four total force") == "92.00"


# ── Division ───────────────────────────────────────────────────────────

class TestSolverDivision:
    def test_divide_keyword(self):
        assert solve("divide forty by eight") == "5.00"

    def test_split_keyword(self):
        assert solve("split sixty newtons into two") == "30.00"

    def test_halves_keyword(self):
        assert solve("the force halves from forty") == "20.00"

    def test_half_keyword(self):
        assert solve("half of forty newtons") == "20.00"

    def test_per_as_division(self):
        """'per' NOT followed by a unit word → division."""
        assert solve("forty per eight") == "5.00"

    def test_per_as_unit_not_division(self):
        """'per second' is a unit — should NOT trigger division."""
        # "twenty three meters per second and seven more" → addition (30)
        result = solve("twenty three meters per second and seven more")
        assert result == "30.00"

    def test_division_by_zero(self):
        assert solve("divide twenty three by zero") == "0.00"


# ── Operation Priority ─────────────────────────────────────────────────

class TestSolverPriority:
    def test_multiply_beats_subtract(self):
        """If both 'times' and 'reduction' present, multiply wins."""
        assert solve("twenty times three after reduction") == "60.00"

    def test_multiply_beats_add(self):
        """'product' should win over default addition."""
        assert solve("the product of five and six combined") == "30.00"

    def test_divide_beats_subtract(self):
        """'divide' should beat subtraction keywords."""
        assert solve("divide forty by eight minus something") == "5.00"


# ── Real Failing Challenges from Logs ──────────────────────────────────

class TestSolverRealChallenges:
    def test_log_success_combined_velocity(self):
        """Passed in logs: 23 + 7 = 30."""
        raw = ("a l obers swims in water lixobqster velawcite at twenty "
               "three centimeters per second um anhother l ober swims up "
               "by seven how much is t heir combined velocity")
        assert solve(raw) == "30.00"

    def test_log_success_product_of_forces(self):
        """Passed in logs: 23 * 4 = 92."""
        raw = ("a lobsters claws pul at the same time the first claw exerts "
               "twenty three newtons and the second claw is said to be "
               "multiplied by four newtons what is the product of the forces "
               "lo.b st er lobster um uh lxobqstwer")
        assert solve(raw) == "92.00"

    def test_log_fail_ambiguous_total_force(self):
        """FAILED in production: daemon computed 79.00, got 'Incorrect answer'.

        Raw: 'thirty two newtons and t her rival claw hits with twenty two
              twenty five how much total force um'

        The old code merged "twenty two twenty five" into 47, giving 32+47=79.
        After fix: number-word splitting produces [32, 22, 25].
        The solver takes the first two numbers: 32 + 22 = 54.

        NOTE: If Moltbook intended 22.25 (decimal), the answer would be 54.25.
        Word-form decimals ("twenty two point twenty five") aren't supported yet,
        but 54.00 is much closer to the correct answer than 79.00 was.
        """
        raw = ("a lobster swims lobster like but the claw force is thirty two "
               "newtons and t her rival claw hits with twenty two twenty five "
               "how much total force um")
        result = solve(raw)
        # Best we can do with word-form numbers: 32 + 22 = 54
        assert result == "54.00", (
            f"Expected 54.00 (32 + 22, first two extracted numbers) but got {result}."
        )

    def test_log_fail_string_type(self):
        """The 'answer must be a string' error suggests the API got a non-string.

        The _solve_challenge returns a string like '30.00', but somewhere
        between solve and submission, it may be converted to a float.
        This test verifies the return type is always str.
        """
        result = solve("twenty three plus seven")
        assert isinstance(result, str), (
            f"BUG: _solve_challenge should return str, got {type(result)}"
        )
        assert result == "30.00"


# ── Edge Cases ─────────────────────────────────────────────────────────

class TestSolverEdgeCases:
    def test_only_one_number_triggers_llm_fallback(self):
        """When < 2 numbers extracted, should call LLM fallback."""
        with patch("agent.daemon.load_identity", return_value={
            "name": "test", "principles": [], "voice": {"tone": "test"},
        }), patch("agent.daemon.get_system_prompt", return_value="test"), \
             patch("agent.daemon.MoltbookClient"), \
             patch("agent.daemon.AgentMemory"):
            from agent.daemon import AfalaDaemon
            daemon = AfalaDaemon()
            daemon._llm_solve_challenge = MagicMock(return_value="42.00")
            result = daemon._solve_challenge("only twenty three here")
            daemon._llm_solve_challenge.assert_called_once()
            assert result == "42.00"

    def test_answer_always_two_decimal_places(self):
        """API requires exactly 2 decimal places."""
        result = solve("twenty times five")
        assert result == "100.00"
        assert "." in result
        assert len(result.split(".")[1]) == 2

    def test_large_numbers(self):
        result = solve("two hundred times three hundred")
        assert result == "60000.00"

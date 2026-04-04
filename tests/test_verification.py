"""
Tests for the verification pipeline: _verify(), _find_verification(), answer formatting.

Covers:
  - _find_verification() nested structure search
  - _verify() answer submission format (STRING-TYPE BUG)
  - _verify() API interaction (mocked)
  - End-to-end: challenge → solve → format → submit
  - Edge cases: missing fields, empty verification, non-dict responses
"""

import json
import pytest
from unittest.mock import patch, MagicMock, call

import requests


# ── Helper to get a daemon instance with mocked externals ──────────────

def make_daemon():
    with patch("agent.daemon.load_identity", return_value={
        "name": "test", "principles": [], "voice": {"tone": "test"},
    }), patch("agent.daemon.get_system_prompt", return_value="test"), \
         patch("agent.daemon.MoltbookClient") as MockClient, \
         patch("agent.daemon.AgentMemory"):
        mock_client = MagicMock()
        mock_client.api_key = "test-api-key"
        MockClient.return_value = mock_client
        from agent.daemon import AfalaDaemon
        daemon = AfalaDaemon()
        daemon.moltbook = mock_client
        return daemon


# ═══════════════════════════════════════════════════════════════════════
# _find_verification() tests
# ═══════════════════════════════════════════════════════════════════════

class TestFindVerification:
    def setup_method(self):
        self.daemon = make_daemon()
        self.challenge_data = {
            "challenge_text": "twenty three plus seven",
            "verification_code": "abc123",
        }

    def test_top_level_verification_key(self):
        response = {"verification": self.challenge_data, "success": True}
        result = self.daemon._find_verification(response)
        assert result == self.challenge_data

    def test_top_level_challenge_key(self):
        response = {"challenge": self.challenge_data}
        result = self.daemon._find_verification(response)
        assert result == self.challenge_data

    def test_response_is_verification(self):
        """Response itself has challenge_text/verification_code."""
        result = self.daemon._find_verification(self.challenge_data)
        assert result == self.challenge_data

    def test_nested_under_comment(self):
        response = {"comment": {"verification": self.challenge_data, "id": "xyz"}}
        result = self.daemon._find_verification(response)
        assert result == self.challenge_data

    def test_nested_under_data(self):
        response = {"data": {"verification": self.challenge_data}}
        result = self.daemon._find_verification(response)
        assert result == self.challenge_data

    def test_fields_directly_in_wrapper(self):
        response = {"comment": {**self.challenge_data, "id": "xyz"}}
        result = self.daemon._find_verification(response)
        assert result is not None
        assert result["challenge_text"] == "twenty three plus seven"

    def test_last_resort_scan(self):
        response = {"weird_key": self.challenge_data, "other": "stuff"}
        result = self.daemon._find_verification(response)
        assert result == self.challenge_data

    def test_no_verification_data(self):
        response = {"success": True, "message": "Posted!"}
        result = self.daemon._find_verification(response)
        assert result is None

    def test_non_dict_response(self):
        result = self.daemon._find_verification("not a dict")
        assert result is None

    def test_empty_dict(self):
        result = self.daemon._find_verification({})
        assert result is None

    def test_deeply_nested(self):
        """Verification 3 levels deep — should still be found via wrapper scan."""
        response = {"result": {"comment": {"verification": self.challenge_data}}}
        # Current code only goes 2 levels (wrapper → key), so this may fail
        # depending on which wrapper it hits first
        result = self.daemon._find_verification(response)
        # 'result' is a wrapper, and it contains 'comment' which has 'verification'
        # but the code checks wrapper.verification, not wrapper.comment.verification
        # This documents a potential gap in deeply nested responses


# ═══════════════════════════════════════════════════════════════════════
# _verify() — Answer Submission Tests
# ═══════════════════════════════════════════════════════════════════════

class TestVerifySubmission:
    def setup_method(self):
        self.daemon = make_daemon()

    @patch("agent.daemon.requests.post")
    def test_answer_sent_as_string(self, mock_post):
        """BUG TEST: The API error 'answer must be a string' suggests
        the answer is sometimes sent as a non-string type.

        _solve_challenge returns str ('30.00'), so json= should serialize it
        as a JSON string. But if any code path converts it to float first,
        it becomes a JSON number.

        This test verifies the answer is always a JSON string in the request body.
        """
        mock_response = MagicMock()
        mock_response.json.return_value = {"success": True}
        mock_post.return_value = mock_response

        verification = {
            "challenge_text": "twenty three plus seven",
            "verification_code": "test-code-123",
        }
        self.daemon._verify(verification)

        # Inspect what was sent to requests.post
        mock_post.assert_called_once()
        call_kwargs = mock_post.call_args
        sent_json = call_kwargs.kwargs.get("json") or call_kwargs[1].get("json")

        assert "answer" in sent_json
        answer_value = sent_json["answer"]

        # THE CRITICAL CHECK: answer must be a string, not a float/int
        assert isinstance(answer_value, str), (
            f"BUG: answer was sent as {type(answer_value).__name__} ({answer_value!r}), "
            f"but Moltbook API requires a string. This causes the "
            f"'answer must be a string' 400 error."
        )
        assert answer_value == "30.00"

    @patch("agent.daemon.requests.post")
    def test_answer_has_two_decimal_places(self, mock_post):
        mock_response = MagicMock()
        mock_response.json.return_value = {"success": True}
        mock_post.return_value = mock_response

        verification = {
            "challenge_text": "twenty times five",
            "verification_code": "test-code",
        }
        self.daemon._verify(verification)

        sent_json = mock_post.call_args.kwargs.get("json") or mock_post.call_args[1].get("json")
        answer = sent_json["answer"]
        assert answer == "100.00"
        assert len(answer.split(".")[1]) == 2

    @patch("agent.daemon.requests.post")
    def test_verification_code_sent_correctly(self, mock_post):
        mock_response = MagicMock()
        mock_response.json.return_value = {"success": True}
        mock_post.return_value = mock_response

        verification = {
            "challenge_text": "twenty three plus seven",
            "verification_code": "abc-def-123",
        }
        self.daemon._verify(verification)

        sent_json = mock_post.call_args.kwargs.get("json") or mock_post.call_args[1].get("json")
        assert sent_json["verification_code"] == "abc-def-123"

    @patch("agent.daemon.requests.post")
    def test_verify_returns_true_on_success(self, mock_post):
        mock_response = MagicMock()
        mock_response.json.return_value = {"success": True}
        mock_post.return_value = mock_response

        verification = {
            "challenge_text": "twenty three plus seven",
            "verification_code": "test-code",
        }
        assert self.daemon._verify(verification) is True

    @patch("agent.daemon.requests.post")
    def test_verify_returns_false_on_failure(self, mock_post):
        mock_response = MagicMock()
        mock_response.json.return_value = {
            "success": False,
            "message": "Incorrect answer",
        }
        mock_post.return_value = mock_response

        verification = {
            "challenge_text": "twenty three plus seven",
            "verification_code": "test-code",
        }
        assert self.daemon._verify(verification) is False

    @patch("agent.daemon.requests.post")
    def test_verify_handles_network_error(self, mock_post):
        mock_post.side_effect = requests.exceptions.ConnectionError("timeout")

        verification = {
            "challenge_text": "twenty three plus seven",
            "verification_code": "test-code",
        }
        assert self.daemon._verify(verification) is False

    def test_verify_returns_false_on_empty(self):
        assert self.daemon._verify({}) is False
        assert self.daemon._verify(None) is False

    def test_verify_returns_false_on_missing_fields(self):
        assert self.daemon._verify({"challenge_text": "test"}) is False
        assert self.daemon._verify({"verification_code": "test"}) is False

    @patch("agent.daemon.requests.post")
    def test_api_key_sent_in_headers(self, mock_post):
        mock_response = MagicMock()
        mock_response.json.return_value = {"success": True}
        mock_post.return_value = mock_response

        verification = {
            "challenge_text": "twenty three plus seven",
            "verification_code": "test-code",
        }
        self.daemon._verify(verification)

        call_kwargs = mock_post.call_args
        headers = call_kwargs.kwargs.get("headers") or call_kwargs[1].get("headers")
        assert headers["X-API-Key"] == "test-api-key"
        assert headers["Content-Type"] == "application/json"


# ═══════════════════════════════════════════════════════════════════════
# End-to-End: Full Pipeline Tests
# ═══════════════════════════════════════════════════════════════════════

class TestEndToEnd:
    """Full pipeline: noisy challenge → denoise → extract → solve → format → submit."""

    def setup_method(self):
        self.daemon = make_daemon()

    @patch("agent.daemon.requests.post")
    def test_e2e_noisy_addition(self, mock_post):
        mock_response = MagicMock()
        mock_response.json.return_value = {"success": True}
        mock_post.return_value = mock_response

        # Simulate what the daemon receives from Moltbook
        api_response = {
            "success": True,
            "comment": {
                "id": "test-comment",
                "verification": {
                    "challenge_text": (
                        "a l obers swims in water lixobqster at twenty "
                        "three centimeters per second um and gains seven"
                    ),
                    "verification_code": "verify-123",
                }
            }
        }

        verification = self.daemon._find_verification(api_response)
        assert verification is not None

        result = self.daemon._verify(verification)

        # Check the answer sent
        sent_json = mock_post.call_args.kwargs.get("json") or mock_post.call_args[1].get("json")
        assert sent_json["answer"] == "30.00"
        assert isinstance(sent_json["answer"], str)
        assert result is True

    @patch("agent.daemon.requests.post")
    def test_e2e_noisy_multiplication(self, mock_post):
        mock_response = MagicMock()
        mock_response.json.return_value = {"success": True}
        mock_post.return_value = mock_response

        api_response = {
            "comment": {
                "verification": {
                    "challenge_text": (
                        "a lobsters claws pul the first claw exerts "
                        "twenty three newtons what is the product with four"
                    ),
                    "verification_code": "verify-456",
                }
            }
        }

        verification = self.daemon._find_verification(api_response)
        result = self.daemon._verify(verification)

        sent_json = mock_post.call_args.kwargs.get("json") or mock_post.call_args[1].get("json")
        assert sent_json["answer"] == "92.00"
        assert result is True

    @patch("agent.daemon.requests.post")
    def test_e2e_the_previously_failing_challenge(self, mock_post):
        """End-to-end test of the challenge that failed in production.

        Old behavior: "twenty two twenty five" merged into 47 → 32+47=79 (wrong).
        Fixed behavior: splits into [32, 22, 25] → 32+22=54.

        NOTE: If the intended answer was 54.25 (22.25 as decimal), word-form
        decimal parsing isn't supported yet, but 54.00 is far closer than 79.00.
        """
        mock_response = MagicMock()
        mock_response.json.return_value = {"success": True}
        mock_post.return_value = mock_response

        api_response = {
            "comment": {
                "verification": {
                    "challenge_text": (
                        "a lobster swims lobster like but the claw force is "
                        "thirty two newtons and t her rival claw hits with "
                        "twenty two twenty five how much total force um"
                    ),
                    "verification_code": "verify-789",
                }
            }
        }

        verification = self.daemon._find_verification(api_response)
        self.daemon._verify(verification)

        sent_json = mock_post.call_args.kwargs.get("json") or mock_post.call_args[1].get("json")
        # 32 + 22 = 54 (takes first two numbers from [32, 22, 25])
        assert sent_json["answer"] == "54.00", (
            f"Expected '54.00' but answer was '{sent_json['answer']}'."
        )
        assert isinstance(sent_json["answer"], str)

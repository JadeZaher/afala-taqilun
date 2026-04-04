"""
Shared fixtures for the afala-taqilun test suite.

These tests import the denoiser / solver functions directly from agent.daemon
as module-level functions (no daemon instantiation needed for pure logic tests).
"""

import sys
import os
from unittest.mock import MagicMock, patch

# Ensure project root is importable
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import pytest


@pytest.fixture
def mock_daemon():
    """Create an AfalaDaemon with all external dependencies mocked out."""
    with patch("agent.daemon.load_identity", return_value={
        "name": "test-agent",
        "principles": [],
        "voice": {"tone": "test"},
    }), patch("agent.daemon.get_system_prompt", return_value="test prompt"), \
         patch("agent.daemon.MoltbookClient") as MockClient, \
         patch("agent.daemon.AgentMemory") as MockMemory:

        mock_client = MagicMock()
        mock_client.api_key = "test-api-key"
        MockClient.return_value = mock_client

        mock_memory = MagicMock()
        MockMemory.return_value = mock_memory

        from agent.daemon import AfalaDaemon
        daemon = AfalaDaemon()
        daemon.moltbook = mock_client
        daemon.memory = mock_memory
        yield daemon

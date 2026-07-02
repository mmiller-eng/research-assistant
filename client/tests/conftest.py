"""Shared fixtures for the LangGraph API integration test suite."""

import os
import pytest
from langgraph_sdk import get_client

DEFAULT_URL = "http://localhost:8123"


@pytest.fixture
def langgraph_url():
    """Return the LangGraph API base URL from env var or default."""
    return os.environ.get("LANGGRAPH_API_URL", DEFAULT_URL)


@pytest.fixture
def client(langgraph_url):
    """Return a configured LangGraph SDK client."""
    return get_client(url=langgraph_url)

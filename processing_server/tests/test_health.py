"""Tests for health check endpoint."""
import pytest
from fastapi.testclient import TestClient
import os
import sys

# Add parent directory to path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

# Set environment variable before importing main
os.environ['PROCESSING_SERVER'] = 'true'
os.environ['DB_HOST'] = 'localhost'
os.environ['DB_NAME'] = 'test_db'

from main import app

client = TestClient(app)


@pytest.mark.unit
def test_health_endpoint_exists():
    """Test that health endpoint exists."""
    response = client.get("/health")
    assert response.status_code in [200, 500]  # May fail if DB not available


@pytest.mark.unit
def test_health_response_structure():
    """Test that health response has correct structure."""
    response = client.get("/health")
    
    if response.status_code == 200:
        data = response.json()
        assert "status" in data
        assert "timestamp" in data
        assert "database" in data
        assert "processing_server" in data
        assert "message" in data
        assert data["processing_server"] is True

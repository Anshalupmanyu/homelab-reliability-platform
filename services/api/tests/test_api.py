from unittest.mock import MagicMock, patch
from fastapi.testclient import TestClient
import redis

from main import app

client = TestClient(app)


def test_health_ok():
    with patch("main.redis_client.ping", return_value=True):
        resp = client.get("/health")
    assert resp.status_code == 200
    assert resp.json()["redis"] == "connected"


def test_health_redis_down():
    with patch("main.redis_client.ping", side_effect=redis.RedisError("down")):
        resp = client.get("/health")
    assert resp.status_code == 503


def test_create_job_validation_error():
    resp = client.post("/jobs", json={"task": "invalid_task", "duration": 999})
    assert resp.status_code == 422


def test_create_job_accepted():
    mock_pipe = MagicMock()
    with patch("main.redis_client.pipeline", return_value=mock_pipe):
        resp = client.post("/jobs", json={"task": "compute", "duration": 2})
    assert resp.status_code == 202
    assert resp.json()["status"] == "queued"

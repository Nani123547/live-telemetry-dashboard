import pytest
from fastapi.testclient import TestClient
from starlette.websockets import WebSocketDisconnect

from app.main import app


@pytest.fixture
def client():
    with TestClient(app) as test_client:
        yield test_client


def receive_type(socket, kind):
    # Heartbeat frames may arrive before a command acknowledgement.
    for _ in range(5):
        message = socket.receive_json()
        if message["type"] == kind:
            return message
    raise AssertionError(f"No {kind} message received")


def test_http_and_offline_assets(client):
    assert client.get("/health").json()["status"] == "ok"
    assert "Live telemetry" in client.get("/").text
    for path in ("/app.js", "/styles.css", "/sample.json", "/vendor/chart.umd.min.js"):
        assert client.get(path).status_code == 200
    assert client.get("/_local/docs/01-what-is-this-project.md").status_code == 404


def test_websocket_stream_and_controls(client):
    with client.websocket_connect("/ws") as socket:
        first = socket.receive_json()
        assert first["type"] == "telemetry"
        assert first["configured"] == 300
        assert first["raw_total"] == first["accepted_total"] + first["rejected_total"]
        socket.send_json({"action": "stop"})
        assert receive_type(socket, "control")["running"] is False
        stopped = receive_type(socket, "telemetry")
        assert stopped["raw_per_tick"] == 0
        socket.send_json({"action": "configure", "device_count": 9})
        assert receive_type(socket, "control")["configured"] == 9
        socket.send_json({"action": "start"})
        assert receive_type(socket, "control")["running"] is True
        resumed = receive_type(socket, "telemetry")
        assert resumed["configured"] == 9
        assert resumed["accepted_per_tick"] > 0


@pytest.mark.parametrize(
    "payload",
    [
        {"action": "configure", "device_count": 0},
        {"action": "configure", "device_count": 1001},
        {"action": "configure", "device_count": True},
        {"action": "configure", "device_count": "50"},
        {"action": "configure"},
        {"action": "delete"},
        {"action": "start", "extra": "not allowed"},
        [],
    ],
)
def test_invalid_control_does_not_kill_stream(client, payload):
    with client.websocket_connect("/ws") as socket:
        socket.receive_json()
        socket.send_json(payload)
        assert receive_type(socket, "error")["message"]
        socket.send_json({"action": "stop"})
        assert receive_type(socket, "control")["running"] is False


def test_malformed_json_closes_cleanly(client):
    with client.websocket_connect("/ws") as socket:
        socket.receive_json()
        socket.send_text("{broken")
        with pytest.raises(WebSocketDisconnect) as error:
            socket.receive_json()
        assert error.value.code == 1003


def test_clients_are_isolated(client):
    with client.websocket_connect("/ws") as first, client.websocket_connect("/ws") as second:
        first.receive_json()
        second.receive_json()
        first.send_json({"action": "configure", "device_count": 3})
        assert receive_type(first, "control")["configured"] == 3
        assert receive_type(second, "telemetry")["configured"] == 300


def test_binary_control_closes_cleanly(client):
    with client.websocket_connect("/ws") as socket:
        socket.receive_json()
        socket.send_bytes(b"not a JSON text message")
        with pytest.raises(WebSocketDisconnect) as error:
            socket.receive_json()
        assert error.value.code == 1003

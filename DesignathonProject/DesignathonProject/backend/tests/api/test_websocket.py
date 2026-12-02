"""The live progress WebSocket needs a valid token and an allowed origin."""

import pytest
from starlette.websockets import WebSocketDisconnect

from conftest import PDF_BYTES, wait_until


@pytest.fixture(scope="module")
def circular_id(client, app, officer):
    response = client.post("/api/circulars", headers=officer, files={"file": ("ws.pdf", PDF_BYTES + b"ws", "application/pdf")})
    circular_id = response.json()["circular"]["id"]
    assert wait_until(lambda: not app.state.circular_service.is_processing(circular_id))
    return circular_id


def _token(headers: dict) -> str:
    return headers["Authorization"].split(" ", 1)[1]


def test_socket_without_token_is_closed(client, circular_id):
    with pytest.raises(WebSocketDisconnect) as closed:
        with client.websocket_connect(f"/ws/circulars/{circular_id}"):
            pass
    assert closed.value.code == 1008


def test_socket_with_forged_token_is_closed(client, circular_id):
    with pytest.raises(WebSocketDisconnect):
        with client.websocket_connect(f"/ws/circulars/{circular_id}", subprotocols=["aegis.bearer", "forged.token"]):
            pass


def test_socket_from_foreign_origin_is_closed(client, officer, circular_id):
    with pytest.raises(WebSocketDisconnect):
        with client.websocket_connect(
            f"/ws/circulars/{circular_id}", subprotocols=["aegis.bearer", _token(officer)],
            headers={"Origin": "https://evil.example"},
        ):
            pass


def test_socket_with_token_streams_and_closes(client, officer, circular_id):
    with client.websocket_connect(
        f"/ws/circulars/{circular_id}", subprotocols=["aegis.bearer", _token(officer)],
        headers={"Origin": "http://localhost:5173"},
    ) as socket:
        assert socket.accepted_subprotocol == "aegis.bearer"
        with pytest.raises(WebSocketDisconnect):
            while True:
                socket.receive_json()

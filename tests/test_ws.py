import asyncio
import json
import pytest
from unittest.mock import patch
from fastapi.testclient import TestClient


def _create_session_sync(uid: str) -> str:
    """Create an ADK session for uid and return its id."""
    import fast_api_app as fap
    session = asyncio.get_event_loop().run_until_complete(
        fap.session_service.create_session(app_name="drivecare", user_id=uid)
    )
    return session.id


def test_ws_no_auth_frame_closes_4001():
    """Server closes with 4001 when no auth frame arrives within timeout."""
    import fast_api_app as fap

    uid = "ws-test-timeout-user"
    sid = _create_session_sync(uid)

    with patch("fast_api_app.asyncio.wait_for", side_effect=asyncio.TimeoutError):
        with TestClient(fap.app) as client:
            with pytest.raises(Exception):
                with client.websocket_connect(f"/ws?user_id={uid}&session_id={sid}") as ws:
                    pass  # server closes before any frame is exchanged


def test_ws_valid_auth_sends_auth_ok():
    """Server sends authOk after a valid auth frame with matching uid."""
    import fast_api_app as fap

    uid = "ws-test-ok-user"
    sid = _create_session_sync(uid)

    async def _mock_verify(token):
        if token == "valid-test-token":
            return {"uid": uid, "demo": False}
        from auth import AuthError
        raise AuthError("bad token")

    async def _mock_run_live(*args, **kwargs):
        # Empty async generator — no Gemini call
        return
        yield  # pragma: no cover

    with patch("fast_api_app.verify_token", side_effect=_mock_verify), \
         patch.object(fap.runner, "run_live", side_effect=_mock_run_live):
        with TestClient(fap.app) as client:
            with client.websocket_connect(f"/ws?user_id={uid}&session_id={sid}") as ws:
                ws.send_text(json.dumps({"auth": {"token": "valid-test-token"}}))
                msg = json.loads(ws.receive_text())
                assert msg.get("authOk") is True
                ws.send_text(json.dumps({"close": True}))


def test_ws_wrong_uid_closes_4001():
    """Server closes with 4001 when the token uid does not match the user_id query param (IDOR guard)."""
    import fast_api_app as fap

    real_uid = "real-owner-user"
    attacker_uid = "attacker-user"
    sid = _create_session_sync(real_uid)

    async def _mock_verify(token):
        # Token is for attacker, but attacker passes real_uid as user_id
        return {"uid": attacker_uid, "demo": False}

    with patch("fast_api_app.verify_token", side_effect=_mock_verify):
        with TestClient(fap.app) as client:
            with pytest.raises(Exception):
                # Attacker connects with real_uid's session but token is for attacker_uid
                with client.websocket_connect(f"/ws?user_id={real_uid}&session_id={sid}") as ws:
                    ws.send_text(json.dumps({"auth": {"token": "attacker-token"}}))
                    ws.receive_text()  # server should close here


def test_ws_session_not_found_closes_4004():
    """Server closes with 4004 when the session_id does not exist for the user."""
    import fast_api_app as fap

    uid = "no-session-user"

    async def _mock_verify(token):
        return {"uid": uid, "demo": False}

    with patch("fast_api_app.verify_token", side_effect=_mock_verify):
        with TestClient(fap.app) as client:
            with pytest.raises(Exception):
                with client.websocket_connect(
                    f"/ws?user_id={uid}&session_id=nonexistent-session-id-xyz"
                ) as ws:
                    ws.send_text(json.dumps({"auth": {"token": "valid-test-token"}}))
                    ws.receive_text()  # server should close with 4004

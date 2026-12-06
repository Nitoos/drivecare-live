import os
import pytest
from unittest.mock import patch

pytestmark = pytest.mark.asyncio


async def test_demo_bypass_allowed_when_demo_mode_on():
    with patch.dict(os.environ, {"DEMO_MODE": "true"}):
        import importlib
        import auth
        importlib.reload(auth)
        result = await auth.verify_token("demo-bypass")
        assert result["uid"] == "demo-judge-001"
        assert result["demo"] is True


async def test_demo_bypass_rejected_when_demo_mode_off():
    with patch.dict(os.environ, {"DEMO_MODE": "false"}):
        import importlib
        import auth
        importlib.reload(auth)
        with pytest.raises(auth.AuthError):
            await auth.verify_token("demo-bypass")


async def test_invalid_token_raises_auth_error():
    with patch.dict(os.environ, {"DEMO_MODE": "false"}):
        import importlib
        import auth
        importlib.reload(auth)
        with pytest.raises(auth.AuthError):
            await auth.verify_token("not-a-real-firebase-token")


async def test_empty_token_raises_auth_error():
    with patch.dict(os.environ, {"DEMO_MODE": "false"}):
        import importlib
        import auth
        importlib.reload(auth)
        with pytest.raises(auth.AuthError):
            await auth.verify_token("")


async def test_demo_bypass_returns_correct_uid():
    with patch.dict(os.environ, {"DEMO_MODE": "true"}):
        import importlib
        import auth
        importlib.reload(auth)
        result = await auth.verify_token("demo-bypass")
        assert result["uid"] == auth.DEMO_UID

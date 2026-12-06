import os
import asyncio
import hmac

DEMO_MODE = os.getenv("DEMO_MODE", "false").lower() == "true"
DEMO_PASSPHRASE = os.getenv("DEMO_PASSPHRASE", "")
DEMO_UID = "demo-judge-001"

_firebase_app = None


class AuthError(Exception):
    pass


def _get_firebase_app():
    global _firebase_app
    if _firebase_app is not None:
        return _firebase_app
    import firebase_admin
    from firebase_admin import credentials

    sdk_json_str = os.getenv("FIREBASE_ADMIN_SDK_JSON")
    if sdk_json_str:
        # Explicit service account JSON — kept for environments where ADC is unavailable.
        import json
        cred = credentials.Certificate(json.loads(sdk_json_str))
        _firebase_app = firebase_admin.initialize_app(cred)
    else:
        # Application Default Credentials — preferred path.
        # Locally: gcloud auth application-default login
        # Cloud Run: the attached service account is used automatically.
        # verify_id_token validates JWTs against Google's public cert endpoint
        # (unauthenticated HTTPS) so no private key is needed.
        # projectId tells the SDK which Firebase project to validate tokens against.
        cred = credentials.ApplicationDefault()
        _firebase_app = firebase_admin.initialize_app(
            cred,
            options={"projectId": os.getenv("GCP_PROJECT", "drivecare-v2")},
        )
    return _firebase_app


async def verify_token(token: str) -> dict:
    """Verify a Firebase ID token or the demo bypass token.

    Returns a user dict with 'uid' and optionally 'phone'.
    Raises AuthError on failure.
    """
    if token.startswith("demo-bypass:"):
        if not DEMO_MODE:
            raise AuthError("Demo mode is not enabled on this server")
        provided = token[len("demo-bypass:"):]
        if not DEMO_PASSPHRASE:
            raise AuthError("Demo passphrase not configured on this server")
        if not hmac.compare_digest(provided, DEMO_PASSPHRASE):
            raise AuthError("Invalid demo passphrase")
        return {"uid": DEMO_UID, "demo": True}

    _get_firebase_app()
    try:
        from firebase_admin import auth as firebase_auth
        loop = asyncio.get_event_loop()
        decoded = await loop.run_in_executor(
            None, lambda: firebase_auth.verify_id_token(token, check_revoked=True)
        )
        return {"uid": decoded["uid"], "phone": decoded.get("phone_number")}
    except AuthError:
        raise
    except Exception as exc:
        raise AuthError(f"Invalid token: {exc}") from exc

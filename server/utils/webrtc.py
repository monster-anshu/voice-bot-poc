import base64
import hashlib
import hmac
import time

from config import Config


def generate_turn_credentials(user_id: str, ttl=3600):
    # Expiry timestamp (UNIX)
    expiry = int(time.time()) + ttl

    # TURN REST username format
    username = f"{expiry}:{user_id}"

    # HMAC-SHA1(username, secret)
    hmac_digest = hmac.new(
        Config.TURN_SECRET.encode("utf-8"), username.encode("utf-8"), hashlib.sha1
    ).digest()

    credential = base64.b64encode(hmac_digest).decode("utf-8")

    return {
        "username": username,
        "credential": credential,
        "expires_at": expiry,
    }

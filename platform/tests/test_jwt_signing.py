"""With JWT_PRIVATE_KEY set, tokens are RS256-signed and verify with the
public key alone (what the web edge holds). Without it, HS256 as before."""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

import jwt
import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa

PLATFORM = Path(__file__).resolve().parents[1]

_ISSUE_TOKEN = """
import json, uuid, django
django.setup()
from django.conf import settings
from rest_framework_simplejwt.tokens import AccessToken
from users.models import User
token = AccessToken.for_user(User(id=uuid.uuid4(), email="a@b.c"))
print(json.dumps({"alg": settings.SIMPLE_JWT["ALGORITHM"], "token": str(token),
                  "verifying_key": settings.SIMPLE_JWT["VERIFYING_KEY"]}))
"""


def _issue(env_extra: dict) -> dict:
    env = {k: v for k, v in os.environ.items() if k != "JWT_PRIVATE_KEY"}
    env.update({"DJANGO_SETTINGS_MODULE": "config.settings_test", **env_extra})
    out = subprocess.run(
        [sys.executable, "-c", _ISSUE_TOKEN],
        cwd=PLATFORM,
        env=env,
        capture_output=True,
        text=True,
        check=True,
    )
    return json.loads(out.stdout.strip().splitlines()[-1])


@pytest.fixture(scope="module")
def rsa_pair():
    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    private_pem = key.private_bytes(
        serialization.Encoding.PEM,
        serialization.PrivateFormat.PKCS8,
        serialization.NoEncryption(),
    ).decode()
    public_pem = (
        key.public_key()
        .public_bytes(serialization.Encoding.PEM, serialization.PublicFormat.SubjectPublicKeyInfo)
        .decode()
    )
    return private_pem, public_pem


def test_a_private_key_switches_signing_to_rs256(rsa_pair):
    private_pem, public_pem = rsa_pair
    # Env files store the PEM on one line with literal "\\n".
    issued = _issue({"JWT_PRIVATE_KEY": private_pem.replace("\n", "\\n")})

    assert issued["alg"] == "RS256"
    assert issued["verifying_key"].strip() == public_pem.strip()
    claims = jwt.decode(issued["token"], public_pem, algorithms=["RS256"])
    assert claims["token_type"] == "access"


def test_the_public_key_cannot_verify_a_forged_token(rsa_pair):
    _, public_pem = rsa_pair
    forged = jwt.encode({"token_type": "access", "user_id": "x"}, "g" * 32, algorithm="HS256")
    with pytest.raises(jwt.InvalidTokenError):
        jwt.decode(forged, public_pem, algorithms=["RS256"])


def test_without_a_private_key_tokens_stay_hs256():
    assert _issue({})["alg"] == "HS256"

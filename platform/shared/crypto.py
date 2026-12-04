"""Symmetric field-level encryption using Fernet with MultiFernet key rotation.

Keys are read from `settings.FIELD_ENCRYPTION_KEY` (a comma-separated list of
URL-safe base64-encoded 32-byte Fernet keys). The first key encrypts new
writes; all listed keys can decrypt existing ciphertext so keys can be rotated
without downtime.

In non-production environments where `FIELD_ENCRYPTION_KEY` is unset, a
deterministic development key is derived from `SECRET_KEY`. Production refuses
to encrypt or decrypt without an explicit `FIELD_ENCRYPTION_KEY`.
"""

from __future__ import annotations

import base64
import hashlib
import os
from decimal import Decimal
from functools import lru_cache
from typing import Any

from cryptography.fernet import Fernet, InvalidToken, MultiFernet
from django import forms
from django.conf import settings
from django.core.exceptions import ImproperlyConfigured
from django.db import models

ENCRYPTED_PREFIX = "enc::"


def _raw_keys() -> list[str]:
    raw = getattr(settings, "FIELD_ENCRYPTION_KEY", "") or os.environ.get(
        "FIELD_ENCRYPTION_KEY", ""
    )
    return [part.strip() for part in str(raw).split(",") if part.strip()]


@lru_cache(maxsize=8)
def _build_fernet(keys_tuple: tuple[str, ...]) -> MultiFernet:
    return MultiFernet([Fernet(k.encode("utf-8")) for k in keys_tuple])


def get_fernet() -> MultiFernet:
    keys = _raw_keys()
    if not keys:
        if getattr(settings, "APP_ENV", "development") == "production":
            raise ImproperlyConfigured(
                "FIELD_ENCRYPTION_KEY must be set in production to encrypt/decrypt "
                "sensitive fields."
            )
        digest = hashlib.sha256(str(settings.SECRET_KEY).encode("utf-8")).digest()
        keys = [base64.urlsafe_b64encode(digest).decode("ascii")]
    return _build_fernet(tuple(keys))


def encrypt_value(plaintext: str) -> str:
    if plaintext.startswith(ENCRYPTED_PREFIX):
        return plaintext
    token = get_fernet().encrypt(plaintext.encode("utf-8")).decode("ascii")
    return f"{ENCRYPTED_PREFIX}{token}"


def decrypt_value(value: str) -> str:
    if not value.startswith(ENCRYPTED_PREFIX):
        return value
    token = value[len(ENCRYPTED_PREFIX) :].encode("ascii")
    try:
        return get_fernet().decrypt(token).decode("utf-8")
    except InvalidToken as exc:
        raise ValueError(
            "Unable to decrypt field value with configured FIELD_ENCRYPTION_KEY."
        ) from exc


def rotate_token(value: str) -> str:
    """Re-encrypt an encrypted value under the current primary Fernet key."""
    if not value or not value.startswith(ENCRYPTED_PREFIX):
        return encrypt_value(value) if value else value
    token = value[len(ENCRYPTED_PREFIX) :].encode("ascii")
    rotated = get_fernet().rotate(token).decode("ascii")
    return f"{ENCRYPTED_PREFIX}{rotated}"


class EncryptedCharField(models.TextField):
    """Text-backed CharField whose non-empty values are Fernet-encrypted at rest.

    Backed by `TEXT` in SQL so ciphertext (~120+ bytes) never exceeds short
    VARCHAR limits such as `ifsc_code` (15) or `uan` (20). Empty strings stay
    `""` so `.exclude(field="")` and blank-string truthiness remain unchanged.
    """

    def from_db_value(self, value: Any, expression: Any, connection: Any) -> str | None:
        if value is None or value == "":
            return value
        return decrypt_value(str(value))

    def to_python(self, value: Any) -> str | None:
        if value is None or value == "":
            return value
        text = str(value)
        if text.startswith(ENCRYPTED_PREFIX):
            return decrypt_value(text)
        return text

    def get_prep_value(self, value: Any) -> str | None:
        if value is None or value == "":
            return value
        return encrypt_value(str(value))


class EncryptedTextField(EncryptedCharField):
    """Encrypted arbitrary-length text field."""


class EncryptedDecimalField(models.TextField):
    """Text-backed Decimal field stored Fernet-encrypted at rest."""

    def __init__(
        self,
        *args: Any,
        max_digits: int | None = None,
        decimal_places: int | None = None,
        **kwargs: Any,
    ) -> None:
        self.max_digits = max_digits
        self.decimal_places = decimal_places
        super().__init__(*args, **kwargs)

    def deconstruct(self) -> tuple[str, str, list[Any], dict[str, Any]]:
        name, path, args, kwargs = super().deconstruct()
        if self.max_digits is not None:
            kwargs["max_digits"] = self.max_digits
        if self.decimal_places is not None:
            kwargs["decimal_places"] = self.decimal_places
        return name, path, args, kwargs

    def from_db_value(self, value: Any, expression: Any, connection: Any) -> Decimal | None:
        if value is None or value == "":
            return None
        return Decimal(decrypt_value(str(value)))

    def to_python(self, value: Any) -> Decimal | None:
        if value is None or value == "":
            return None
        if isinstance(value, Decimal):
            return value
        text = str(value)
        if text.startswith(ENCRYPTED_PREFIX):
            text = decrypt_value(text)
        return Decimal(text)

    def get_prep_value(self, value: Any) -> str | None:
        if value is None or value == "":
            return None
        return encrypt_value(str(Decimal(str(value))))

    def pre_save(self, model_instance: models.Model, add: bool) -> Any:
        val = getattr(model_instance, self.attname)
        coerced = self.to_python(val)
        setattr(model_instance, self.attname, coerced)
        return coerced

    def formfield(self, **kwargs: Any) -> Any:
        defaults: dict[str, Any] = {"form_class": forms.DecimalField}
        defaults.update(kwargs)
        return super(models.TextField, self).formfield(**defaults)


class EncryptedFloatField(models.TextField):
    """Text-backed float field stored Fernet-encrypted at rest.

    Preserves exact IEEE-754 float round-tripping (`repr` / `float`) for
    the migrated HR payroll engine.
    """

    def from_db_value(self, value: Any, expression: Any, connection: Any) -> float | None:
        if value is None or value == "":
            return None
        return float(decrypt_value(str(value)))

    def to_python(self, value: Any) -> float | None:
        if value is None or value == "":
            return None
        if isinstance(value, float):
            return value
        if isinstance(value, (int, Decimal)):
            return float(value)
        text = str(value)
        if text.startswith(ENCRYPTED_PREFIX):
            text = decrypt_value(text)
        return float(text)

    def get_prep_value(self, value: Any) -> str | None:
        if value is None or value == "":
            return None
        return encrypt_value(repr(float(value)))

    def pre_save(self, model_instance: models.Model, add: bool) -> Any:
        val = getattr(model_instance, self.attname)
        coerced = self.to_python(val)
        setattr(model_instance, self.attname, coerced)
        return coerced

    def formfield(self, **kwargs: Any) -> Any:
        defaults: dict[str, Any] = {"form_class": forms.FloatField}
        defaults.update(kwargs)
        return super(models.TextField, self).formfield(**defaults)

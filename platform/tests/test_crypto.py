"""Tests for field-level encryption (Z2) and HR sensitive-field masking."""

from __future__ import annotations

from datetime import date
from decimal import Decimal

import pytest
from cryptography.fernet import Fernet
from django.db import connection
from shared.crypto import ENCRYPTED_PREFIX, _build_fernet, rotate_token

pytestmark = pytest.mark.django_db


def test_encrypted_fields_store_ciphertext_and_round_trip(tenant, settings):
    key1 = Fernet.generate_key().decode()
    settings.FIELD_ENCRYPTION_KEY = key1
    _build_fernet.cache_clear()

    from hr.backend.models import Employee

    emp = Employee.objects.create(
        tenant=tenant,
        employee_code="ENC-001",
        employee_name="Kavitha",
        date_of_joining=date(2026, 2, 1),
        salary=28500.75,
        pf_number="TN/CBE/12345",
        uan="100998877665",
        esic_number="3100123456",
        bank_account="987654321012",
        ifsc_code="HDFC0001234",
        face_embedding="[0.1, 0.2, 0.3]",
    )

    with connection.cursor() as cursor:
        cursor.execute(
            "SELECT salary, pf_number, uan, bank_account, ifsc_code, face_embedding "
            "FROM hr_employee WHERE id = %s",
            [emp.pk.hex],
        )
        raw = cursor.fetchone()

    for cell in raw:
        assert str(cell).startswith(ENCRYPTED_PREFIX)
    assert "28500" not in str(raw[0])
    assert "987654321012" not in str(raw[3])

    emp.refresh_from_db()
    assert emp.salary == 28500.75
    assert emp.pf_number == "TN/CBE/12345"
    assert emp.uan == "100998877665"
    assert emp.bank_account == "987654321012"
    assert emp.ifsc_code == "HDFC0001234"
    assert emp.face_embedding == "[0.1, 0.2, 0.3]"


def test_multifernet_key_rotation_decrypts_old_and_rotates(tenant, settings):
    old_key = Fernet.generate_key().decode()
    new_key = Fernet.generate_key().decode()

    settings.FIELD_ENCRYPTION_KEY = old_key
    _build_fernet.cache_clear()
    from hr.backend.models import Employee

    emp = Employee.objects.create(
        tenant=tenant,
        employee_code="ROT-001",
        employee_name="Surya",
        date_of_joining=date(2026, 3, 1),
        salary=19000.0,
        bank_account="555566667777",
    )

    # Rotate: new_key first, old_key second.
    settings.FIELD_ENCRYPTION_KEY = f"{new_key},{old_key}"
    _build_fernet.cache_clear()

    emp.refresh_from_db()
    assert emp.salary == 19000.0
    assert emp.bank_account == "555566667777"

    # Re-saving encrypts under new_key; removing old_key still decrypts!
    emp.save()
    settings.FIELD_ENCRYPTION_KEY = new_key
    _build_fernet.cache_clear()
    emp.refresh_from_db()
    assert emp.salary == 19000.0
    assert emp.bank_account == "555566667777"

    rotated = rotate_token("plain")
    assert rotated.startswith(ENCRYPTED_PREFIX)


def test_encrypted_decimal_field_round_trip():
    from shared.crypto import EncryptedDecimalField

    field = EncryptedDecimalField(max_digits=12, decimal_places=2)
    prep = field.get_prep_value(Decimal("12345.67"))
    assert prep.startswith(ENCRYPTED_PREFIX)
    assert field.from_db_value(prep, None, None) == Decimal("12345.67")


def test_employee_serializer_masks_sensitive_fields_without_permission(
    make_user, tenant, make_role, grant, auth_client, owner_role
):
    from hr.backend.models import Employee

    Employee.objects.create(
        tenant=tenant,
        employee_code="MSK-001",
        employee_name="Divya",
        date_of_joining=date(2026, 4, 1),
        salary=35000.0,
        pf_number="PF123456",
        uan="UAN987654",
        esic_number="ESI456789",
        bank_account="0000111122223333",
        ifsc_code="SBIN0004321",
    )

    reader = make_user(email="hrread@acme.test", username="hrread", tenant=tenant)
    grant(reader, make_role(tenant, "hr-basic-reader", ["hr.employee.read"]))
    resp = auth_client(reader).get("/api/v1/hr/employees/")
    assert resp.status_code == 200
    row = resp.json()["data"][0]
    assert row["salary"] is None
    assert row["bank_account"] == "XXXX3333"
    assert row["ifsc_code"] == "XXXX4321"
    assert row["pf_number"] == "XXXX3456"
    assert row["uan"] == "XXXX7654"
    assert row["esic_number"] == "XXXX6789"

    owner = make_user(email="hrowner@acme.test", username="hrowner", tenant=tenant)
    grant(owner, owner_role)
    owner_resp = auth_client(owner).get("/api/v1/hr/employees/")
    assert owner_resp.status_code == 200
    owner_row = owner_resp.json()["data"][0]
    assert owner_row["salary"] == 35000.0
    assert owner_row["bank_account"] == "0000111122223333"

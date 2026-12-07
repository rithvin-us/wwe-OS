"""Sample company: a separate tenant filled with made-up records.

The operator flips one switch in Settings to see what the platform looks like
with a working company in it. They are signed in as a sample-only user that
belongs to a sample tenant of its own, so every screen reads real API data,
yet nothing made up ever touches the real company's rows: tenant scoping
already keeps the two apart.

The tenancy capability owns the sample tenant and its user; it holds no
business data. It publishes `Events.SAMPLE_DATA_REQUESTED` and each module
seeds its own records (rule 2: modules never import each other).
"""

from __future__ import annotations

import datetime
from typing import Any

from django.db import transaction
from shared import context
from shared.events import Events, publish
from shared.exceptions import ValidationError
from shared.services import BaseService
from users.models import User

from tenancy.models import SAMPLE_OF_KEY, CompanyProfile, Tenant

SEEDED_MONTH = "sample_seeded_month"


def is_sample_tenant(tenant: Tenant | None) -> bool:
    return bool(tenant is not None and (tenant.config or {}).get(SAMPLE_OF_KEY))


class SampleCompanyService(BaseService):
    def enter(self, *, user: User, ip: str | None, user_agent: str) -> dict[str, Any]:
        """Prepare the sample company for `user`'s company; return its tokens."""
        real = user.tenant
        if real is None:
            raise ValidationError("Your account has no company yet.")
        if is_sample_tenant(real):
            raise ValidationError("You are already looking at sample data.")

        with transaction.atomic():
            tenant = self._sample_tenant(real)
            owner = self._sample_owner(user, tenant)
        self._fill(tenant, owner)

        from auth.services import AuthService

        return AuthService().issue_tokens(owner, remember_me=False, ip=ip, user_agent=user_agent)

    def _sample_tenant(self, real: Tenant) -> Tenant:
        tenant, created = Tenant.all_objects.get_or_create(
            slug=f"{real.slug}-sample"[:80],
            defaults={
                "name": real.name,
                "timezone": real.timezone,
                "currency": real.currency,
                "locale": real.locale,
                "config": {SAMPLE_OF_KEY: str(real.id)},
            },
        )
        if created:
            # Same setup a real company gets (finance seeds its chart of
            # accounts here), so the sample ledger posts like the real one.
            publish(Events.TENANT_CREATED, instance=tenant)
        CompanyProfile.objects.get_or_create(
            tenant=tenant,
            defaults={
                "legal_name": f"{real.name} (sample)",
                "city": "Chennai",
                "country": "IN",
            },
        )
        return tenant

    def _sample_owner(self, user: User, tenant: Tenant) -> User:
        owner, created = User.objects.get_or_create(
            email=f"sample+{user.id.hex}@sample.invalid",
            defaults={
                "username": f"sample-{user.id.hex[:12]}",
                "tenant": tenant,
                "status": "active",
                "is_email_verified": True,
            },
        )
        if created:
            # Reachable only through this switch: there is no password to
            # sign in with.
            owner.set_unusable_password()
            owner.save(update_fields=["password"])
            from roles.models import Role
            from roles.services import RoleService

            role = Role.objects.filter(slug="owner").first()
            if role is not None:
                RoleService().assign_role(user=owner, role=role)
        return owner

    def _fill(self, tenant: Tenant, owner: User) -> None:
        """Seed once a month: records are dated relative to today, so a new
        month adds that month's attendance, bills and invoices. Seeders are
        critical subscribers: if one fails, the whole fill rolls back and the
        switch reports the error instead of opening a half-empty company."""
        today = datetime.date.today()
        month = today.strftime("%Y-%m")
        if (tenant.config or {}).get(SEEDED_MONTH) == month:
            return
        # tenant_context restores the caller's whole context afterwards.
        with context.tenant_context(tenant), transaction.atomic():
            context.set_context(user=owner)
            publish(Events.SAMPLE_DATA_REQUESTED, tenant=tenant, owner=owner, today=today)
        tenant.config = {**(tenant.config or {}), SEEDED_MONTH: month}
        tenant.save(update_fields=["config", "updated_at"])


# --------------------------------------------------------------------------- #
# Helpers for module seeders (called from their SAMPLE_DATA_REQUESTED handler).
# --------------------------------------------------------------------------- #


def record_sample_activity(
    *,
    action: str,
    module: str,
    instance: Any,
    changes: dict[str, Any] | None = None,
) -> None:
    """One timeline entry for a seeded record. Dated now: the audit log is
    append-only (a database trigger refuses any rewrite), sample or not."""
    from audit.services import AuditService

    AuditService().record(
        action=action,
        module=module,
        object_type=type(instance).__name__,
        object_id=str(instance.pk),
        changes=changes or {},
    )


def month_back(today: datetime.date, months: int) -> tuple[int, int]:
    """(year, month) `months` before today's month."""
    index = today.year * 12 + (today.month - 1) - months
    return index // 12, index % 12 + 1


def sample_pdf(title: str, lines: list[str]) -> bytes:
    """A one-page PDF headed SAMPLE, so a seeded document opens to something
    readable that cannot be mistaken for a real one."""

    def escape(text: str) -> str:
        return text.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")

    rows = ["SAMPLE DOCUMENT - NOT A REAL RECORD", "", title, "", *lines]
    text = "BT /F1 12 Tf 56 780 Td 16 TL " + " ".join(f"({escape(r)}) '" for r in rows) + " ET"
    objects = [
        "<< /Type /Catalog /Pages 2 0 R >>",
        "<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        "<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] "
        "/Resources << /Font << /F1 4 0 R >> >> /Contents 5 0 R >>",
        "<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
        f"<< /Length {len(text)} >>\nstream\n{text}\nendstream",
    ]
    out = "%PDF-1.4\n"
    offsets = []
    for number, body in enumerate(objects, start=1):
        offsets.append(len(out))
        out += f"{number} 0 obj\n{body}\nendobj\n"
    xref = len(out)
    out += f"xref\n0 {len(objects) + 1}\n0000000000 65535 f \n"
    out += "".join(f"{offset:010d} 00000 n \n" for offset in offsets)
    out += f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF\n"
    return out.encode("latin-1")


def store_sample_pdf(*, module: str, filename: str, title: str, lines: list[str], owner) -> Any:
    from storage.services import StorageService

    return StorageService().store(
        data=sample_pdf(title, lines),
        filename=filename,
        content_type="application/pdf",
        module=module,
        uploaded_by=owner,
    )

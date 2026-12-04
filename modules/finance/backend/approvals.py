"""Finance approval source: clean, uncorrected imported invoices ready to commit (W2)."""

from __future__ import annotations

from collections.abc import Iterable

from approvals.registry import Approval, ApprovalSource, register
from audit.diff import diff

from finance.backend.models import InvoiceImportItem, InvoiceImportItemStatus


def _uncorrected_import_pending(tenant) -> Iterable[Approval]:
    from finance.backend.services.invoice_import import InvoiceImportService

    qs = (
        InvoiceImportItem.objects.filter(
            status=InvoiceImportItemStatus.EXTRACTED,
            invoice__isnull=True,
        )
        .select_related("batch", "tenant")
        .order_by("created_at")
    )
    if tenant is not None:
        qs = qs.filter(tenant=tenant)

    svc = InvoiceImportService()
    for item in qs:
        initial = svc._build_draft_from_extraction(item.raw_extraction or {}, tenant=item.tenant)
        if diff(initial, item.proposed or {}):
            # Operator already edited this draft — it is no longer an untouched extraction.
            continue
        title_num = item.proposed_number or item.original_filename or "Imported invoice"
        yield Approval(
            kind="finance.invoice_import",
            object_id=str(item.pk),
            title=f"{title_num} · ₹{item.proposed_total:.2f}",
            requester=item.batch.label or "Invoice import",
            submitted_at=item.created_at,
            priority="normal",
            current_step="Approve & commit to register",
            url=f"/invoices/import/{item.batch_id}",
            extra={
                "batch_id": str(item.batch_id),
                "proposed_number": item.proposed_number,
                "proposed_total": str(item.proposed_total),
                "confidence_score": str(item.confidence_score),
            },
        )


def _import_decide(object_id: str, *, approve: bool, actor, note: str = "") -> None:
    from finance.backend.services.invoice_import import InvoiceImportService

    item = InvoiceImportItem.objects.get(pk=object_id)
    if approve:
        InvoiceImportService().commit_item(item=item, actor=actor)
    else:
        item.status = InvoiceImportItemStatus.NEEDS_ATTENTION
        item.error_message = (note or "Rejected during approval review.").strip()[:500]
        item.save(update_fields=["status", "error_message", "updated_at"])
        InvoiceImportService()._refresh_batch_status(item.batch)


def register_approvals() -> None:
    register(
        ApprovalSource(
            kind="finance.invoice_import",
            label="Imported invoice",
            view_permission="finance.invoice.read",
            decide_permission="finance.invoice.import",
            pending=_uncorrected_import_pending,
            decide=_import_decide,
        )
    )

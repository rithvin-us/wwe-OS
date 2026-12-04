"""A4: Audit coverage guard across every business module's write endpoints."""

from __future__ import annotations

import pytest
from audit.models import AuditLog
from django.core.files.uploadedfile import SimpleUploadedFile

pytestmark = pytest.mark.django_db


def _pdf_upload(name: str = "sample.pdf") -> SimpleUploadedFile:
    return SimpleUploadedFile(name, b"%PDF-1.4\n%test\n", content_type="application/pdf")


# Explicit registry of module write endpoints and the AuditLog action each
# produces. Adding a new module write endpoint requires registering it here.
AUDITED_WRITE_OPERATIONS = [
    ("hr", "employee.create", "hr.employee.created"),
    ("hr", "employee.update", "hr.employee.updated"),
    ("hr", "leave.request", "hr.leave.requested"),
    ("hr", "leave.decide", "hr.leave.approved"),
    ("hr", "employee.offboard", "hr.employee.offboarded"),
    ("purchase", "bill.upload", "purchase.bill.ingested"),
    ("purchase", "bill.update", "purchase.bill.processed"),
    ("purchase", "bill.approve", "purchase.bill.approved"),
    ("purchase", "bill.mark_paid", "purchase.bill.paid"),
    ("purchase", "bill.unmark_paid", "purchase.bill.unpaid"),
    ("purchase", "bill.delete", "purchase.bill.deleted"),
    ("finance", "invoice.create", "finance.invoice_generated"),
    ("finance", "invoice.update", "finance.invoice_corrected"),
    ("finance", "invoice.mark_paid", "finance.invoice_paid"),
    ("finance", "invoice.cancel", "finance.invoice_cancelled"),
    ("documents", "document.create", "documents.created"),
    ("documents", "document.update", "documents.updated"),
    ("documents", "document.archive", "documents.archived"),
    ("contracts", "contract.create", "contracts.created"),
    ("contracts", "contract.update", "contracts.updated"),
    ("contracts", "contract.summarize", "contracts.summarized"),
    ("inventory", "item.create", "inventory.item_created"),
    ("inventory", "item.update", "inventory.item_updated"),
    ("inventory", "item.receive", "inventory.stock_moved"),
    ("assets", "asset.create", "assets.created"),
    ("assets", "asset.update", "assets.updated"),
    ("assets", "asset.assign", "assets.assigned"),
]


def test_every_module_write_endpoint_records_expected_audit_action(
    make_user, tenant, owner_role, grant, auth_client
):
    owner = make_user(email="auditcov@acme.test", username="auditcov", tenant=tenant)
    grant(owner, owner_role)
    client = auth_client(owner)

    recorded: list[tuple[str, str, str]] = []

    def assert_added(module: str, op: str, expected_action: str, fn):
        before_ids = set(AuditLog.objects.filter(tenant=tenant).values_list("id", flat=True))
        res = fn()
        new_rows = list(
            AuditLog.objects.filter(
                tenant=tenant,
                action=expected_action,
            ).exclude(id__in=before_ids)
        )
        assert len(new_rows) >= 1, f"{module}.{op} did not record audit action {expected_action!r}"
        recorded.append((module, op, expected_action))
        return res, new_rows[-1]

    # --- HR ---
    emp_resp, _ = assert_added(
        "hr",
        "employee.create",
        "hr.employee.created",
        lambda: client.post(
            "/api/v1/hr/employees/",
            {
                "employee_code": "AUD-01",
                "employee_name": "Arun",
                "date_of_joining": "2026-01-05",
                "salary": 22000,
            },
            format="json",
        ),
    )
    assert emp_resp.status_code == 201
    emp_id = emp_resp.json()["data"]["id"]

    upd_resp, upd_audit = assert_added(
        "hr",
        "employee.update",
        "hr.employee.updated",
        lambda: client.patch(
            f"/api/v1/hr/employees/{emp_id}/",
            {"designation": "Lead Operator", "salary": 24000},
            format="json",
        ),
    )
    assert upd_resp.status_code == 200
    assert upd_audit.changes["designation"] == {"from": "Operator", "to": "Lead Operator"}
    assert upd_audit.changes["salary"]["redacted"] is True

    # Leave request + decide
    client.get("/api/v1/hr/leave/types/")  # seeds defaults
    leave_type_id = client.get("/api/v1/hr/leave/types/").json()["data"][0]["id"]
    lv_resp, _ = assert_added(
        "hr",
        "leave.request",
        "hr.leave.requested",
        lambda: client.post(
            "/api/v1/hr/leave/requests/",
            {
                "employee": emp_id,
                "leave_type": leave_type_id,
                "start_date": "2026-02-10",
                "end_date": "2026-02-11",
                "reason": "Personal",
            },
            format="json",
        ),
    )
    assert lv_resp.status_code == 201
    lv_id = lv_resp.json()["data"]["id"]

    dec_resp, dec_audit = assert_added(
        "hr",
        "leave.decide",
        "hr.leave.approved",
        lambda: client.post(
            f"/api/v1/hr/leave/requests/{lv_id}/decide/",
            {"status": "approved", "decision_note": "Approved"},
            format="json",
        ),
    )
    assert dec_resp.status_code == 200
    assert dec_audit.changes["status"] == {"from": "pending", "to": "approved"}

    off_resp, off_audit = assert_added(
        "hr",
        "employee.offboard",
        "hr.employee.offboarded",
        lambda: client.delete(f"/api/v1/hr/employees/{emp_id}/?date_of_leaving=2026-03-01"),
    )
    assert off_resp.status_code == 200
    assert off_audit.changes["status"] == {"from": "Active", "to": "Left"}

    # --- Purchase ---
    bill_resp, _ = assert_added(
        "purchase",
        "bill.upload",
        "purchase.bill.ingested",
        lambda: client.post(
            "/api/v1/purchase/bills/upload/",
            {"file": _pdf_upload("bill.pdf")},
            format="multipart",
        ),
    )
    assert bill_resp.status_code == 201
    bill_id = bill_resp.json()["data"]["id"]

    b_upd, b_upd_audit = assert_added(
        "purchase",
        "bill.update",
        "purchase.bill.processed",
        lambda: client.patch(
            f"/api/v1/purchase/bills/{bill_id}/update-bill/",
            {"seller_name": "Kaveri Pipes", "total_rate": "1500.00"},
            format="json",
        ),
    )
    assert b_upd.status_code == 200
    assert b_upd_audit.changes["seller_name"]["to"] == "Kaveri Pipes"

    _, b_app_audit = assert_added(
        "purchase",
        "bill.approve",
        "purchase.bill.approved",
        lambda: client.post(f"/api/v1/purchase/bills/{bill_id}/approve/", {}, format="json"),
    )
    assert b_app_audit.changes["approval_status"] == {"from": "pending", "to": "approved"}

    _, b_paid_audit = assert_added(
        "purchase",
        "bill.mark_paid",
        "purchase.bill.paid",
        lambda: client.post(f"/api/v1/purchase/bills/{bill_id}/mark-paid/"),
    )
    assert b_paid_audit.changes["payment_status"] == {"from": "unpaid", "to": "paid"}

    _, b_unpaid_audit = assert_added(
        "purchase",
        "bill.unmark_paid",
        "purchase.bill.unpaid",
        lambda: client.post(f"/api/v1/purchase/bills/{bill_id}/unmark-paid/"),
    )
    assert b_unpaid_audit.changes["payment_status"] == {"from": "paid", "to": "unpaid"}

    _, b_del_audit = assert_added(
        "purchase",
        "bill.delete",
        "purchase.bill.deleted",
        lambda: client.delete(f"/api/v1/purchase/bills/{bill_id}/"),
    )
    assert b_del_audit.changes["seller_name"] == {"from": "Kaveri Pipes", "to": None}

    # --- Finance ---
    cust_resp = client.post(
        "/api/v1/finance/customers/",
        {"name": "Metro Water", "address": "Coimbatore", "gstin": ""},
        format="json",
    )
    assert cust_resp.status_code == 201
    cust_id = cust_resp.json()["data"]["id"]

    inv_resp, _ = assert_added(
        "finance",
        "invoice.create",
        "finance.invoice_generated",
        lambda: client.post(
            "/api/v1/finance/invoices/",
            {
                "invoice_type": "sales",
                "invoice_date": "2026-04-10",
                "customer_id": cust_id,
                "lines": [{"description": "Pump", "quantity": 1, "rate": "1000.00"}],
            },
            format="json",
        ),
    )
    assert inv_resp.status_code == 201
    inv_id = inv_resp.json()["data"]["id"]

    inv_upd, inv_upd_audit = assert_added(
        "finance",
        "invoice.update",
        "finance.invoice_corrected",
        lambda: client.patch(
            f"/api/v1/finance/invoices/{inv_id}/",
            {
                "invoice_type": "sales",
                "invoice_date": "2026-04-10",
                "customer_id": cust_id,
                "lines": [{"description": "Pump", "quantity": 2, "rate": "1000.00"}],
            },
            format="json",
        ),
    )
    assert inv_upd.status_code == 200
    assert "total" in inv_upd_audit.changes

    assert_added(
        "finance",
        "invoice.mark_paid",
        "finance.invoice_paid",
        lambda: client.post(f"/api/v1/finance/invoices/{inv_id}/mark-paid/"),
    )

    _, inv_can_audit = assert_added(
        "finance",
        "invoice.cancel",
        "finance.invoice_cancelled",
        lambda: client.post(
            f"/api/v1/finance/invoices/{inv_id}/cancel/",
            {"reason": "Duplicate entry"},
            format="json",
        ),
    )
    assert inv_can_audit.changes["status"] == {"from": "issued", "to": "cancelled"}

    # --- Documents ---
    doc_resp, _ = assert_added(
        "documents",
        "document.create",
        "documents.created",
        lambda: client.post(
            "/api/v1/documents/documents/",
            {"file": _pdf_upload("policy.pdf"), "title": "Safety SOP", "summarize": False},
            format="multipart",
        ),
    )
    assert doc_resp.status_code == 201
    doc_id = doc_resp.json()["data"]["id"]

    assert_added(
        "documents",
        "document.update",
        "documents.updated",
        lambda: client.patch(
            f"/api/v1/documents/documents/{doc_id}/",
            {"title": "Safety SOP v2"},
            format="json",
        ),
    )
    assert_added(
        "documents",
        "document.archive",
        "documents.archived",
        lambda: client.post(f"/api/v1/documents/documents/{doc_id}/archive/"),
    )

    # --- Contracts ---
    ctr_resp, _ = assert_added(
        "contracts",
        "contract.create",
        "contracts.created",
        lambda: client.post(
            "/api/v1/contracts/contracts/",
            {"title": "AMC 2026", "counterparty": "City Corp"},
            format="json",
        ),
    )
    assert ctr_resp.status_code == 201
    ctr_id = ctr_resp.json()["data"]["id"]

    assert_added(
        "contracts",
        "contract.update",
        "contracts.updated",
        lambda: client.patch(
            f"/api/v1/contracts/contracts/{ctr_id}/",
            {"notes": "Updated terms"},
            format="json",
        ),
    )
    assert_added(
        "contracts",
        "contract.summarize",
        "contracts.summarized",
        lambda: client.post(f"/api/v1/contracts/contracts/{ctr_id}/summarize/"),
    )

    # --- Inventory ---
    item_resp, _ = assert_added(
        "inventory",
        "item.create",
        "inventory.item_created",
        lambda: client.post(
            "/api/v1/inventory/items/",
            {"name": "PVC Pipe", "sku": "PVC-100"},
            format="json",
        ),
    )
    assert item_resp.status_code == 201
    item_id = item_resp.json()["data"]["id"]

    assert_added(
        "inventory",
        "item.update",
        "inventory.item_updated",
        lambda: client.patch(
            f"/api/v1/inventory/items/{item_id}/",
            {"location": "Bay A"},
            format="json",
        ),
    )
    assert_added(
        "inventory",
        "item.receive",
        "inventory.stock_moved",
        lambda: client.post(
            f"/api/v1/inventory/items/{item_id}/receive/",
            {"quantity": 10, "reason": "Opening"},
            format="json",
        ),
    )

    # --- Assets ---
    asset_resp, _ = assert_added(
        "assets",
        "asset.create",
        "assets.created",
        lambda: client.post(
            "/api/v1/assets/assets/",
            {"name": "Submersible Pump", "asset_tag": "AST-001"},
            format="json",
        ),
    )
    assert asset_resp.status_code == 201
    asset_id = asset_resp.json()["data"]["id"]

    assert_added(
        "assets",
        "asset.update",
        "assets.updated",
        lambda: client.patch(
            f"/api/v1/assets/assets/{asset_id}/",
            {"location": "Plant 2"},
            format="json",
        ),
    )
    assert_added(
        "assets",
        "asset.assign",
        "assets.assigned",
        lambda: client.post(
            f"/api/v1/assets/assets/{asset_id}/assign/",
            {"assigned_to": "Site Team A"},
            format="json",
        ),
    )

    assert recorded == AUDITED_WRITE_OPERATIONS

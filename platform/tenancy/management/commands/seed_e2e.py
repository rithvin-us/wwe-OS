"""Seed deterministic tenant, owner user, and starter records for authenticated E2E tests (T1)."""

from __future__ import annotations

import datetime
from decimal import Decimal

from django.core.management.base import BaseCommand
from hr.backend.models import (
    Attendance,
    AttendanceStatus,
    Employee,
    LeaveRequest,
    LeaveStatus,
    LeaveType,
    PayRulesConfig,
    SalaryRule,
)
from periods.models import BusinessPeriod, PeriodStatus
from purchase.backend.models import ApprovalStatus, BillStatus, PaymentStatus, PurchaseBill, Vendor
from roles.models import Role
from roles.services import RoleService
from rules.validators import compute_gst_check_digit
from tenancy.models import CompanyProfile, Tenant
from users.models import User


class Command(BaseCommand):
    help = "Seed deterministic E2E user, tenant, and workflow records."

    def add_arguments(self, parser) -> None:
        parser.add_argument("--email", default="e2e@wwe-ops.local")
        parser.add_argument("--password", default="E2ePassw0rd!")

    def handle(self, *args, **options) -> None:
        gstin = "33ABCDE1234F1Z" + compute_gst_check_digit("33ABCDE1234F1Z")
        tenant, _ = Tenant.objects.update_or_create(
            slug="wwe-ops",
            defaults={
                "name": "WWE Operations E2E",
                "config": {"gstin": gstin},
            },
        )
        CompanyProfile.objects.get_or_create(
            tenant=tenant,
            defaults={
                "legal_name": "WWE Operations Pvt Ltd",
                "registration_number": gstin,
                "contact_email": options["email"],
                "city": "Coimbatore",
                "country": "India",
            },
        )

        owner, created = User.objects.get_or_create(
            email=options["email"],
            defaults={
                "username": "e2e_owner",
                "tenant": tenant,
                "status": "active",
                "is_email_verified": True,
                "is_staff": True,
            },
        )
        owner.tenant = tenant
        owner.status = "active"
        owner.is_email_verified = True
        owner.set_password(options["password"])
        owner.save()

        owner_role = Role.objects.filter(slug="owner").first()
        if owner_role is not None:
            RoleService().assign_role(user=owner, role=owner_role)

        # Open period for today's month
        today = datetime.date.today()
        BusinessPeriod.objects.get_or_create(
            tenant=tenant,
            year=today.year,
            month=today.month,
            defaults={"status": PeriodStatus.OPEN},
        )

        # HR employee + attendance + pending leave request
        PayRulesConfig.objects.get_or_create(
            tenant=tenant, effective_from=datetime.date(2025, 1, 1)
        )
        employee, _ = Employee.objects.get_or_create(
            tenant=tenant,
            employee_code="E2E-001",
            defaults={
                "employee_name": "Priya Nair",
                "department": "Operations",
                "designation": "Plant Engineer",
                "date_of_joining": datetime.date(2025, 1, 15),
                "salary": 32000.0,
                "bank_account": "911234567890",
                "ifsc_code": "HDFC0001234",
            },
        )
        SalaryRule.objects.get_or_create(
            tenant=tenant,
            employee=employee,
            effective_from=datetime.date(2025, 1, 1),
            defaults={
                "basic": 20000.0,
                "hra": 8000.0,
                "conveyance_allowance": 4000.0,
            },
        )
        for day_num in range(1, min(today.day, 20) + 1):
            Attendance.objects.get_or_create(
                tenant=tenant,
                employee=employee,
                year=today.year,
                month=today.month,
                day=day_num,
                defaults={"status": AttendanceStatus.PRESENT, "shift": "G", "worked_hours": 8.0},
            )

        casual_leave, _ = LeaveType.objects.get_or_create(
            tenant=tenant,
            code="CL",
            defaults={"name": "Casual Leave", "default_annual_quota": 12.0, "is_paid": True},
        )
        if not LeaveRequest.objects.filter(
            tenant=tenant, employee=employee, status=LeaveStatus.PENDING
        ).exists():
            LeaveRequest.objects.create(
                tenant=tenant,
                employee=employee,
                leave_type=casual_leave,
                start_date=today,
                end_date=today,
                days=1.0,
                reason="Family errand (E2E seeded)",
                status=LeaveStatus.PENDING,
            )

        # Purchase vendor + processed pending-approval bill + needs-attention bill
        vendor, _ = Vendor.objects.get_or_create(
            tenant=tenant,
            name="Kaveri Pipes & Fittings",
            defaults={"gst_number": gstin},
        )
        PurchaseBill.objects.get_or_create(
            tenant=tenant,
            seller_name="Kaveri Pipes & Fittings",
            invoice_number="KP-E2E-001",
            defaults={
                "vendor": vendor,
                "purchase_date": today,
                "due_date": today + datetime.timedelta(days=10),
                "total_rate": Decimal("1180.00"),
                "tax_amount": Decimal("180.00"),
                "cgst": Decimal("90.00"),
                "sgst": Decimal("90.00"),
                "gst_number": gstin,
                "status": BillStatus.PROCESSED,
                "approval_status": ApprovalStatus.PENDING,
                "payment_status": PaymentStatus.UNPAID,
                "confidence_score": Decimal("0.95"),
                "verification": [
                    {
                        "code": "gstin_valid",
                        "passed": True,
                        "message": "GSTIN checksum is valid.",
                        "field": "gst_number",
                    }
                ],
                "field_regions": {
                    "vendor": {"page": 1, "x": 0.08, "y": 0.08, "width": 0.45, "height": 0.06},
                    "invoice_number": {
                        "page": 1,
                        "x": 0.62,
                        "y": 0.12,
                        "width": 0.28,
                        "height": 0.05,
                    },
                },
            },
        )

        self.stdout.write(
            self.style.SUCCESS(
                f"E2E seed ready: user={options['email']} tenant={tenant.slug}"
            )
        )

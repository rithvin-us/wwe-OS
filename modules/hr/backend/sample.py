"""HR records for the sample company (see `tenancy.sample`).

A dozen people across the plant, two months of attendance, last month's
payroll run through the real engine, and a few leave and expense requests
waiting on the operator. Idempotent: codes and dates are fixed, so a re-run
only adds what is missing (the current month's days).
"""

from __future__ import annotations

import calendar
import datetime
import random
from typing import Any

from shared.events import Events, subscribe
from tenancy.sample import month_back, record_sample_activity

from hr.backend.models import (
    Attendance,
    AttendanceStatus,
    Employee,
    ExpenseClaim,
    LeaveRequest,
    LeaveStatus,
    LeaveType,
    PayRulesConfig,
    SalaryRule,
)

# code, name, department, designation, monthly salary, years of service
PEOPLE = [
    ("SMP-001", "Arun Kumar", "Operations", "Plant Supervisor", 42000, 6),
    ("SMP-002", "Lakshmi Narayanan", "Operations", "Plant Engineer", 36000, 4),
    ("SMP-003", "Priya Raman", "Accounts", "Accounts Executive", 30000, 3),
    ("SMP-004", "Mohammed Irfan", "Maintenance", "Electrician", 24000, 5),
    ("SMP-005", "Kavitha Selvam", "Operations", "Lab Chemist", 28000, 2),
    ("SMP-006", "Suresh Babu", "Maintenance", "Fitter", 21000, 7),
    ("SMP-007", "Deepa Krishnan", "Stores", "Storekeeper", 22000, 3),
    ("SMP-008", "Vignesh Murugan", "Operations", "Operator", 18500, 1),
    ("SMP-009", "Anitha Joseph", "Site services", "Site Coordinator", 26000, 2),
    ("SMP-010", "Ramesh Pandian", "Operations", "Operator", 18000, 4),
    ("SMP-011", "Saranya Devi", "Accounts", "Billing Assistant", 20000, 1),
    ("SMP-012", "Karthik Subramani", "Site services", "Field Technician", 19500, 2),
]


def register() -> None:
    subscribe(Events.SAMPLE_DATA_REQUESTED, seed_sample, critical=True)


def seed_sample(*, tenant, owner, today: datetime.date, **_: Any) -> None:
    PayRulesConfig.objects.get_or_create(tenant=tenant, effective_from=datetime.date(2025, 1, 1))
    employees = [_employee(tenant, row, today) for row in PEOPLE]

    last_year, last_month = month_back(today, 1)
    _attendance(
        tenant, employees, last_year, last_month, calendar.monthrange(last_year, last_month)[1]
    )
    _attendance(tenant, employees, today.year, today.month, today.day - 1)

    from hr.backend.services.payroll_engine import PayrollEngine

    PayrollEngine(tenant_id=tenant.id).generate_payroll(last_year, last_month)

    casual, _ = LeaveType.objects.get_or_create(
        tenant=tenant,
        code="CL",
        defaults={"name": "Casual leave", "default_annual_quota": 12.0, "is_paid": True},
    )
    LeaveType.objects.get_or_create(
        tenant=tenant,
        code="SL",
        defaults={"name": "Sick leave", "default_annual_quota": 7.0, "is_paid": True},
    )
    for employee, offset, days, reason in (
        (employees[4], 3, 2, "Sister's wedding in Madurai"),
        (employees[7], 6, 1, "Bank and college admission work"),
    ):
        start = today + datetime.timedelta(days=offset)
        request, created = LeaveRequest.objects.get_or_create(
            tenant=tenant,
            employee=employee,
            start_date=start,
            defaults={
                "leave_type": casual,
                "end_date": start + datetime.timedelta(days=days - 1),
                "days": float(days),
                "reason": reason,
                "status": LeaveStatus.PENDING,
            },
        )
        if created:
            record_sample_activity(
                action="hr.leave.requested",
                module="hr",
                instance=request,
                changes={"employee": employee.employee_name, "days": days},
            )

    for employee, days_ago, amount, category, note in (
        (employees[8], 2, 1840.0, "Travel", "Site visit to Hosur STP, bus and auto"),
        (employees[3], 4, 650.0, "Office Supplies", "Contactor and cable lugs, urgent"),
    ):
        claim, created = ExpenseClaim.objects.get_or_create(
            tenant=tenant,
            employee=employee,
            expense_date=today - datetime.timedelta(days=days_ago),
            defaults={"amount": amount, "category": category, "description": note},
        )
        if created:
            record_sample_activity(
                action="hr.expense.submitted",
                module="hr",
                instance=claim,
                changes={"employee": employee.employee_name, "amount": amount},
            )


def _employee(tenant, row, today: datetime.date) -> Employee:
    code, name, department, designation, salary, years = row
    joined = today.replace(day=1) - datetime.timedelta(days=365 * years + 40)
    employee, created = Employee.objects.get_or_create(
        tenant=tenant,
        employee_code=code,
        defaults={
            "employee_name": name,
            "department": department,
            "designation": designation,
            "date_of_joining": joined,
            "salary": float(salary),
            "location": "Chennai",
        },
    )
    if created:
        SalaryRule.objects.create(
            tenant=tenant,
            employee=employee,
            effective_from=joined,
            basic=round(salary * 0.5),
            hra=round(salary * 0.2),
            da=round(salary * 0.15),
            conveyance_allowance=round(salary * 0.15),
        )
        record_sample_activity(
            action="hr.employee.created",
            module="hr",
            instance=employee,
            changes={"employee": name, "designation": designation},
        )
    return employee


def _attendance(tenant, employees, year: int, month: int, last_day: int) -> None:
    for employee in employees:
        rng = random.Random(f"{employee.employee_code}-{year}-{month}")  # noqa: S311 - sample data, not security
        for day in range(1, last_day + 1):
            if datetime.date(year, month, day).weekday() == 6:
                status, hours, ot = AttendanceStatus.WEEKLY_OFF, 0.0, 0.0
            else:
                roll = rng.random()
                if roll < 0.04:
                    status, hours, ot = AttendanceStatus.ABSENT, 0.0, 0.0
                elif roll < 0.07:
                    status, hours, ot = AttendanceStatus.CASUAL_LEAVE, 0.0, 0.0
                else:
                    ot = 2.0 if roll > 0.9 else 0.0
                    status, hours = AttendanceStatus.PRESENT, 8.0 + ot
            Attendance.objects.get_or_create(
                tenant=tenant,
                employee=employee,
                year=year,
                month=month,
                day=day,
                defaults={"status": status, "shift": "G", "worked_hours": hours, "ot_hours": ot},
            )

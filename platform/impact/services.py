"""Impact metric aggregation, baseline calculation, and AI summary (M2–M4)."""

from __future__ import annotations

import statistics
from collections import Counter, defaultdict
from datetime import date, timedelta
from decimal import Decimal
from typing import Any

from django.db import transaction
from django.utils import timezone
from shared.services import BaseService

from impact.models import ImpactBaseline, ImpactDaily, ImpactEvent

DOC_KINDS = frozenset({"purchase_bill", "invoice_import", "email_document"})
AUTO_RUN_KINDS = frozenset({"payroll_run", "register_generation", "automation_run"})


class ImpactService(BaseService):
    def get_or_create_baseline(self, tenant) -> ImpactBaseline:
        baseline, _ = ImpactBaseline.objects.get_or_create(tenant=tenant)
        return baseline

    def update_baseline(self, tenant, data: dict[str, Any]) -> ImpactBaseline:
        baseline = self.get_or_create_baseline(tenant)
        for field in ("bill_minutes", "invoice_minutes", "attendance_minutes", "payroll_minutes"):
            if field in data:
                setattr(baseline, field, data[field])
        baseline.save()
        return baseline

    def record_event(
        self,
        *,
        tenant,
        kind: str,
        module: str,
        object_type: str = "",
        object_id: str = "",
        started_at=None,
        finished_at=None,
        touchless: bool = True,
        corrections: int = 0,
        corrected_fields: list[str] | None = None,
        is_duplicate: bool = False,
        metadata: dict[str, Any] | None = None,
    ) -> ImpactEvent | None:
        if tenant is None:
            return None
        now = timezone.now()
        started = started_at or now
        finished = finished_at or now
        if object_type and object_id and kind in DOC_KINDS:
            existing = ImpactEvent.objects.filter(
                tenant=tenant, kind=kind, object_type=object_type, object_id=str(object_id)
            ).first()
            if existing is not None:
                existing.finished_at = finished
                existing.touchless = existing.touchless and touchless
                existing.corrections += corrections
                if corrected_fields:
                    merged = list(
                        dict.fromkeys([*(existing.corrected_fields or []), *corrected_fields])
                    )
                    existing.corrected_fields = merged
                existing.is_duplicate = existing.is_duplicate or is_duplicate
                if metadata:
                    existing.metadata = {**(existing.metadata or {}), **metadata}
                existing.save()
                return existing

        return ImpactEvent.objects.create(
            tenant=tenant,
            kind=kind,
            module=module,
            object_type=object_type,
            object_id=str(object_id or ""),
            started_at=started,
            finished_at=finished,
            touchless=touchless,
            corrections=corrections,
            corrected_fields=list(corrected_fields or []),
            is_duplicate=is_duplicate,
            metadata=metadata or {},
        )

    @transaction.atomic
    def rollup(self, *, tenant=None, days: int = 30) -> int:
        """Roll `ImpactEvent` rows into `ImpactDaily` buckets for fast reads."""
        cutoff = timezone.now() - timedelta(days=days)
        qs = ImpactEvent.objects.filter(finished_at__gte=cutoff)
        if tenant is not None:
            qs = qs.filter(tenant=tenant)

        buckets: dict[tuple[Any, date, str, str], list[ImpactEvent]] = defaultdict(list)
        for ev in qs.iterator():
            buckets[(ev.tenant_id, ev.finished_at.date(), ev.kind, ev.module)].append(ev)

        updated = 0
        for (tenant_id, day, kind, module), events in buckets.items():
            durations = [
                max(0.0, (e.finished_at - e.started_at).total_seconds())
                for e in events
                if e.finished_at and e.started_at
            ]
            field_counts: Counter[str] = Counter()
            for e in events:
                for fname in e.corrected_fields or []:
                    field_counts[str(fname)] += 1
            ImpactDaily.objects.update_or_create(
                tenant_id=tenant_id,
                date=day,
                kind=kind,
                module=module,
                defaults={
                    "count": len(events),
                    "touchless_count": sum(1 for e in events if e.touchless),
                    "duplicate_count": sum(1 for e in events if e.is_duplicate),
                    "total_corrections": sum(e.corrections for e in events),
                    "median_seconds": float(statistics.median(durations)) if durations else None,
                    "field_corrections": dict(field_counts),
                },
            )
            updated += 1
        return updated

    def summary(self, *, tenant, days: int = 30) -> dict[str, Any]:
        if tenant is None:
            return self._empty_summary()

        cutoff = timezone.now() - timedelta(days=days)
        events = list(ImpactEvent.objects.filter(tenant=tenant, finished_at__gte=cutoff))
        baseline = ImpactBaseline.objects.filter(tenant=tenant).first()
        has_baseline = bool(baseline and baseline.has_any)

        doc_events = [e for e in events if e.kind in DOC_KINDS]
        docs_processed = len(doc_events)
        touchless_docs = sum(1 for e in doc_events if e.touchless)
        touchless_rate_pct = (
            round((touchless_docs / docs_processed) * 100, 1) if docs_processed > 0 else None
        )
        duplicates_caught = sum(1 for e in events if e.is_duplicate)

        durations = [
            max(0.0, (e.finished_at - e.started_at).total_seconds())
            for e in doc_events
            if e.finished_at and e.started_at
        ]
        median_seconds = round(float(statistics.median(durations)), 1) if durations else None

        auto_attendance = sum(1 for e in events if e.kind == "attendance_auto")
        manual_attendance = sum(1 for e in events if e.kind == "attendance_manual")
        total_attendance = auto_attendance + manual_attendance
        attendance_auto_pct = (
            round((auto_attendance / total_attendance) * 100, 1) if total_attendance > 0 else None
        )

        automated_runs = sum(1 for e in events if e.kind in AUTO_RUN_KINDS)

        field_counter: Counter[str] = Counter()
        for e in doc_events:
            for f in e.corrected_fields or []:
                field_counter[str(f)] += 1
        top_corrected_fields = [
            {
                "field": fname,
                "count": count,
                "rate_pct": round((count / docs_processed) * 100, 1) if docs_processed else 0.0,
            }
            for fname, count in field_counter.most_common(5)
        ]

        time_saved_minutes: float | None = None
        if has_baseline and baseline is not None:
            saved = Decimal("0")
            bill_count = sum(1 for e in doc_events if e.kind == "purchase_bill")
            inv_count = sum(1 for e in doc_events if e.kind == "invoice_import")
            payroll_count = sum(1 for e in events if e.kind == "payroll_run")
            if baseline.bill_minutes is not None:
                saved += Decimal(bill_count) * baseline.bill_minutes
            if baseline.invoice_minutes is not None:
                saved += Decimal(inv_count) * baseline.invoice_minutes
            if baseline.attendance_minutes is not None and auto_attendance > 0:
                saved += Decimal(auto_attendance) * baseline.attendance_minutes
            if baseline.payroll_minutes is not None:
                saved += Decimal(payroll_count) * baseline.payroll_minutes
            actual_handling_minutes = Decimal(str(sum(durations) / 60.0))
            time_saved_minutes = round(max(0.0, float(saved - actual_handling_minutes)), 1)

        monthly_buckets: dict[str, dict[str, Any]] = defaultdict(
            lambda: {"documents": 0, "touchless": 0, "duplicates": 0}
        )
        for e in doc_events:
            key = e.finished_at.strftime("%Y-%m")
            monthly_buckets[key]["documents"] += 1
            if e.touchless:
                monthly_buckets[key]["touchless"] += 1
            if e.is_duplicate:
                monthly_buckets[key]["duplicates"] += 1

        monthly_trend = [
            {
                "period": period,
                "documents": vals["documents"],
                "touchless_rate_pct": (
                    round((vals["touchless"] / vals["documents"]) * 100, 1)
                    if vals["documents"]
                    else 0.0
                ),
                "duplicates": vals["duplicates"],
            }
            for period, vals in sorted(monthly_buckets.items())
        ]

        return {
            "window_days": days,
            "documents_processed": docs_processed,
            "touchless_rate_pct": touchless_rate_pct,
            "duplicates_caught": duplicates_caught,
            "median_processing_seconds": median_seconds,
            "attendance_auto_pct": attendance_auto_pct,
            "automated_runs": automated_runs,
            "has_baseline": has_baseline,
            "time_saved_minutes": time_saved_minutes,
            "top_corrected_fields": top_corrected_fields,
            "monthly_trend": monthly_trend,
        }

    def insight(self, *, tenant, days: int = 30) -> str:
        stats = self.summary(tenant=tenant, days=days)
        docs = stats["documents_processed"]
        if docs == 0:
            return (
                "No processed documents in this window yet — insights appear once bills "
                "or invoices flow through."
            )

        top = stats["top_corrected_fields"]
        if top:
            first = top[0]
            fallback = (
                f"{first['field']} was corrected on {first['count']} of {docs} documents "
                f"({first['rate_pct']}%); adding vendor hints will reduce manual edits."
            )
        else:
            fallback = (
                f"{docs} document(s) processed with "
                f"{stats['touchless_rate_pct'] or 0}% touchless handling."
            )

        try:
            from ai.services import AIService

            result = AIService().generate(
                module="impact",
                use_case="impact-insight",
                system=(
                    "You are an operations analyst. Write ONE concise plain-language sentence "
                    "using ONLY the provided numbers. Do not invent any figure."
                ),
                user=f"Metrics JSON: {stats}",
                tenant=tenant,
                max_tokens=120,
                temperature=0.0,
            )
            text = (result.text or "").strip()
            if not text or text.startswith("[mock:") or text.startswith("[fake:"):
                return fallback
            return text
        except Exception:
            return fallback

    @staticmethod
    def _empty_summary() -> dict[str, Any]:
        return {
            "window_days": 30,
            "documents_processed": 0,
            "touchless_rate_pct": None,
            "duplicates_caught": 0,
            "median_processing_seconds": None,
            "attendance_auto_pct": None,
            "automated_runs": 0,
            "has_baseline": False,
            "time_saved_minutes": None,
            "top_corrected_fields": [],
            "monthly_trend": [],
        }

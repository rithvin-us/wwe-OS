"""Registers the monthly Operations Impact report in the platform report catalog."""

from __future__ import annotations

from reporting.registry import ReportDefinition, register_report
from reporting.spec import ReportColumn, ReportSpec

from impact.services import ImpactService


def _build_impact_report(tenant, filters: dict) -> ReportSpec:
    days = int(filters.get("days") or 30)
    stats = ImpactService().summary(tenant=tenant, days=days)
    time_saved_display = (
        f"{stats['time_saved_minutes']:.1f} min"
        if stats["has_baseline"] and stats["time_saved_minutes"] is not None
        else "Set a baseline to see time saved"
    )
    rows = [
        {"metric": "Documents processed", "value": str(stats["documents_processed"])},
        {
            "metric": "Touchless rate",
            "value": f"{stats['touchless_rate_pct']}%"
            if stats["touchless_rate_pct"] is not None
            else "—",
        },
        {"metric": "Duplicates caught", "value": str(stats["duplicates_caught"])},
        {
            "metric": "Median processing time",
            "value": f"{stats['median_processing_seconds']} s"
            if stats["median_processing_seconds"] is not None
            else "—",
        },
        {
            "metric": "Attendance captured automatically",
            "value": f"{stats['attendance_auto_pct']}%"
            if stats["attendance_auto_pct"] is not None
            else "—",
        },
        {"metric": "Automated runs", "value": str(stats["automated_runs"])},
        {"metric": "Estimated time saved", "value": time_saved_display},
    ]
    for item in stats["top_corrected_fields"]:
        rows.append(
            {
                "metric": f"Correction rate · {item['field']}",
                "value": f"{item['count']} ({item['rate_pct']}%)",
            }
        )

    return ReportSpec(
        key="impact-monthly",
        title="Operations impact",
        module="impact",
        subtitle=f"Last {days} days · raw counts alongside baseline-backed estimates.",
        columns=[
            ReportColumn("metric", "Metric"),
            ReportColumn("value", "Measured value", align="right"),
        ],
        rows=rows,
        filters={"days": days},
    )


def register_reports() -> None:
    register_report(
        ReportDefinition(
            key="impact-monthly",
            label="Operations impact",
            module="impact",
            permission="impact.view",
            description=(
                "Documents processed, touchless rate, duplicates caught, and estimated time saved."
            ),
            build_spec=_build_impact_report,
        )
    )

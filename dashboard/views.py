"""Dashboard views: charts, print report and summary export.

Default scope is VALIDATED records only, with an explicit toggle to
include everything the current user is allowed to see.
"""
from __future__ import annotations

import json

from django.contrib.auth.decorators import login_required
from django.shortcuts import render
from django.utils import timezone

from cases.services import build_case_queryset, build_csv_response
from core.access import researcher_required
from core.audit import log_action

from .services import collect_dashboard_stats, summary_csv_sections


def _scoped_queryset(request):
    """Apply the validated-only default plus any explicit filters."""
    params = request.GET.copy()
    scope = params.get("scope") or "validated"
    if scope not in ("validated", "all"):
        scope = "validated"
    if scope == "validated":
        params["status"] = "VALIDATED"
    else:
        params.pop("status", None)
    qs, applied = build_case_queryset(request.user, params)
    applied["scope"] = scope
    return qs, applied, scope


@login_required
def dashboard(request):
    qs, applied, scope = _scoped_queryset(request)
    stats = collect_dashboard_stats(qs)
    chart_data = {
        "themes": stats["by_theme"],
        "constructs": stats["by_construct"],
        "status": stats["by_status"],
        "months": stats["by_month"],
    }
    return render(request, "dashboard/dashboard.html", {
        "stats": stats,
        "chart_data": chart_data,
        "scope": scope,
        "applied_filters": applied,
    })


@login_required
def report_print(request):
    _qs, _applied, scope = _scoped_queryset(request)
    stats = collect_dashboard_stats(_qs)
    return render(request, "dashboard/report_print.html", {
        "stats": stats,
        "scope": scope,
        "generated_at": timezone.now(),
    })


@researcher_required
def export_summary_csv(request):
    qs, applied, scope = _scoped_queryset(request)
    stats = collect_dashboard_stats(qs)
    log_action(request, action="EXPORT_CSV", target_type="dashboard_summary", target_id="summary",
               detail=f"Summary export (scope={scope}, total={stats['total']}, filters={json.dumps(applied)[:200]})")
    header = ["Section", "Value", "Count / Statistic"]
    rows = []
    for section_name, section_rows in summary_csv_sections(stats):
        for label, value in section_rows:
            rows.append([section_name, label, value])
    return build_csv_response("research_summary.csv", header, rows)

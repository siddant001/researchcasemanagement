"""Aggregation service behind the research intelligence dashboard.

All statistics are computed server-side from the caller's permitted
queryset, so dashboard counts obey the same visibility rules as lists,
exports and HTMX partials.
"""
from __future__ import annotations

import statistics
from collections.abc import Iterable

from django.db.models import Count

from cases.models import CaseVariableValue, VariableDefinition


def _count_by(qs, field: str, limit: int | None = None) -> list[tuple[str, int]]:
    rows = (
        qs.exclude(**{f"{field}__isnull": True})
        .values(f"{field}__name")
        .annotate(n=Count("id", distinct=True))
        .order_by("-n")
    )
    if limit:
        rows = rows[:limit]
    return [(row[f"{field}__name"] or "—", row["n"]) for row in rows]


def describe_number_values(values: Iterable[float]) -> dict:
    """Descriptive statistics: count, mean, median, mode, std dev, min, max."""
    values = [float(v) for v in values if v is not None]
    count = len(values)
    if count == 0:
        return {"count": 0, "mean": None, "median": None, "mode": None,
                "std_dev": None, "min": None, "max": None}
    mean = statistics.mean(values)
    median = statistics.median(values)
    try:
        mode_values = statistics.multimode(values)
        mode = round(statistics.mean(mode_values), 2) if mode_values else None
    except statistics.StatisticsError:
        mode = None
    std = statistics.stdev(values) if count > 1 else 0.0
    return {
        "count": count,
        "mean": round(mean, 2),
        "median": round(median, 2),
        "mode": mode,
        "std_dev": round(std, 2),
        "min": round(min(values), 2),
        "max": round(max(values), 2),
    }


def _variable_statistics(base_ids, definitions) -> list[dict]:
    result = []
    for definition in definitions:
        values_qs = CaseVariableValue.objects.filter(definition=definition, case_id__in=base_ids)
        entry = {
            "name": definition.name,
            "description": definition.description,
            "kind": definition.variable_type,
            "kind_display": definition.get_variable_type_display(),
            "n_cases": values_qs.count(),
        }
        if definition.variable_type == VariableDefinition.VariableType.CATEGORY:
            freq = (
                values_qs.exclude(value_category="")
                .values("value_category")
                .annotate(n=Count("id"))
                .order_by("-n")
            )
            entry["rows"] = [(row["value_category"], row["n"]) for row in freq]
        elif definition.variable_type == VariableDefinition.VariableType.NUMBER:
            numbers = list(values_qs.exclude(value_number__isnull=True).values_list("value_number", flat=True))
            entry["stats"] = describe_number_values(numbers)
        else:  # BOOLEAN
            yes = values_qs.filter(value_boolean=True).count()
            no = values_qs.filter(value_boolean=False).count()
            unset = values_qs.filter(value_boolean__isnull=True).count()
            entry["rows"] = [("Yes", yes), ("No", no), ("Not recorded", unset)]
        result.append(entry)
    return result


def collect_dashboard_stats(qs) -> dict:
    """Build every aggregate the dashboard and print report render."""
    ids = list(qs.values_list("pk", flat=True))

    status_rows = qs.values("status").annotate(n=Count("id", distinct=True)).order_by("-n")
    by_status = [(row["status"], row["n"]) for row in status_rows]

    age_rows = qs.values("age_group").annotate(n=Count("id", distinct=True)).order_by("age_group")
    by_age = [(row["age_group"], row["n"]) for row in age_rows]

    month_rows = (
        qs.values("record_year", "record_month")
        .annotate(n=Count("id", distinct=True))
        .order_by("record_year", "record_month")
    )
    by_month = [(f"{row['record_year']}-{row['record_month']:02d}", row["n"]) for row in month_rows]

    definitions = VariableDefinition.objects.filter(is_active=True).order_by("name")

    return {
        "total": qs.count(),
        "by_theme": _count_by(qs, "themes", limit=15),
        "by_construct": _count_by(qs, "constructs", limit=15),
        "by_tag": _count_by(qs, "tags", limit=15),
        "by_status": by_status,
        "by_age": by_age,
        "by_month": by_month,
        "variables": _variable_statistics(ids, definitions),
    }


def summary_csv_sections(stats: dict) -> list[tuple[str, list[tuple]]]:
    """Turn dashboard aggregates into labelled CSV sections."""
    sections: list[tuple[str, list[tuple]]] = [
        ("Overview", [("Total records", stats["total"])]),
        ("Records by theme", stats["by_theme"]),
        ("Records by construct", stats["by_construct"]),
        ("Records by tag (top 15)", stats["by_tag"]),
        ("Records by status", stats["by_status"]),
        ("Records by age band", stats["by_age"]),
        ("Records by month", stats["by_month"]),
    ]
    for variable in stats["variables"]:
        if variable["kind"] == "NUMBER":
            stats_row = variable.get("stats", {})
            rows = [
                ("count", stats_row.get("count")),
                ("mean", stats_row.get("mean")),
                ("median", stats_row.get("median")),
                ("mode", stats_row.get("mode")),
                ("std_dev", stats_row.get("std_dev")),
                ("min", stats_row.get("min")),
                ("max", stats_row.get("max")),
            ]
            sections.append((f"Variable (number): {variable['name']}", rows))
        else:
            sections.append(
                (f"Variable ({'category' if variable['kind'] == 'CATEGORY' else 'yes/no'}): {variable['name']}",
                 variable.get("rows", []))
            )
    return sections

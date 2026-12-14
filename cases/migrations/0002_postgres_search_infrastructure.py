"""PostgreSQL search infrastructure: pg_trgm extension and trigram GIN indexes.

Runs only against PostgreSQL (production / local dev). On other backends
(e.g. a disposable sqlite run) the migration is a no-op, and the code in
``cases.services`` falls back to ``icontains`` search automatically.
"""
from django.db import connection, migrations

SQL = [
    "CREATE EXTENSION IF NOT EXISTS pg_trgm;",
    "CREATE INDEX IF NOT EXISTS cases_researchcase_title_trgm_gin "
    "ON cases_researchcase USING gin (title gin_trgm_ops);",
    "CREATE INDEX IF NOT EXISTS cases_researchcase_summary_trgm_gin "
    "ON cases_researchcase USING gin (summary gin_trgm_ops);",
    "CREATE INDEX IF NOT EXISTS cases_researchcase_documentation_notes_trgm_gin "
    "ON cases_researchcase USING gin (documentation_notes gin_trgm_ops);",
]


class Migration(migrations.Migration):
    atomic = False

    dependencies = [
        ("cases", "0001_initial"),
    ]

    operations = []
    if connection.vendor == "postgresql":
        operations = [migrations.RunSQL(sql, reverse_sql=migrations.RunSQL.noop) for sql in SQL]

"""PostgreSQL search infrastructure: pg_trgm extension and trigram GIN indexes.

Runs only against PostgreSQL. On other backends (e.g. a disposable sqlite run)
the migration is a no-op, and the code in ``cases.services`` falls back to
``icontains`` search automatically.

If the PostgreSQL server does not have the ``pg_trgm`` extension installed
(some managed/embedded builds omit it), the extension step is skipped with a
warning and the trigram indexes are not created — the app still works, using
the ``icontains`` fallback. On Railway's managed Postgres ``pg_trgm`` is
available by default, so the indexes are built for fast typo-tolerant search.
"""
from django.db import connection, migrations


def _trgm_available(cursor) -> bool:
    """True when the pg_trgm extension can be installed on this server."""
    cursor.execute(
        "SELECT 1 FROM pg_available_extensions WHERE name = 'pg_trgm'"
    )
    return cursor.fetchone() is not None


def install_trigram_search(apps, schema_editor):
    if connection.vendor != "postgresql":
        return
    with connection.cursor() as cursor:
        if not _trgm_available(cursor):
            print(
                "\n  ! pg_trgm extension is not available on this PostgreSQL "
                "server.\n  ! Skipping trigram GIN indexes. Typo-tolerant "
                "search will use the icontains fallback\n  ! (slower on large "
                "datasets). Railway managed Postgres has pg_trgm by default."
            )
            return
        cursor.execute("CREATE EXTENSION IF NOT EXISTS pg_trgm;")
        for column in ("title", "summary", "documentation_notes"):
            cursor.execute(
                f"CREATE INDEX IF NOT EXISTS cases_researchcase_{column}_trgm_gin "
                f"ON cases_researchcase USING gin ({column} gin_trgm_ops);"
            )


def remove_trigram_search(apps, schema_editor):
    if connection.vendor != "postgresql":
        return
    with connection.cursor() as cursor:
        for column in ("title", "summary", "documentation_notes"):
            cursor.execute(
                f"DROP INDEX IF EXISTS cases_researchcase_{column}_trgm_gin;"
            )
        # Leave the extension in place; other databases/apps may depend on it.


class Migration(migrations.Migration):
    atomic = False

    dependencies = [
        ("cases", "0001_initial"),
    ]

    operations = [
        migrations.RunPython(install_trigram_search, remove_trigram_search),
    ]

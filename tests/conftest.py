"""Shared pytest fixtures.

Tests run against a disposable database. On a machine with PostgreSQL the
real FTS/trigram code path is exercised; on sqlite the search fallback runs
instead (documented in README — production always uses PostgreSQL).

NOTE: the test-process SECRET_KEY is set in the ROOT conftest.py — it must
exist before pytest-django imports Django settings (SA-001 fail-fast).
"""
import pytest

from accounts.models import User


@pytest.fixture(autouse=True)
def _production_settings_off(settings):
    """Keep tests on plain HTTP; skip WhiteNoise manifest (no collectstatic in tests)."""
    settings.SECURE_SSL_REDIRECT = False
    settings.DEBUG = False
    settings.STORAGES = {
        "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
        "staticfiles": {"BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"},
    }


@pytest.fixture(autouse=True)
def _fast_password_hashing(settings):
    settings.PASSWORD_HASHERS = ["django.contrib.auth.hashers.MD5PasswordHasher"]


def make_user(username: str, role: str, password: str = "test-pass-12345") -> User:
    user = User.objects.create_user(username=username, password=password)
    user.role = role
    user.save(update_fields=["role"])
    return user


@pytest.fixture
def intern(db):
    return make_user("test.intern", User.Role.INTERN)


@pytest.fixture
def researcher(db):
    return make_user("test.researcher", User.Role.RESEARCHER)


@pytest.fixture
def admin_user(db):
    return make_user("test.admin", User.Role.ADMIN)


@pytest.fixture
def case_factory(db):
    """Create a real case through the ID allocation service."""

    def _make(owner, status=None, title="Synthetic test case", **kwargs):
        from django.utils import timezone

        from cases.models import ResearchCase
        from cases.services import allocate_case_id

        defaults = {
            "title": title,
            "summary": "SYNTHETIC DEMO RECORD — test summary text.",
            "age_group": ResearchCase.AgeGroup.G26_40,
            "record_year": 2025,
            "record_month": 6,
            "source_type": ResearchCase.SourceType.CLINICAL_INTERVIEW,
            "setting": ResearchCase.Setting.CLINICAL,
            "consent_status": ResearchCase.ConsentStatus.OBTAINED,
            "documentation_notes": "",
        }
        defaults.update(kwargs)
        case = ResearchCase(
            case_id=allocate_case_id(timezone.localdate().year),
            created_by=owner,
            status=status or ResearchCase.Status.DRAFT,
            **defaults,
        )
        case.save()
        return case

    return _make

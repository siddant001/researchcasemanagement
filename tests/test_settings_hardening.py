"""SA-001 regression: production must never boot on the fallback SECRET_KEY.

config/settings.py raises ImproperlyConfigured at import when DEBUG=False
and SECRET_KEY is missing. Verified by launching manage.py in a subprocess
under three environment scenarios.
"""
import os
import subprocess
import sys

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _run_manage(env_overrides):
    env = {
        "PATH": os.environ.get("PATH", ""),
        "DATABASE_URL": "sqlite:///local.sqlite",
        "HOME": os.environ.get("HOME", "/tmp"),
    }
    env.update(env_overrides)
    return subprocess.run(
        [sys.executable, "manage.py", "check", "--deploy"],
        cwd=REPO_ROOT, env=env, capture_output=True, text=True, timeout=120,
    )


def test_missing_secret_key_blocks_production_boot():
    result = _run_manage({"DEBUG": "False"})  # SECRET_KEY deliberately absent
    assert result.returncode != 0, "boot must fail loudly without SECRET_KEY"
    assert "SECRET_KEY" in (result.stdout + result.stderr)


def test_fallback_key_also_blocked_in_production():
    result = _run_manage({"DEBUG": "False", "SECRET_KEY": "dev-only-insecure-key-change-me"})
    assert result.returncode != 0


def test_production_with_secret_key_passes_deploy_checks():
    result = _run_manage({
        "DEBUG": "False",
        "SECRET_KEY": "p" * 64,
        "ALLOWED_HOSTS": "researchcasemanagement-production.up.railway.app",
        "CSRF_TRUSTED_ORIGINS": "https://researchcasemanagement-production.up.railway.app",
    })
    assert result.returncode == 0, result.stderr
    assert "W009" not in result.stdout


def test_local_dev_without_secret_key_still_boots():
    """DEBUG=True keeps the documented zero-config local workflow working."""
    result = _run_manage({"DEBUG": "True"})
    assert result.returncode == 0, result.stderr

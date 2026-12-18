"""SA-007 regression: seed_demo must never create accounts with hardcoded
fallback passwords on a DEBUG=False deployment.

Verified by subprocess because DEBUG is read at settings-import time.
The live-deployment half of SA-007 (single login probe per demo account
against production) was executed during the audit and DENIED for all three
accounts — see SECURITY_AUDIT.md SA-007.
"""
import os
import subprocess
import sys

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _run(env_overrides):
    env = {
        "PATH": os.environ.get("PATH", ""),
        "HOME": os.environ.get("HOME", "/tmp"),
        "DATABASE_URL": "sqlite:////tmp/seed_guard.sqlite",
        "SECRET_KEY": "s" * 64,
        "ALLOWED_HOSTS": "localhost,127.0.0.1,testserver",
    }
    for f in ("/tmp/seed_guard.sqlite",):
        if os.path.exists(f):
            os.remove(f)
    env.update(env_overrides)
    subprocess.run(
        [sys.executable, "manage.py", "migrate", "--noinput"],
        cwd=REPO_ROOT, env=env, capture_output=True, text=True, timeout=180, check=True,
    )
    return subprocess.run(
        [sys.executable, "manage.py", "seed_demo"],
        cwd=REPO_ROOT, env=env, capture_output=True, text=True, timeout=300,
    )


def test_seed_refuses_default_passwords_in_production_mode():
    result = _run({"DEBUG": "False"})  # no DEMO_*_PASSWORD env vars
    assert result.returncode != 0
    assert "Refusing to seed demo accounts" in (result.stdout + result.stderr)


def test_seed_works_with_explicit_passwords_in_production_mode():
    result = _run({"DEBUG": "False",
                   "DEMO_ADMIN_PASSWORD": "Explicit-Admin-1!",
                   "DEMO_RESEARCHER_PASSWORD": "Explicit-Researcher-1!",
                   "DEMO_INTERN_PASSWORD": "Explicit-Intern-1!"})
    assert result.returncode == 0, result.stderr
    assert "Refusing to seed" not in (result.stdout + result.stderr)


def test_seed_allows_defaults_locally_with_debug_true():
    result = _run({"DEBUG": "True"})
    assert result.returncode == 0, result.stderr
    assert "DEMO_*_PASSWORD not set" in result.stdout

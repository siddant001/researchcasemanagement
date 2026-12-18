"""Settings shim for the pytest process.

pytest-django imports Django settings during its own startup hook — before
any conftest module runs. settings.py (SA-001) raises ImproperlyConfigured
when DEBUG=False without SECRET_KEY, and the test process runs with
DEBUG=False. This shim injects a dedicated test SECRET_KEY first, then
re-exports the real settings. Local manage.py commands keep using
config.settings; production (Railway) must provide SECRET_KEY explicitly.
"""
import os

os.environ.setdefault("SECRET_KEY", "audit-test-key-" + "0123456789abcdef" * 4)

from config.settings import *  # noqa: F403

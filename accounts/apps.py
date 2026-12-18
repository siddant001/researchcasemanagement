from django.apps import AppConfig


class AccountsConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "accounts"
    verbose_name = "Users and roles"

    def ready(self):
        # Connect the axes lockout signal to the audit log (accounts/signals.py).
        from . import signals  # noqa: F401

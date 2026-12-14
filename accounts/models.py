"""Custom user model with the three internship roles.

Permission matrix (from the project brief):

| Action                        | Intern | Researcher | Admin |
|-------------------------------|--------|------------|-------|
| Create and edit own drafts    | Yes    | Yes        | Yes   |
| View cases                    | Own + validated | All | All |
| Validate or return            | No     | Yes        | Yes   |
| Manage themes/constructs/vars | No     | Yes        | Yes   |
| Export                        | No     | Yes        | Yes   |
| Delete (soft delete only)     | No     | No         | Yes   |
| Manage users                  | No     | No         | Yes   |

These helpers are the single source of truth: both views and templates
call them, so permissions can never drift out of sync.
"""
from django.contrib.auth.models import AbstractUser
from django.db import models


class User(AbstractUser):
    class Role(models.TextChoices):
        INTERN = "INTERN", "Intern"
        RESEARCHER = "RESEARCHER", "Researcher"
        ADMIN = "ADMIN", "Administrator"

    role = models.CharField(max_length=20, choices=Role.choices, default=Role.INTERN)

    class Meta:
        ordering = ["username"]

    def __str__(self) -> str:
        return f"{self.username} ({self.get_role_display()})"

    # ---- role level helpers -------------------------------------------
    @property
    def is_admin_role(self) -> bool:
        return self.is_superuser or self.role == self.Role.ADMIN

    @property
    def is_researcher_role(self) -> bool:
        return self.is_admin_role or self.role == self.Role.RESEARCHER

    # ---- permission matrix --------------------------------------------
    @property
    def can_view_all_cases(self) -> bool:
        return self.is_researcher_role

    @property
    def can_validate(self) -> bool:
        return self.is_researcher_role

    @property
    def can_manage_taxonomy(self) -> bool:
        return self.is_researcher_role

    @property
    def can_export(self) -> bool:
        return self.is_researcher_role

    @property
    def can_soft_delete(self) -> bool:
        return self.is_admin_role

    @property
    def can_manage_users(self) -> bool:
        return self.is_admin_role

    def can_edit_case(self, case) -> bool:
        """Researchers/admins may edit any record; others only their own."""
        return self.is_researcher_role or case.created_by_id == self.id

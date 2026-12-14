"""URL configuration for the Research Case Management platform."""
from django.contrib import admin
from django.urls import include, path

from core.views import health

admin.site.site_header = "Research Case Management — Administration"
admin.site.site_title = "RCM Admin"
admin.site.index_title = "Platform administration"

urlpatterns = [
    path("admin/", admin.site.urls),
    path("health/", health, name="health"),
    path("accounts/", include("accounts.urls")),
    path("dashboard/", include("dashboard.urls")),
    path("", include("cases.urls")),
]

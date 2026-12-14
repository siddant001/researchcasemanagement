from django.urls import path

from . import views

app_name = "dashboard"

urlpatterns = [
    path("", views.dashboard, name="home"),
    path("report/", views.report_print, name="report"),
    path("export/summary.csv", views.export_summary_csv, name="export_summary_csv"),
]

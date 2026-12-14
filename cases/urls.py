from django.urls import path

from . import views

app_name = "cases"

urlpatterns = [
    path("", views.case_list, name="list"),
    path("table/", views.case_table, name="table"),
    path("cases/new/", views.case_create, name="create"),
    path("cases/<int:pk>/detail/", views.case_detail, name="detail"),
    path("cases/<int:pk>/edit/", views.case_edit, name="edit"),
    path("cases/<int:pk>/submit/", views.case_submit, name="submit"),
    path("cases/<int:pk>/validate/", views.case_validate, name="validate"),
    path("cases/<int:pk>/return/", views.case_return, name="return"),
    path("cases/<int:pk>/delete/", views.case_delete, name="delete"),
    path("cases/<int:pk>/notes/add/", views.note_add, name="note_add"),
    path("cases/<int:pk>/notes/<int:note_pk>/delete/", views.note_delete, name="note_delete"),
    path("cases/bulk-tag/", views.bulk_tag, name="bulk_tag"),
    path("collections/new/", views.collection_create, name="collection_create"),
    path("searches/save/", views.saved_search_create, name="saved_search_create"),
    path("searches/<int:pk>/delete/", views.saved_search_delete, name="saved_search_delete"),
    path("taxonomy/", views.taxonomy_home, name="taxonomy_home"),
    path("taxonomy/<str:kind>/add/", views.taxonomy_add, name="taxonomy_add"),
    path("taxonomy/<str:kind>/<int:pk>/edit/", views.taxonomy_edit, name="taxonomy_edit"),
    path("taxonomy/<str:kind>/<int:pk>/delete/", views.taxonomy_delete, name="taxonomy_delete"),
    path("export/cases.csv", views.export_cases_csv, name="export_csv"),
    path("export/cases.json", views.export_cases_json, name="export_json"),
]

from django.urls import path
from . import importer, views

urlpatterns = [
    path("", views.dashboard, name="dashboard"),
    path("import/", importer.import_page, name="import"),
    path("import/template/<str:kind>.csv", importer.template_csv, name="import_template"),
]

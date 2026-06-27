"""
PesaFlow — API URL configuration.
Routes are prefixed with api/v1/ for versioning.
"""

from django.contrib import admin
from django.urls import include, path

urlpatterns = [
    path("admin/", admin.site.urls),
    # API v1
    path("api/v1/", include("authentication.urls")),
    path("api/v1/", include("wallet.urls")),
    path("api/v1/", include("payments.urls")),
]

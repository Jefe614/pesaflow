"""
Authentication URL patterns.
"""

from django.urls import path

from authentication import views

urlpatterns = [
    path("auth/register", views.register, name="auth-register"),
    path("auth/token", views.login, name="auth-token"),
    path("auth/token/refresh", views.token_refresh, name="auth-token-refresh"),
]
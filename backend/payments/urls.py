"""
Payments URL patterns — deposit, withdrawal, and M-Pesa callbacks.
"""

from django.urls import path

from payments import views

urlpatterns = [
    path("payments/deposit", views.deposit, name="payment-deposit"),
    path("payments/withdraw", views.withdraw, name="payment-withdraw"),
    # M-Pesa callbacks (must be accessible without auth)
    path("payments/mpesa/callback", views.mpesa_callback, name="mpesa-callback"),
    path("payments/mpesa/result", views.mpesa_result, name="mpesa-result"),
    path("payments/mpesa/timeout", views.mpesa_timeout, name="mpesa-timeout"),
]
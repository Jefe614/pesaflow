"""
Wallet URL patterns.
"""

from django.urls import path

from wallet import views

urlpatterns = [
    path("wallet/balance", views.balance, name="wallet-balance"),
    path("wallet/transfer", views.transfer, name="wallet-transfer"),
]
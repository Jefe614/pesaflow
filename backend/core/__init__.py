"""
PesaFlow — Core package.
Celery app is imported here so tasks are auto-discovered when Django starts.
"""

from .celery import app as celery_app

__all__ = ("celery_app",)
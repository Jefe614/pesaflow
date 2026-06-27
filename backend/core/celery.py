"""
Celery application configuration for PesaFlow.

Usage:
    celery -A core worker --loglevel=info
    celery -A core beat --loglevel=info
"""

import os

from celery import Celery

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "core.settings")

app = Celery("pesaflow")

# Read config from Django settings using the CELERY namespace.
app.config_from_object("django.conf:settings", namespace="CELERY")

# Auto-discover tasks from all registered Django apps.
app.autodiscover_tasks()


@app.task(bind=True, ignore_result=True)
def debug_task(self):
    """Simple debug task to verify Celery is working."""
    print(f"Request: {self.request!r}")
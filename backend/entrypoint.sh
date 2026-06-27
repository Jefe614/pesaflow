#!/usr/bin/env bash
# ---------------------------------------------------------------------------
# PesaFlow entrypoint — runs before the main CMD.
# Handles database readiness, migrations, and initial data.
# ---------------------------------------------------------------------------
set -e

echo "==> Running entrypoint.sh"

# Move to the directory where manage.py lives
cd /app

# If using PostgreSQL, wait for it to be ready (max 30 seconds)
if [ -n "$DATABASE_URL" ] && [[ "$DATABASE_URL" == postgres://* ]]; then
    echo "==> Waiting for PostgreSQL..."
    DB_HOST=$(echo "$DATABASE_URL" | sed -n 's/.*@\([^:]*\).*/\1/p')
    DB_PORT=$(echo "$DATABASE_URL" | sed -n 's/.*:\([0-9]*\)\/.*/\1/p')
    DB_HOST=${DB_HOST:-db}
    DB_PORT=${DB_PORT:-5432}

    for i in $(seq 1 30); do
        if pg_isready -h "$DB_HOST" -p "$DB_PORT" -q 2>/dev/null; then
            echo "PostgreSQL is ready!"
            break
        fi
        echo "PostgreSQL unavailable (attempt $i/30) — sleeping"
        sleep 1
    done
fi

echo "==> Running migrations"
python manage.py migrate --noinput

echo "==> Collecting static files"
python manage.py collectstatic --noinput --clear 2>/dev/null || true

echo "==> Creating default superuser (if not exists)"
python manage.py shell -c "
from django.contrib.auth import get_user_model
User = get_user_model()
if not User.objects.filter(phone_number='254700000000').exists():
    User.objects.create_superuser('254700000000', 'admin123')
    print('Default superuser created: 254700000000 / admin123')
else:
    print('Superuser already exists')
" 2>/dev/null || echo "Superuser creation skipped"

echo "==> Entrypoint complete — handing off to CMD"
exec "$@"
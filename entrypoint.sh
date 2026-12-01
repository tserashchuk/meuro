#!/bin/sh
set -eu

mkdir -p /data /media /static
chown -R app:app /data /media /static
chmod 750 /data
find /media /static -type d -exec chmod 755 {} +
find /media /static -type f -exec chmod 644 {} +

exec gosu app sh -c 'umask 022 && python manage.py migrate --noinput && python manage.py collectstatic --noinput && exec gunicorn bep.wsgi:application --bind 0.0.0.0:8000 --workers 2 --timeout 60 --access-logfile - --error-logfile -'

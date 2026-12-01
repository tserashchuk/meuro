#!/bin/sh
set -eu

mkdir -p /data /media /static
chown -R app:app /data /media /static
chmod 750 /data
chmod 755 /media /static

exec gosu app sh -c 'python manage.py migrate --noinput && python manage.py collectstatic --noinput && exec gunicorn bep.wsgi:application --bind 0.0.0.0:8000 --workers 2 --timeout 60 --access-logfile - --error-logfile -'

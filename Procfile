web: gunicorn workos_project.wsgi --bind 0.0.0.0:$PORT --workers 2 --threads 2 --timeout 120
release: python manage.py migrate --noinput

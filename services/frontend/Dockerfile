# Build from the services folder: docker build -f frontend/Dockerfile .
FROM python:3.12-slim

WORKDIR /app

# Dependencies change rarely, so they get their own cached layer.
COPY frontend/requirements.txt .
RUN pip install --no-cache-dir --disable-pip-version-check --root-user-action=ignore -r requirements.txt

COPY gunicorn.conf.py common/ frontend/app.py ./
COPY frontend/templates ./templates
COPY frontend/static ./static

ARG APP_VERSION=dev
ENV APP_VERSION=$APP_VERSION PORT=5000 PYTHONUNBUFFERED=1

USER 10001
EXPOSE 5000
CMD ["gunicorn", "app:app"]

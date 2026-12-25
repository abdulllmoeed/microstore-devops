# Build from the services folder: docker build -f order-service/Dockerfile .
FROM python:3.12-slim

WORKDIR /app

# Dependencies change rarely, so they get their own cached layer.
COPY order-service/requirements.txt .
RUN pip install --no-cache-dir --disable-pip-version-check --root-user-action=ignore -r requirements.txt

COPY gunicorn.conf.py common/ order-service/app.py ./

ARG APP_VERSION=dev
ENV APP_VERSION=$APP_VERSION PORT=5002 PYTHONUNBUFFERED=1

USER 10001
EXPOSE 5002
CMD ["gunicorn", "app:app"]

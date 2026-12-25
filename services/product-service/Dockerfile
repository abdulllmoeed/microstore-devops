# Build from the services folder: docker build -f product-service/Dockerfile .
FROM python:3.12-slim

WORKDIR /app

# Dependencies change rarely, so they get their own cached layer.
COPY product-service/requirements.txt .
RUN pip install --no-cache-dir --disable-pip-version-check --root-user-action=ignore -r requirements.txt

COPY gunicorn.conf.py common/ product-service/app.py ./

ARG APP_VERSION=dev
ENV APP_VERSION=$APP_VERSION PORT=5001 PYTHONUNBUFFERED=1

USER 10001
EXPOSE 5001
CMD ["gunicorn", "app:app"]

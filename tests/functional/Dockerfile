FROM python:3.12-slim
WORKDIR /tests
RUN pip install --no-cache-dir --disable-pip-version-check --root-user-action=ignore \
    pytest==8.4.2 selenium==4.36.0 requests==2.32.5
COPY conftest.py test_store.py report.css ./
CMD ["pytest", "-v", "-p", "no:cacheprovider", "--junitxml=reports/functional.xml"]

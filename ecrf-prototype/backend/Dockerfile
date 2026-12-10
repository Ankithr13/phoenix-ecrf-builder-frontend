# eCRF API (and worker) image for Railway or any container host.
# Build context is this folder: ecrf-prototype/backend
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

# poppler-utils provides pdffonts, the fast "is this a scanned PDF?" check.
RUN apt-get update \
 && apt-get install -y --no-install-recommends poppler-utils \
 && rm -rf /var/lib/apt/lists/*

WORKDIR /app

# Dependencies first, so code changes do not reinstall them.
COPY pyproject.toml ./
COPY ecrf/__init__.py ecrf/__init__.py
RUN pip install .

# The code stays owned by root and read-only to the app user, on purpose:
# the app writes nothing under /app. An upload is copied to the system
# temporary folder (/tmp), read, and deleted, and the database is external
# (DATABASE_URL). Anything that does need to write under /app must chown
# that one folder here, or the container fails as soon as it tries.
COPY . .
RUN pip install --no-deps . \
 && chmod +x start.sh \
 && useradd --create-home appuser
USER appuser

ENV PORT=8000
EXPOSE 8000
CMD ["./start.sh"]

# P1 Onboarding Copilot API. Build from the repository root:
#   docker build -f apps/onboarding/Dockerfile -t onboarding .
# Base images are pinned by digest; update with infra/scripts/pin_images.py --write.
FROM python:3.12.16-slim-bookworm@sha256:44cf1793efa7c7a476bb0f2cff81443f4a072c90c1cb127e2924933daa3e8c64 AS build
COPY --from=ghcr.io/astral-sh/uv:0.11.32@sha256:df4cae8f3a96d175e2e5f992e597550000edbe78fdc2594d5cd8de1a217f504c /uv /bin/uv
ENV UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy UV_PYTHON_DOWNLOADS=never
WORKDIR /app
COPY pyproject.toml uv.lock .python-version ./
COPY packages packages
COPY apps apps
RUN uv sync --frozen --no-dev --no-editable --package onboarding
# Pinned validation artefacts (P1-6): Peppol BIS rules by commit, XSD and SchXslt by SHA-256,
# Schematron compiled to XSLT at build time. git is only needed in this stage.
RUN apt-get update \
 && apt-get install -y --no-install-recommends git \
 && rm -rf /var/lib/apt/lists/* \
 && /app/.venv/bin/python -m onboarding.validation.fetch /app/validation \
 && rm -rf /app/validation/bis/.git

FROM python:3.12.16-slim-bookworm@sha256:44cf1793efa7c7a476bb0f2cff81443f4a072c90c1cb127e2924933daa3e8c64
RUN groupadd --system --gid 10001 app \
 && useradd --system --uid 10001 --gid app --no-create-home --shell /usr/sbin/nologin app \
 && mkdir -p /data/uploads && chown 10001:10001 /data/uploads
COPY --from=build --chown=root:root /app/.venv /app/.venv
# Migrations: `docker compose run --rm onboarding-api alembic -c /app/db/alembic.ini upgrade head`
COPY --from=build --chown=root:root /app/apps/onboarding/alembic.ini /app/db/alembic.ini
COPY --from=build --chown=root:root /app/apps/onboarding/migrations /app/db/migrations
COPY --from=build --chown=root:root /app/validation /app/validation
ENV PATH=/app/.venv/bin:$PATH PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 \
    VALIDATION_ROOT=/app/validation
USER 10001:10001
EXPOSE 8000
HEALTHCHECK --interval=15s --timeout=4s --retries=5 \
  CMD ["python", "-c", "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/healthz', timeout=3)"]
CMD ["uvicorn", "onboarding.main:app", "--host", "0.0.0.0", "--port", "8000"]

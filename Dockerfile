# syntax=docker/dockerfile:1

FROM python:3.15-slim AS base
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1
WORKDIR /app

# ---- dependencies ----
FROM base AS deps
COPY requirements.txt .
RUN pip install --prefix=/install -r requirements.txt

# ---- test stage: `docker build --target test .` runs lint + unit tests ----
FROM base AS test
COPY --from=deps /install /usr/local
COPY requirements-dev.txt requirements.txt ./
RUN pip install -r requirements-dev.txt
COPY . .
RUN ruff check . && pytest -q

# ---- runtime image (default target) ----
FROM base AS runtime
RUN useradd --uid 10001 --create-home appuser \
    && mkdir /data \
    && chown appuser /data
COPY --from=deps /install /usr/local
COPY app.py .
COPY templates templates
COPY static static

ENV DATABASE_PATH=/data/tickets.db \
    PORT=8083
VOLUME ["/data"]
USER 10001
EXPOSE 8083

HEALTHCHECK --interval=30s --timeout=3s --start-period=10s --retries=3 \
  CMD python -c "import os, urllib.request; urllib.request.urlopen('http://127.0.0.1:%s/healthz' % os.environ.get('PORT', '8083'), timeout=2)"

CMD ["sh", "-c", "exec gunicorn --bind 0.0.0.0:${PORT} --workers 1 --threads 4 app:app"]

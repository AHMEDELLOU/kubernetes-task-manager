# Rebuild regularly; the security gate blocks vulnerable dependency/base versions.
FROM python:3.12-alpine@sha256:8ea337a99444fc4d089a571dd73050334cc573ce2f5cc21ab8bf1d77ca4fbdcf AS builder
WORKDIR /build
COPY requirements.txt .
RUN pip wheel --only-binary=:all: --no-cache-dir --wheel-dir /wheels -r requirements.txt

FROM python:3.12-alpine@sha256:8ea337a99444fc4d089a571dd73050334cc573ce2f5cc21ab8bf1d77ca4fbdcf
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1
RUN addgroup -g 10001 taskmanager && adduser -D -H -u 10001 -G taskmanager taskmanager
WORKDIR /app
COPY --from=builder /wheels /wheels
COPY requirements.txt .
RUN pip install --no-cache-dir --no-index --find-links=/wheels -r requirements.txt && rm -rf /wheels
COPY --chown=10001:10001 app ./app
USER 10001:10001
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=6s --start-period=20s CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health/ready', timeout=5)"
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--no-server-header"]

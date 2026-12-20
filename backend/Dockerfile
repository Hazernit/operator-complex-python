FROM python:3.12.16-slim-bookworm@sha256:632b142d1919e68b62ff253ce73cec78dc0ea7ae7809f096f50e36311ac3d0b2 AS base

FROM base AS build
WORKDIR /build
COPY requirements-container-build.lock requirements-container.lock ./
RUN python -m pip install --no-cache-dir --require-hashes --only-binary=:all: -r requirements-container-build.lock \
    && python -m venv --without-pip /opt/backend \
    && python -m pip --python /opt/backend install --no-cache-dir --require-hashes --only-binary=:all: -r requirements-container.lock
COPY . /build/source
RUN python -m pip wheel --no-build-isolation --no-deps --wheel-dir /build/wheels /build/source \
    && python -m pip --python /opt/backend install --no-index --no-deps /build/wheels/*.whl \
    && python -m pip --python /opt/backend check

FROM base
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
COPY --from=build /opt/backend /opt/backend
WORKDIR /app
USER 10001:10001
EXPOSE 8000/tcp
HEALTHCHECK --interval=5s --timeout=3s --start-period=10s --retries=3 \
    CMD ["/opt/backend/bin/python", "-c", "from http.client import HTTPConnection; conn = HTTPConnection('127.0.0.1', 8000, timeout=2); conn.request('GET', '/api/v1/vehicles'); raise SystemExit(conn.getresponse().status != 200)"]
CMD ["/opt/backend/bin/python", "-m", "uvicorn", "backend.main:create_app", "--factory", "--host", "0.0.0.0", "--port", "8000", "--workers", "1", "--no-proxy-headers"]

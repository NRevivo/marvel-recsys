# syntax=docker/dockerfile:1
# The recommendation API. Contains the server, the model file and the title catalog; no training
# code, PyTorch, ratings or images. docs/DOCKER.md explains the choices.
#
#   docker compose up --build

# Digests fix the exact base; they cover both linux/amd64 and linux/arm64.
ARG PYTHON=python:3.12-slim-bookworm@sha256:632b142d1919e68b62ff253ce73cec78dc0ea7ae7809f096f50e36311ac3d0b2

# ------------------------------------------------------------------ build: install packages
FROM ${PYTHON} AS build
COPY --from=ghcr.io/astral-sh/uv:0.14.0@sha256:63f073253f2826c7776cfd6072c08003422c4ada0ed87c7edc734ad2358f2c7f /uv /usr/local/bin/uv
ENV UV_LINK_MODE=copy UV_COMPILE_BYTECODE=1 UV_PYTHON_DOWNLOADS=never
WORKDIR /app
# Before the code, so that a code change does not install everything again.
COPY pyproject.toml uv.lock ./
# --frozen: exactly the versions of uv.lock. No groups: no training or development packages.
RUN uv sync --frozen --no-default-groups --no-install-project --no-cache
COPY src/recsys/__init__.py src/recsys/
COPY src/recsys/api src/recsys/api
COPY src/recsys/serving src/recsys/serving
RUN .venv/bin/python -m compileall -q src

# ------------------------------------------------------------------------- the final image
FROM ${PYTHON}
# The model this image must contain. The build and the server both stop on any other one.
ARG MODEL_VERSION=2022-07-01-1de808e2a2
ARG MODEL_DIR=artifacts/hybrid-2022-07-01
# app_catalog_no_tmdb.json: the version without anything from TMDB (docs/SETUP.md).
ARG CATALOG=app_catalog.json
LABEL org.opencontainers.image.title="marvel-recsys-api" \
      org.opencontainers.image.source="https://github.com/NRevivo/marvel-recsys" \
      recsys.model-version="${MODEL_VERSION}"
ENV PATH=/app/.venv/bin:$PATH \
    PYTHONPATH=/app/src \
    PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    OPENBLAS_NUM_THREADS=1 \
    HOST=0.0.0.0 \
    PORT=8000 \
    RECSYS_MODEL_VERSION=${MODEL_VERSION} \
    RECSYS_ARTIFACT_DIR=/app/model \
    RECSYS_CATALOG_PATH=/app/catalog/app_catalog.json \
    RECSYS_CHARACTERS_PATH=/app/catalog/characters.json \
    RECSYS_IMAGES_DIR=/app/images
RUN useradd --system --uid 10001 --no-create-home --shell /usr/sbin/nologin app
WORKDIR /app
# Everything stays owned by root: the server can read its files but not change them.
COPY --from=build /app/.venv .venv
COPY --from=build /app/src src
COPY ${MODEL_DIR}/manifest.json ${MODEL_DIR}/arrays.npz model/
COPY data/processed/${CATALOG} catalog/app_catalog.json
COPY resources/marvel/characters.json catalog/
USER 10001
# Load the model and catalog once now: a wrong or damaged file fails the build, not the start.
RUN ["python", "-c", "from recsys.api.app import Settings, load_service; load_service(Settings.from_environment())"]
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s --start-period=10s --start-interval=1s \
    CMD ["python", "-m", "recsys.api.healthcheck"]
# A list, not a string: Python is process 1 and receives the stop signal directly.
CMD ["python", "-m", "recsys.api"]

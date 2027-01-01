FROM python:3.12-slim-trixie@sha256:df5f432ededef71dda688441d1e57f631b2427541ac6cce5cf65da41745d3f76 AS build

COPY --from=ghcr.io/astral-sh/uv:0.14.0@sha256:63f073253f2826c7776cfd6072c08003422c4ada0ed87c7edc734ad2358f2c7f /uv /usr/local/bin/uv

# Compiled bytecode makes the start faster, which matters with a tenth of a processor.
ENV UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    UV_NO_CACHE=1 \
    UV_PYTHON_DOWNLOADS=never

WORKDIR /app

# The dependencies change less often than the code, so they get their own layer.
COPY pyproject.toml uv.lock ./
RUN uv sync --locked --no-dev --no-install-project

COPY README.md LICENSE ./
COPY src ./src
RUN uv sync --locked --no-dev --no-editable


FROM python:3.12-slim-trixie@sha256:df5f432ededef71dda688441d1e57f631b2427541ac6cce5cf65da41745d3f76

RUN useradd --system --uid 10001 --no-create-home app

WORKDIR /app
COPY --from=build /app/.venv ./.venv
COPY data/contracts.parquet data/answers.parquet data/labels.parquet ./data/

ENV PATH=/app/.venv/bin:$PATH \
    PYTHONUNBUFFERED=1 \
    PORT=8050

USER app
EXPOSE 8050

# gunicorn listens on 0.0.0.0 and the port in PORT when that variable is set.
#
# One worker: each further worker is a process with its own memory, out of 512 MB, and with a tenth
# of a processor it would not answer faster. Four threads, because a browser asks for several files
# at once.
#
# --preload loads the app before the worker starts. Otherwise a slow start counts as a worker that
# hangs, and gunicorn would stop it after 30 seconds.
CMD ["gunicorn", "--workers=1", "--threads=4", "--preload", "--worker-tmp-dir=/dev/shm", \
     "--no-control-socket", "--access-logfile=-", "clause_review.wsgi:server"]

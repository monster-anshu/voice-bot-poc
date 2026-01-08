# Use a Python image with uv pre-installed
FROM ghcr.io/astral-sh/uv:python3.12-bookworm-slim

# Install the project into `/app`
WORKDIR /app

# Install system dependencies
RUN apt update && apt install -y libopenblas-dev libresample1 libresample-dev libgl1 libglib2.0-0 libgomp1 make procps nano && apt clean

ENV UV_COMPILE_BYTECODE=1
ENV UV_LINK_MODE=copy
ENV UV_NO_DEV=1
ENV UV_TOOL_BIN_DIR=/usr/local/bin

COPY pyproject.toml uv.lock /app/

RUN uv venv /app/.venv && \
    uv sync --locked --no-install-project

COPY . /app



#RUN --mount=type=cache,target=/root/.cache/uv \
##    --mount=type=bind,source=uv.lock,target=uv.lock \
#    --mount=type=bind,source=pyproject.toml,target=pyproject.toml \
#    uv sync --locked --no-install-project

RUN uv sync --locked && /app/.venv/bin/pip install --no-cache-dir newrelic

#RUN --mount=type=cache,target=/root/.cache/uv \
#    uv sync --locked

ENV PATH="/app/.venv/bin:$PATH"

# Reset the entrypoint, don't invoke `uv`
ENTRYPOINT []

CMD ["newrelic-admin", "run-program", "make", "run"]
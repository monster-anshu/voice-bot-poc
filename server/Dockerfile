# Use a Python image with uv pre-installed
FROM ghcr.io/astral-sh/uv:python3.12-trixie-slim

# Install the project into `/app`
WORKDIR /app

# Install system dependencies
RUN apt update && apt install -y libopenblas-dev libresample1 libresample-dev libgl1 libglib2.0-0  libgomp1 && apt clean

# Enable bytecode compilation
ENV UV_COMPILE_BYTECODE=1

# Copy from the cache instead of linking since it's a mounted volume
ENV UV_LINK_MODE=copy

# Install the project's dependencies using the lockfile and settings

# Pre-download NLTK data to avoid runtime download issues
# RUN /app/.venv/bin/python -m nltk.downloader punkt_tab -d /usr/local/share/nltk_data && \
#     /app/.venv/bin/python -c "import nltk; nltk.data.find('tokenizers/punkt_tab')"

# Copy application files
COPY . /app/

RUN uv venv && uv sync --compile-bytecode

# Reset the entrypoint, don't invoke `uv`
ENTRYPOINT []

RUN uv run --active --compile-bytecode server.py

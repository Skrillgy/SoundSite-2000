FROM mcr.microsoft.com/devcontainers/python:3-3.14-trixie

ENV PYTHONUNBUFFERED=1

# psql for poking at the dev database
RUN apt-get update && export DEBIAN_FRONTEND=noninteractive \
    && apt-get -y install --no-install-recommends postgresql-client \
    && rm -rf /var/lib/apt/lists/*

# uv: fast Python package and project manager (uv run, uv sync)
COPY --from=ghcr.io/astral-sh/uv:0.13.1 /uv /uvx /usr/local/bin/

# Mount point for the audio-data volume; a fresh named volume inherits this ownership
RUN mkdir -p /data/audio && chown vscode:vscode /data/audio

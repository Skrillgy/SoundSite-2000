FROM mcr.microsoft.com/devcontainers/python:3-3.14-trixie

ENV PYTHONUNBUFFERED=1

# psql for poking at the dev database
RUN apt-get update && export DEBIAN_FRONTEND=noninteractive \
    && apt-get -y install --no-install-recommends postgresql-client \
    && rm -rf /var/lib/apt/lists/*

# Mount point for the audio-data volume; a fresh named volume inherits this ownership
RUN mkdir -p /data/audio && chown vscode:vscode /data/audio

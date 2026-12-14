FROM python:3.14-slim-trixie

WORKDIR /app

RUN apt-get update \
    && apt-get install -y --no-install-recommends ca-certificates rsync \
    && rm -rf /var/lib/apt/lists/*

COPY sync_fedora_repo.py ./

CMD ["python", "./sync_fedora_repo.py"]

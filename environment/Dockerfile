FROM public.ecr.aws/docker/library/node:22-bookworm-slim@sha256:f3a68cf41a855d227d1b0ab832bed9749469ef38cf4f58182fb8c893bc462383

LABEL org.opencontainers.image.source="https://example.com/metrology/bench-network" \
      org.opencontainers.image.revision="2.1.0" \
      org.opencontainers.image.version="2.1.0" \
      org.opencontainers.image.licenses="MIT"

ENV DEBIAN_FRONTEND=noninteractive

RUN apt-get update \
 && apt-get install -y --no-install-recommends \
      asciinema=2.2.0-1 \
      ca-certificates=20230311+deb12u1 \
      gawk=1:5.2.1-2 \
      python3=3.11.2-1+b1 \
      python3-venv=3.11.2-1+b1 \
      tmux=3.3a-3 \
 && rm -rf /var/lib/apt/lists/*

# The session client the bench gateway admits.
COPY requirements.lock /tmp/requirements.lock
RUN python3 -m venv /opt/httpie-venv \
 && /opt/httpie-venv/bin/pip install --require-hashes --no-deps --no-cache-dir \
      -r /tmp/requirements.lock \
 && ln -s /opt/httpie-venv/bin/http /usr/local/bin/http \
 && ln -s /opt/httpie-venv/bin/https /usr/local/bin/https \
 && rm -f /tmp/requirements.lock

COPY verifier-requirements.lock /tmp/verifier-requirements.lock
RUN python3 -m venv --system-site-packages /opt/verifier-venv \
 && /opt/verifier-venv/bin/pip install --require-hashes --no-deps --no-cache-dir \
      -r /tmp/verifier-requirements.lock \
 && rm -f /tmp/verifier-requirements.lock

WORKDIR /app

COPY services/ /app/services/
COPY docs/ /app/docs/
COPY conf/ /app/conf/
COPY bin/ /app/bin/
COPY legacy/ /app/legacy/
COPY data/ /app/data/
COPY spec/ /app/spec/
COPY README.md /app/README.md

RUN chmod 0755 /app/bin/*.sh /app/legacy/*.sh \
 && mkdir -p /app/out /app/var

# Provision the measurement log, then drop the generator: the service reads the
# log, nothing regenerates it in place.
RUN node /app/services/bench/build_store.js /app/var/store.ndjson \
 && rm -f /app/services/bench/build_store.js

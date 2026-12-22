FROM python:3.12-slim
RUN apt-get update && apt-get install -y --no-install-recommends poppler-utils && rm -rf /var/lib/apt/lists/*
WORKDIR /app
COPY pyproject.toml LICENSE README.md ./
COPY resumeforge ./resumeforge
# Optional public CA bundle for builds behind a TLS-inspecting proxy.
RUN --mount=type=secret,id=pip_ca \
    if [ -f /run/secrets/pip_ca ]; then export PIP_CERT=/run/secrets/pip_ca; fi && \
    pip install --no-cache-dir . && useradd --create-home forge && mkdir -p /home/forge/data && chown forge:forge /home/forge/data
ENV RESUMEFORGE_DATA_DIR=/home/forge/data/jobs
USER forge
WORKDIR /home/forge
CMD ["uvicorn","resumeforge.api:app","--host","0.0.0.0","--no-access-log"]

FROM python:3.12-slim
RUN apt-get update && apt-get install -y --no-install-recommends poppler-utils && rm -rf /var/lib/apt/lists/*
WORKDIR /app
COPY pyproject.toml LICENSE README.md ./
COPY resumeforge ./resumeforge
RUN pip install --no-cache-dir . && useradd --create-home forge && mkdir -p /home/forge/data && chown forge:forge /home/forge/data
ENV RESUMEFORGE_DATA_DIR=/home/forge/data/jobs
USER forge
CMD ["uvicorn","resumeforge.api:app","--host","0.0.0.0","--no-access-log"]

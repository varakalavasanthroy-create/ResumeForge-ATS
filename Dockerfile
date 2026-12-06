FROM python:3.12-slim
WORKDIR /app
COPY pyproject.toml LICENSE ./
COPY resumeforge ./resumeforge
RUN pip install --no-cache-dir . && useradd --create-home forge
USER forge
CMD ["uvicorn","resumeforge.api:app","--host","0.0.0.0","--no-access-log"]

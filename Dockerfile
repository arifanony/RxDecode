FROM python:3.12-slim
WORKDIR /app
COPY pyproject.toml ./
COPY src ./src
COPY data ./data
COPY evaluation ./evaluation
COPY web ./web
RUN pip install --no-cache-dir fastapi "uvicorn>=0.29" "pydantic>=2.6" "httpx>=0.27" redis numpy
ENV PYTHONPATH=/app/src RXDECODE_DATA_DIR=/app/data
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/healthz')"
CMD ["uvicorn", "rxdecode.api:app", "--host", "0.0.0.0", "--port", "8000"]

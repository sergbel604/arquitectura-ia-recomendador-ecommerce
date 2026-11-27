# Etapa 1: instalar dependencias
FROM python:3.11-slim AS build
WORKDIR /app
COPY services/model_serving/requirements.txt .
RUN pip install --no-cache-dir --prefix=/install -r requirements.txt

# Etapa 2: imagen final mínima y sin privilegios (según diseño EP2)
FROM python:3.11-slim
RUN useradd --uid 10001 --no-create-home appuser
WORKDIR /app
COPY --from=build /install /usr/local
COPY services/model_serving/main.py ./main.py
COPY artifacts/ ./artifacts/
COPY data/catalog.json ./data/catalog.json
COPY data/users.json ./data/users.json
ENV PYTHONUNBUFFERED=1 \
    ARTIFACTS_DIR=/app/artifacts \
    DATA_DIR=/app/data
USER 10001
EXPOSE 8081
HEALTHCHECK --interval=15s --timeout=3s --retries=3 \
  CMD python -c "import urllib.request; urllib.request.urlopen('http://localhost:8081/healthz')" || exit 1
CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8081", "--workers", "2"]

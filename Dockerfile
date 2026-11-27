# Root Dockerfile (Multi-stage, non-root) for Enterprise Recommendation API + ONNX Serving
FROM python:3.11-slim AS build
WORKDIR /app
COPY services/recommendation_api/requirements.txt .
RUN pip install --no-cache-dir --prefix=/install -r requirements.txt

FROM python:3.11-slim
RUN useradd --uid 10001 --no-create-home appuser
WORKDIR /app
COPY --from=build /install /usr/local
COPY services/ ./services/
COPY data/catalog.json ./data/catalog.json
COPY data/users.json ./data/users.json
COPY artifacts/ ./artifacts/
ENV PYTHONUNBUFFERED=1 \
    INFERENCE_BACKEND=local_onnx \
    DATA_DIR=/app/data \
    ARTIFACTS_DIR=/app/artifacts
USER 10001
EXPOSE 8080
HEALTHCHECK --interval=15s --timeout=3s --retries=3 \
  CMD python -c "import urllib.request; urllib.request.urlopen('http://localhost:8080/healthz')" || exit 1
CMD ["uvicorn", "services.recommendation_api.main:app", "--host", "0.0.0.0", "--port", "8080", "--workers", "2"]

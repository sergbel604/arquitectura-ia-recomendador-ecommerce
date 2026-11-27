FROM python:3.11-slim AS build
WORKDIR /app
COPY dashboard/requirements.txt .
RUN pip install --no-cache-dir --prefix=/install -r requirements.txt

FROM python:3.11-slim
RUN useradd --uid 10001 --no-create-home appuser
WORKDIR /app
COPY --from=build /install /usr/local
COPY dashboard/app.py ./dashboard/app.py
COPY services/recommendation_api/security.py ./services/recommendation_api/security.py
COPY artifacts/metrics.json ./artifacts/metrics.json
ENV PYTHONUNBUFFERED=1 \
    PYTHONPATH=/app \
    ARTIFACTS_DIR=/app/artifacts
USER 10001
EXPOSE 8501
HEALTHCHECK --interval=15s --timeout=5s --retries=3 \
  CMD python -c "import urllib.request; urllib.request.urlopen('http://localhost:8501/_stcore/health')" || exit 1
CMD ["streamlit", "run", "dashboard/app.py", "--server.port=8501", "--server.address=0.0.0.0", "--server.headless=true"]

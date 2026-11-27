FROM python:3.11-slim AS build
WORKDIR /app
RUN pip install --no-cache-dir --prefix=/install pika>=1.3.2 redis>=5.0.8

FROM python:3.11-slim
RUN useradd --uid 10001 --no-create-home appuser
WORKDIR /app
COPY --from=build /install /usr/local
COPY services/messaging/ ./services/messaging/
ENV PYTHONUNBUFFERED=1
USER 10001
CMD ["python", "services/messaging/stream_consumer.py"]

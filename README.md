# Sistema Integral de Recomendación IA Empresarial (EP3 - ITY1102)

Implementación, despliegue y optimización del **Sistema de Recomendación para E-commerce (Shopify)** diseñado en EP1 y EP2.

## Arquitectura del Sistema

- **Modelo IA (`model/`)**: Red neuronal híbrida Two-Tower + Context MLP en **PyTorch** (embeddings de 64 dimensiones) exportada a **ONNX Runtime (CPU)** y empaquetada en `model.tar.gz` para **AWS SageMaker**.
- **Microservicio de Inferencia (`services/model_serving/`)**: Recuperación ANN en espacio de 64 dimensiones + reordenamiento neuronal + motor de **interpretabilidad** por contribución porcentual de factores.
- **API REST Empresarial (`services/recommendation_api/`)**: **FastAPI** con documentación **Swagger/OpenAPI** (`/docs`), validación de firma **HMAC-SHA256** (Shopify) y `X-API-Key`, **Rate Limiting**, **Cache-Aside** (Redis), **Circuit Breaker** con respaldo de popularidad (< 200 ms SLA) y logs JSON con `X-Correlation-ID`.
- **Comunicación Distribuida (`services/messaging/`)**: Publicación asíncrona de clickstream hacia **RabbitMQ** y consumidor idempotente (`stream-consumer`) que actualiza features de sesión en **Redis**.
- **Dashboard Interactivo (`dashboard/`)**: **Streamlit + Plotly** para recomendaciones en vivo, explicabilidad para toma de decisiones, métricas de calidad (`Accuracy`, `Precision`, `Recall`, `F1-Score`), observabilidad y simulación financiera.
- **Seguridad y TLS (`infra/nginx/`)**: Proxy reverso Nginx con soporte **TLS 1.2/1.3**.

## Ejecución Rápida Local

```powershell
# 1. Activar entorno virtual e instalar dependencias
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt

# 2. Generar dataset (500.000 transacciones) y entrenar modelo PyTorch -> ONNX + SageMaker bundle
python model/generate_dataset.py
python model/train.py

# 3. Ejecutar pruebas unitarias e integración (14 casos)
pytest -v tests/test_suite.py

# 4. Levantar API REST y Dashboard
uvicorn services.recommendation_api.main:app --host 0.0.0.0 --port 8080
streamlit run dashboard/app.py --server.port 8501

# 5. Ejecutar pruebas de carga con Locust
locust -f tests/locustfile.py --host http://localhost:8080 --headless -u 50 -r 10 -t 30s --csv=reports/locust
```

## Despliegue con Docker Compose

```bash
cd infra
docker compose up --build -d
```

## Despliegue en AWS SageMaker

```bash
python model/deploy_sagemaker.py \
  --bucket <tu-bucket-s3> \
  --role-arn arn:aws:iam::<ACCOUNT_ID>:role/<SageMakerRole> \
  --endpoint-name ep3-recommender-endpoint \
  --instance-type ml.t2.medium
```

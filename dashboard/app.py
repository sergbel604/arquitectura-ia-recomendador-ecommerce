"""Interactive Enterprise Dashboard for Recommendations, Interpretability, Observability & Business Metrics."""
from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any

import httpx
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from services.recommendation_api.security import compute_shopify_hmac

ROOT_DIR = Path(__file__).resolve().parents[1]
ARTIFACTS_DIR = Path(os.getenv("ARTIFACTS_DIR", str(ROOT_DIR / "artifacts")))
API_BASE_URL = os.getenv("API_BASE_URL", "http://localhost:8080")
API_KEY = os.getenv("API_KEY", "ep3-enterprise-api-key-2026")
SHOPIFY_SECRET = os.getenv("SHOPIFY_HMAC_SECRET", "super-secret-shopify-hmac-key-2026")

st.set_page_config(
    page_title="EP3 - Sistema de Recomendación IA E-commerce",
    page_icon="🛒",
    layout="wide",
)

st.title("Sistema Integral de Recomendación IA Empresarial (Shopify)")
st.caption("ITY1102 · Evaluación Parcial 3 · PyTorch / ONNX / AWS SageMaker + FastAPI + RabbitMQ + Redis")

with st.sidebar:
    st.header("Configuración de Conexión")
    api_url = st.text_input("URL API REST", value=API_BASE_URL)
    api_key_input = st.text_input("X-API-Key", value=API_KEY, type="password")
    st.markdown("---")
    st.markdown("**Enlaces rápidos**")
    st.markdown(f"- [Swagger / OpenAPI]({api_url}/docs)")
    st.markdown(f"- [Health Check]({api_url}/healthz)")
    st.markdown(f"- [Métricas Live JSON]({api_url}/v1/metrics)")

headers = {"X-API-Key": api_key_input}


def api_get(path: str) -> dict[str, Any] | None:
    try:
        with httpx.Client(timeout=3.0, trust_env=False) as client:
            r = client.get(f"{api_url}{path}", headers=headers)
            r.raise_for_status()
            return r.json()
    except Exception as exc:
        st.error(f"Error consultando {path}: {exc}")
        return None


def api_post(path: str, payload: dict[str, Any]) -> tuple[int, dict[str, Any]]:
    body = json.dumps(payload).encode("utf-8")
    sig = compute_shopify_hmac(body, SHOPIFY_SECRET)
    req_headers = {
        "Content-Type": "application/json",
        "X-API-Key": api_key_input,
        "X-Shopify-Hmac-Sha256": sig,
    }
    with httpx.Client(timeout=5.0, trust_env=False) as client:
        r = client.post(f"{api_url}{path}", content=body, headers=req_headers)
        return r.status_code, r.json()


tab1, tab2, tab3, tab4 = st.tabs(
    [
        "1. Recomendaciones e Interpretabilidad",
        "2. Métricas del Modelo IA",
        "3. Seguridad y Observabilidad",
        "4. Impacto de Negocio y Costos AWS",
    ]
)

with tab1:
    col_left, col_right = st.columns([1, 2])
    with col_left:
        st.subheader("Cliente y Sesión en Vivo")
        user_idx = st.number_input("Índice de cliente (0 - 9999)", min_value=0, max_value=9999, value=12)
        top_k = st.slider("Cantidad de recomendaciones (Top-K)", min_value=3, max_value=10, value=5)
        max_price_enabled = st.checkbox("Filtrar por precio máximo")
        max_price = st.slider("Precio máximo (USD)", 20, 400, 180) if max_price_enabled else None

        user_info = api_get(f"/v1/users/{user_idx}")
        if user_info:
            prof = user_info["profile"]
            sess = user_info["session"]
            st.info(
                f"**ID Seudonimizado:** `{prof['user_hash']}`\n\n"
                f"**Segmento:** `{prof['segment']}` | **Edad:** `{prof['age_group']}`\n\n"
                f"**Presupuesto promedio:** `${prof['avg_budget']:.2f}` USD\n\n"
                f"**Categorías en sesión (Redis):** `{sess.get('recent_categories') or ['Sin eventos recientes']}`"
            )

        st.markdown("#### Simulador de Clickstream (RabbitMQ)")
        ev_cat = st.selectbox(
            "Categoría navegada en Shopify",
            ["Electronica", "Hogar", "Moda", "Deportes", "Belleza", "Accesorios", "Gaming", "Oficina"],
        )
        ev_type = st.selectbox("Tipo de evento", ["view", "click", "add_to_cart"])
        if st.button("Enviar evento a RabbitMQ"):
            code, resp = api_post(
                "/v1/events",
                {
                    "user_idx": int(user_idx),
                    "item_idx": int(user_idx % 500),
                    "category": ev_cat,
                    "event_type": ev_type,
                },
            )
            if code == 202:
                st.success(f"Evento aceptado ({resp.get('messaging_backend')}): `{resp.get('event_id')}`")
                st.rerun()
            else:
                st.error(f"Error {code}: {resp}")

    with col_right:
        st.subheader("Recomendaciones Personalizadas + Explicabilidad")
        if st.button("Generar Recomendaciones", type="primary") or user_info:
            payload: dict[str, Any] = {"user_idx": int(user_idx), "top_k": int(top_k)}
            if max_price is not None:
                payload["max_price"] = float(max_price)
            try:
                status_code, rec_resp = api_post("/v1/recommendations", payload)
                if status_code != 200:
                    st.error(f"Error {status_code}: {rec_resp}")
                else:
                    m1, m2, m3, m4 = st.columns(4)
                    m1.metric("Backend", rec_resp.get("inference_backend", "N/A"))
                    m2.metric("Circuit Breaker", rec_resp.get("circuit_breaker_state", "CLOSED"))
                    m3.metric("Cache Hit", "Sí" if rec_resp.get("cache_hit") else "No")
                    m4.metric("Tiempo Modelo", f"{rec_resp.get('timings_ms', {}).get('total', 0)} ms")

                    recs = rec_resp.get("recommendations", [])
                    if not recs:
                        st.warning("No hay productos que cumplan los filtros actuales.")
                    else:
                        rows_chart = []
                        for idx, r in enumerate(recs, start=1):
                            interp = r.get("interpretability", {})
                            contrib = interp.get("contributions_pct", {})
                            with st.expander(
                                f"#{idx} {r['title']} ({r['category']}) — ${r['price']:.2f} | Score: {r['score']:.2%}",
                                expanded=(idx <= 2),
                            ):
                                st.write(f"**SKU:** `{r['sku']}` | **Stock:** {r['stock']} u. | **Prob. Modelo:** {r['model_probability']:.2%}")
                                st.success(f"**Razón de negocio:** {interp.get('primary_reason', 'N/A')}")
                                if contrib:
                                    c_df = [{"Factor": k, "Contribución (%)": v} for k, v in contrib.items()]
                                    fig_item = px.bar(
                                        c_df,
                                        x="Contribución (%)",
                                        y="Factor",
                                        orientation="h",
                                        range_x=[0, 100],
                                        height=210,
                                    )
                                    fig_item.update_layout(margin=dict(l=10, r=10, t=10, b=10))
                                    st.plotly_chart(fig_item, use_container_width=True, key=f"chart_{r['sku']}_{idx}")
                            for k, v in contrib.items():
                                rows_chart.append({"Producto": r["title"], "Factor": k, "Porcentaje": v})

                        if rows_chart:
                            st.markdown("#### Comparativa de Factores Explicativos (Top-K)")
                            fig_all = px.bar(
                                rows_chart,
                                x="Producto",
                                y="Porcentaje",
                                color="Factor",
                                title="Contribución de variables a cada recomendación",
                            )
                            st.plotly_chart(fig_all, use_container_width=True)
            except Exception as exc:
                st.error(f"No se pudo conectar con la API ({api_url}): {exc}")

with tab2:
    st.subheader("Evaluación del Modelo PyTorch / ONNX")
    model_info = api_get("/v1/model/info")
    if not model_info and (ARTIFACTS_DIR / "metrics.json").exists():
        model_info = json.loads((ARTIFACTS_DIR / "metrics.json").read_text(encoding="utf-8"))

    if model_info:
        cls_m = model_info["classification_metrics"]
        rnk_m = model_info["ranking_metrics"]
        c1, c2, c3, c4, c5 = st.columns(5)
        c1.metric("Accuracy", f"{cls_m['accuracy']:.2%}")
        c2.metric("Precision", f"{cls_m['precision']:.2%}")
        c3.metric("Recall", f"{cls_m['recall']:.2%}")
        c4.metric("F1-Score", f"{cls_m['f1_score']:.2%}")
        c5.metric("ROC-AUC", f"{cls_m['roc_auc']:.4f}")

        col_a, col_b = st.columns(2)
        with col_a:
            cm = cls_m["confusion_matrix"]
            fig_cm = px.imshow(
                cm,
                text_auto=True,
                x=["Pred: No Compra", "Pred: Compra"],
                y=["Real: No Compra", "Real: Compra"],
                title="Matriz de Confusión (Set de Prueba Temporal)",
                color_continuous_scale="Blues",
            )
            st.plotly_chart(fig_cm, use_container_width=True)

        with col_b:
            hist = model_info.get("history", [])
            if hist:
                fig_hist = go.Figure()
                fig_hist.add_trace(go.Scatter(x=[h["epoch"] for h in hist], y=[h["train_loss"] for h in hist], name="Train Loss"))
                fig_hist.add_trace(go.Scatter(x=[h["epoch"] for h in hist], y=[h["val_accuracy"] for h in hist], name="Val Accuracy"))
                fig_hist.add_trace(go.Scatter(x=[h["epoch"] for h in hist], y=[h["val_f1"] for h in hist], name="Val F1-Score"))
                fig_hist.update_layout(title="Curva de Entrenamiento por Época", xaxis_title="Época")
                st.plotly_chart(fig_hist, use_container_width=True)

        st.json({"dataset": model_info["dataset"], "hyperparameters": model_info["hyperparameters"], "ranking_metrics": rnk_m})
    else:
        st.warning("Aún no se encuentran métricas en `artifacts/metrics.json`.")

with tab3:
    st.subheader("Salud Operativa, Latencias (SLA < 200 ms) y Seguridad")
    health = api_get("/healthz")
    metrics = api_get("/v1/metrics")
    if health and metrics:
        lat = metrics["latency_ms"]
        k1, k2, k3, k4, k5 = st.columns(5)
        k1.metric("Latencia p50", f"{lat['p50']} ms")
        k2.metric("Latencia p95", f"{lat['p95']} ms", delta=f"SLA < {lat['sla_target_ms']} ms")
        k3.metric("Latencia p99", f"{lat['p99']} ms")
        k4.metric("Throughput (10s)", f"{metrics['throughput_rps_10s']} req/s")
        k5.metric("Tasa de Error", f"{metrics['error_rate_pct']}%")

        st.write("**Estado de Componentes:**")
        st.json({"health": health, "broker": metrics["broker"], "cache_hit_rate_pct": metrics["cache_hit_rate_pct"]})

    st.markdown("#### Prueba de Seguridad HMAC-SHA256 en Vivo")
    col_s1, col_s2 = st.columns(2)
    with col_s1:
        if st.button("Probar petición SIN firma ni API Key"):
            with httpx.Client(timeout=3.0, trust_env=False) as c:
                r = c.post(f"{api_url}/v1/recommendations", json={"user_idx": 1, "top_k": 3})
            st.warning(f"Respuesta esperada 401 -> HTTP {r.status_code}: {r.text}")
    with col_s2:
        if st.button("Probar petición CON firma HMAC-SHA256 válida"):
            body = json.dumps({"user_idx": 1, "top_k": 3}).encode("utf-8")
            sig = compute_shopify_hmac(body, SHOPIFY_SECRET)
            with httpx.Client(timeout=3.0, trust_env=False) as c:
                r = c.post(
                    f"{api_url}/v1/recommendations",
                    content=body,
                    headers={"Content-Type": "application/json", "X-Shopify-Hmac-Sha256": sig},
                )
            st.success(f"HTTP {r.status_code} | Auth: {r.json().get('auth_mode')} | Correlation-ID: {r.headers.get('X-Correlation-ID')}")

with tab4:
    st.subheader("Simulación de Retorno de Negocio y Costos AWS")
    monthly_sessions = st.number_input("Sesiones mensuales en Shopify", min_value=10_000, max_value=2_000_000, value=250_000, step=10_000)
    avg_ticket = st.number_input("Ticket promedio (USD)", min_value=10.0, max_value=300.0, value=65.0)
    rev_before = monthly_sessions * 0.015 * avg_ticket
    rev_after = monthly_sessions * 0.035 * avg_ticket
    b1, b2, b3 = st.columns(3)
    b1.metric("Ingresos base (1.5% conv.)", f"${rev_before:,.0f} USD")
    b2.metric("Ingresos proyectados (3.5% conv.)", f"${rev_after:,.0f} USD", delta=f"+${rev_after - rev_before:,.0f} USD/mes")
    b3.metric("Presupuesto AWS EP2 vs Tope", "$1,140 / $3,000 USD", delta="62% bajo presupuesto")

    cost_rows = [
        {"Servicio": "AWS SageMaker (Entrenamiento semanal + Endpoint)", "Modo": "ml.t2.medium / ml.g4dn.xlarge semanal", "USD/mes": 115},
        {"Servicio": "ECS Fargate / EC2 Microservicios + Dashboard", "Modo": "2-8 réplicas auto-scaling", "USD/mes": 496},
        {"Servicio": "ALB + AWS WAF (TLS 1.3)", "Modo": "HTTPS 443 + Rate Limiting", "USD/mes": 86},
        {"Servicio": "ElastiCache Redis + RabbitMQ/Kinesis", "Modo": "Multi-AZ", "USD/mes": 147},
        {"Servicio": "S3 + DynamoDB + CloudWatch + KMS", "Modo": "Data lake y observabilidad", "USD/mes": 212},
    ]
    st.table(cost_rows)

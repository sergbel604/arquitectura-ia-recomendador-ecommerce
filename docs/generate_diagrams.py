"""Generate clean technical diagrams (Sequence & Deployment) for the EP3 technical report."""
from __future__ import annotations

from pathlib import Path

import matplotlib.patches as patches
import matplotlib.pyplot as plt

OUT_DIR = Path(__file__).resolve().parent / "images"


def draw_sequence_diagram(out_path: Path) -> None:
    fig, ax = plt.subplots(figsize=(11, 6.2), dpi=200)
    ax.set_xlim(0, 100)
    ax.set_ylim(0, 100)
    ax.axis("off")

    actors = [
        (8, "Tienda\nShopify"),
        (26, "Nginx TLS\n(HTTPS 1.3)"),
        (45, "recommendation\n-api (FastAPI)"),
        (64, "Redis\n(Sesión/Cache)"),
        (80, "RabbitMQ /\nConsumer"),
        (94, "AWS SageMaker\n/ Model Serving"),
    ]

    for x, label in actors:
        box = patches.FancyBboxPatch((x - 6.5, 88), 13, 8, boxstyle="round,pad=0.3", fc="#1F4E79", ec="#0F2C47", lw=1.2)
        ax.add_patch(box)
        ax.text(x, 92, label, color="white", ha="center", va="center", fontsize=7.5, fontweight="bold")
        ax.plot([x, x], [8, 88], linestyle="--", color="#8899AA", linewidth=1.0, zorder=1)

    messages = [
        (82, 8, 26, "1. POST /v1/events (HMAC-SHA256)", "#2E7D32"),
        (76, 26, 45, "2. Proxy TLS -> valida HMAC y Rate Limit", "#2E7D32"),
        (70, 45, 80, "3. Publica evento clickstream (async 202)", "#D97706"),
        (64, 80, 64, "4. Deduplica event_id y actualiza sesión", "#D97706"),
        (54, 8, 26, "5. POST /v1/recommendations (HMAC)", "#1565C0"),
        (48, 26, 45, "6. Proxy TLS -> verifica firma + cache-aside", "#1565C0"),
        (42, 45, 64, "7. Lee features recientes de sesión", "#1565C0"),
        (35, 45, 94, "8. InvokeEndpoint (Circuit Breaker 80ms)", "#6A1B9A"),
        (28, 94, 45, "9. Top-K scores + explicabilidad", "#6A1B9A"),
        (21, 45, 64, "10. Guarda caché TTL 20s", "#1565C0"),
        (14, 45, 8, "11. 200 OK JSON (<200ms) + X-Correlation-ID", "#0F2C47"),
    ]

    for y, x1, x2, text, color in messages:
        ax.annotate("", xy=(x2, y), xytext=(x1, y), arrowprops=dict(arrowstyle="->", color=color, lw=1.6))
        mid = (x1 + x2) / 2
        ax.text(mid, y + 1.4, text, ha="center", va="bottom", fontsize=7.2, color=color, fontweight="bold")

    ax.set_title("Diagrama de Secuencia: Flujo Síncrono de Recomendación y Asíncrono de Clickstream", fontsize=11, fontweight="bold", pad=8)
    plt.tight_layout()
    plt.savefig(out_path, bbox_inches="tight")
    plt.close(fig)


def draw_architecture_diagram(out_path: Path) -> None:
    fig, ax = plt.subplots(figsize=(11, 5.5), dpi=200)
    ax.set_xlim(0, 100)
    ax.set_ylim(0, 100)
    ax.axis("off")

    def draw_box(x, y, w, h, title, sub, fc="#EBF3FA", ec="#1F4E79"):
        p = patches.FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.4", fc=fc, ec=ec, lw=1.5)
        ax.add_patch(p)
        ax.text(x + w / 2, y + h * 0.65, title, ha="center", va="center", fontsize=8.5, fontweight="bold", color="#0F2C47")
        ax.text(x + w / 2, y + h * 0.30, sub, ha="center", va="center", fontsize=7, color="#334E68")

    draw_box(3, 45, 14, 18, "Shopify / Cliente", "HMAC-SHA256\nREST Client", "#F1F5F9", "#475569")
    draw_box(22, 45, 14, 18, "Nginx / ALB", "TLS 1.3 + Rate Limit\nReverse Proxy", "#FEF3C7", "#B45309")
    draw_box(42, 45, 18, 18, "recommendation-api", "FastAPI + Swagger\nCircuit Breaker", "#DBEAFE", "#1D4ED8")
    draw_box(42, 74, 18, 15, "Dashboard BI", "Streamlit + Plotly\nInterpretabilidad", "#DCFCE7", "#15803D")
    draw_box(70, 68, 25, 18, "AWS SageMaker", "Endpoint PyTorch/ONNX\nAuto-Scaling + S3", "#F3E8FF", "#7E22CE")
    draw_box(70, 42, 25, 16, "Redis Cache/Sesión", "Features de sesión\nCache-Aside TTL 20s", "#FFE4E6", "#BE123C")
    draw_box(42, 12, 18, 16, "RabbitMQ", "Broker Distribuido\nCola clickstream", "#FFEDD5", "#C2410C")
    draw_box(70, 12, 25, 16, "stream-consumer", "Consumidor Idempotente\nActualiza Redis", "#E0F2FE", "#0369A1")

    arrows = [
        (17, 54, 22, 54),
        (36, 54, 42, 54),
        (51, 74, 51, 63),
        (60, 58, 70, 76),
        (60, 52, 70, 50),
        (51, 45, 51, 28),
        (60, 20, 70, 20),
        (82, 28, 82, 42),
    ]
    for x1, y1, x2, y2 in arrows:
        ax.annotate("", xy=(x2, y2), xytext=(x1, y1), arrowprops=dict(arrowstyle="->", color="#334155", lw=1.6))

    ax.set_title("Arquitectura Desplegada en Producción (AWS + Contenedores Docker)", fontsize=11, fontweight="bold")
    plt.tight_layout()
    plt.savefig(out_path, bbox_inches="tight")
    plt.close(fig)


if __name__ == "__main__":
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    draw_sequence_diagram(OUT_DIR / "diagrama_secuencia.png")
    draw_architecture_diagram(OUT_DIR / "diagrama_arquitectura.png")
    print("Diagramas generados en", OUT_DIR)

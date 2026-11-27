"""Generate real charts from training metrics and Locust load test CSV for the EP3 report."""
from __future__ import annotations

import json
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

ROOT_DIR = Path(__file__).resolve().parents[1]
OUT_DIR = ROOT_DIR / "docs" / "images"


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    metrics = json.loads((ROOT_DIR / "artifacts" / "metrics.json").read_text(encoding="utf-8"))
    locust_df = pd.read_csv(ROOT_DIR / "reports" / "locust_stats.csv")

    # 1. Model Training & Confusion Matrix
    fig, axes = plt.subplots(1, 2, figsize=(10.5, 4.2), dpi=200)
    hist = metrics["history"]
    epochs = [h["epoch"] for h in hist]
    axes[0].plot(epochs, [h["train_loss"] for h in hist], marker="o", label="Train Loss", color="#DC2626")
    axes[0].plot(epochs, [h["val_accuracy"] for h in hist], marker="s", label="Val Accuracy", color="#2563EB")
    axes[0].plot(epochs, [h["val_f1"] for h in hist], marker="^", label="Val F1-Score", color="#16A34A")
    axes[0].set_title("Entrenamiento PyTorch (500k transacciones)")
    axes[0].set_xlabel("Época")
    axes[0].set_xticks(epochs)
    axes[0].grid(alpha=0.3)
    axes[0].legend()

    cm = np.array(metrics["classification_metrics"]["confusion_matrix"])
    im = axes[1].imshow(cm, cmap="Blues")
    axes[1].set_xticks([0, 1])
    axes[1].set_yticks([0, 1])
    axes[1].set_xticklabels(["Pred: No Compra", "Pred: Compra"])
    axes[1].set_yticklabels(["Real: No Compra", "Real: Compra"])
    axes[1].set_title(
        f"Matriz de Confusión (Acc={metrics['classification_metrics']['accuracy']:.2%}, "
        f"F1={metrics['classification_metrics']['f1_score']:.2%})"
    )
    for i in range(2):
        for j in range(2):
            axes[1].text(j, i, f"{cm[i, j]:,}", ha="center", va="center", color="white" if cm[i, j] > 20000 else "black", fontweight="bold")
    plt.tight_layout()
    plt.savefig(OUT_DIR / "modelo_metricas.png", bbox_inches="tight")
    plt.close(fig)

    # 2. Locust Latency Percentiles vs 200ms SLA
    endpoints = locust_df[locust_df["Name"] != "Aggregated"].copy()
    fig, ax = plt.subplots(figsize=(9.5, 4.2), dpi=200)
    x = np.arange(len(endpoints))
    w = 0.25
    ax.bar(x - w, endpoints["50%"], width=w, label="p50 (ms)", color="#3B82F6")
    ax.bar(x, endpoints["95%"], width=w, label="p95 (ms)", color="#F59E0B")
    ax.bar(x + w, endpoints["99%"], width=w, label="p99 (ms)", color="#EF4444")
    ax.axhline(200, color="#111827", linestyle="--", linewidth=1.5, label="Límite SLA (200 ms)")
    ax.set_xticks(x)
    ax.set_xticklabels(endpoints["Name"])
    ax.set_ylabel("Latencia (ms)")
    ax.set_title("Resultados Pruebas de Carga Locust (30 usuarios, 3.279 reqs, 0% errores)")
    ax.grid(axis="y", alpha=0.3)
    ax.legend()
    plt.tight_layout()
    plt.savefig(OUT_DIR / "locust_latencias.png", bbox_inches="tight")
    plt.close(fig)
    print("Gráficos de resultados generados en", OUT_DIR)


if __name__ == "__main__":
    main()

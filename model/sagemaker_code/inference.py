"""AWS SageMaker inference handler (model_fn, input_fn, predict_fn, output_fn)."""
from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any

import numpy as np
import torch

from architecture import EcommerceRecommenderNet


def model_fn(model_dir: str) -> dict[str, Any]:
    base = Path(model_dir)
    ckpt = torch.load(base / "model.pt", map_location="cpu", weights_only=False)
    cfg = ckpt["config"]
    model = EcommerceRecommenderNet(**cfg)
    model.load_state_dict(ckpt["state_dict"])
    model.eval()

    with open(base / "catalog.json", "r", encoding="utf-8") as f:
        catalog = json.load(f)
    with open(base / "users.json", "r", encoding="utf-8") as f:
        users = json.load(f)

    item_embeddings = np.load(base / "item_embeddings.npy")
    user_embeddings = np.load(base / "user_embeddings.npy")

    return {
        "model": model,
        "catalog": catalog,
        "users": users,
        "item_embeddings": item_embeddings,
        "user_embeddings": user_embeddings,
    }


def input_fn(request_body: str | bytes, request_content_type: str) -> dict[str, Any]:
    if request_content_type == "application/json":
        text = request_body.decode("utf-8") if isinstance(request_body, bytes) else request_body
        return json.loads(text)
    raise ValueError(f"Unsupported content type: {request_content_type}")


def predict_fn(input_data: dict[str, Any], artifacts: dict[str, Any]) -> dict[str, Any]:
    user_idx = int(input_data.get("user_idx", 0)) % len(artifacts["users"])
    top_k = int(input_data.get("top_k", 5))
    session_categories = set(input_data.get("session_categories", []))

    catalog = artifacts["catalog"]
    user = artifacts["users"][user_idx]
    item_emb = artifacts["item_embeddings"]
    user_emb = artifacts["user_embeddings"][user_idx]

    # Candidate retrieval via 64-d dot-product ANN
    in_stock = np.array([1.0 if p["stock"] > 0 else 0.0 for p in catalog], dtype=np.float32)
    ann_scores = (item_emb @ user_emb) * in_stock
    candidate_indices = np.argsort(-ann_scores)[:50]

    model: EcommerceRecommenderNet = artifacts["model"]
    cand_u = torch.full((len(candidate_indices),), user_idx, dtype=torch.long)
    cand_i = torch.tensor(candidate_indices, dtype=torch.long)
    cand_s = torch.full((len(candidate_indices),), int(user["segment_idx"]), dtype=torch.long)
    cand_c = torch.tensor([catalog[i]["category_idx"] for i in candidate_indices], dtype=torch.long)

    cont_rows = []
    for i in candidate_indices:
        p = catalog[i]
        price_fit = 1.0 - min(abs(p["price"] - user["avg_budget"]) / 300.0, 1.0)
        cont_rows.append([p["price"] / 450.0, p["popularity"], user["avg_budget"] / 300.0, price_fit])
    cand_cont = torch.tensor(cont_rows, dtype=torch.float32)

    with torch.no_grad():
        probs = torch.sigmoid(model(cand_u, cand_i, cand_s, cand_c, cand_cont)).numpy()

    scored = []
    for idx_pos, item_idx in enumerate(candidate_indices):
        p = catalog[int(item_idx)]
        if p["stock"] <= 0:
            continue
        base_prob = float(probs[idx_pos])
        session_boost = 0.12 if p["category"] in session_categories else 0.0
        final_score = min(0.99, base_prob + session_boost)
        scored.append(
            {
                "item_idx": int(item_idx),
                "sku": p["sku"],
                "title": p["title"],
                "category": p["category"],
                "price": p["price"],
                "stock": p["stock"],
                "model_probability": round(base_prob, 4),
                "session_boost": round(session_boost, 4),
                "score": round(final_score, 4),
            }
        )

    scored.sort(key=lambda x: x["score"], reverse=True)
    return {"user_idx": user_idx, "recommendations": scored[:top_k]}


def output_fn(prediction: dict[str, Any], response_content_type: str) -> str:
    return json.dumps(prediction)

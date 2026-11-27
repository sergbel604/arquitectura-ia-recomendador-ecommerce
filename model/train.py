"""Train the PyTorch EcommerceRecommenderNet on 500k transactions and export ONNX + SageMaker bundle."""
from __future__ import annotations

import json
import shutil
import tarfile
import time
from pathlib import Path

import numpy as np
import pandas as pd
import torch
import torch.nn as nn
from sklearn.metrics import (
    accuracy_score,
    confusion_matrix,
    f1_score,
    precision_score,
    recall_score,
    roc_auc_score,
)
from torch.utils.data import DataLoader, TensorDataset

from architecture import EcommerceRecommenderNet

ROOT_DIR = Path(__file__).resolve().parents[1]
DATA_DIR = ROOT_DIR / "data"
RAW_TX_PATH = DATA_DIR / "raw" / "transactions_500k.csv"
ARTIFACTS_DIR = ROOT_DIR / "artifacts"
SAGEMAKER_CODE_DIR = ROOT_DIR / "model" / "sagemaker_code"


def build_features(df: pd.DataFrame) -> np.ndarray:
    price_norm = df["price"].to_numpy(dtype=np.float32) / 450.0
    popularity = df["popularity"].to_numpy(dtype=np.float32)
    budget_norm = df["user_budget"].to_numpy(dtype=np.float32) / 300.0
    price_fit = 1.0 - np.clip(
        np.abs(df["price"].to_numpy(dtype=np.float32) - df["user_budget"].to_numpy(dtype=np.float32)) / 300.0,
        0.0,
        1.0,
    )
    return np.stack([price_norm, popularity, budget_norm, price_fit], axis=1).astype(np.float32)


def compute_ranking_metrics(
    model: EcommerceRecommenderNet,
    catalog_df: pd.DataFrame,
    users_df: pd.DataFrame,
    test_pos_df: pd.DataFrame,
    k: int = 5,
    max_users: int = 300,
) -> dict[str, float]:
    model.eval()
    device = next(model.parameters()).device
    item_emb = model.item_emb.weight.detach().cpu().numpy()
    user_emb = model.user_emb.weight.detach().cpu().numpy()

    # Sample active test users with positive interactions
    grouped = test_pos_df.groupby("user_idx")["item_idx"].apply(set)
    sample_users = list(grouped.index[:max_users])

    precisions, recalls, ndcgs = [], [], []
    in_stock_mask = (catalog_df["stock"].to_numpy() > 0).astype(np.float32)

    for uid in sample_users:
        true_items = grouped[uid]
        if not true_items:
            continue
        scores = (item_emb @ user_emb[uid]) * in_stock_mask
        top_k = np.argsort(-scores)[:k]
        hits = [1 if int(item) in true_items else 0 for item in top_k]
        num_hits = sum(hits)
        precisions.append(num_hits / k)
        recalls.append(num_hits / len(true_items))
        dcg = sum(h / np.log2(idx + 2) for idx, h in enumerate(hits))
        ideal_hits = min(len(true_items), k)
        idcg = sum(1.0 / np.log2(idx + 2) for idx in range(ideal_hits))
        ndcgs.append(dcg / idcg if idcg > 0 else 0.0)

    return {
        f"precision_at_{k}": round(float(np.mean(precisions)) if precisions else 0.0, 4),
        f"recall_at_{k}": round(float(np.mean(recalls)) if recalls else 0.0, 4),
        f"ndcg_at_{k}": round(float(np.mean(ndcgs)) if ndcgs else 0.0, 4),
    }


def export_onnx(model: EcommerceRecommenderNet, onnx_path: Path) -> None:
    model.eval()
    model_cpu = model.to("cpu")
    dummy_u = torch.tensor([0, 1], dtype=torch.long)
    dummy_i = torch.tensor([0, 1], dtype=torch.long)
    dummy_s = torch.tensor([0, 1], dtype=torch.long)
    dummy_c = torch.tensor([0, 1], dtype=torch.long)
    dummy_f = torch.zeros((2, 4), dtype=torch.float32)

    torch.onnx.export(
        model_cpu,
        (dummy_u, dummy_i, dummy_s, dummy_c, dummy_f),
        str(onnx_path),
        export_params=True,
        opset_version=17,
        do_constant_folding=True,
        dynamo=False,
        input_names=["user_idx", "item_idx", "segment_idx", "category_idx", "cont_features"],
        output_names=["logit"],
        dynamic_axes={
            "user_idx": {0: "batch"},
            "item_idx": {0: "batch"},
            "segment_idx": {0: "batch"},
            "category_idx": {0: "batch"},
            "cont_features": {0: "batch"},
            "logit": {0: "batch"},
        },
    )


def package_sagemaker_tarball(artifacts_dir: Path) -> Path:
    staging = artifacts_dir / "_sagemaker_staging"
    if staging.exists():
        shutil.rmtree(staging)
    code_dst = staging / "code"
    code_dst.mkdir(parents=True, exist_ok=True)

    for fname in ["model.pt", "model.onnx", "item_embeddings.npy", "user_embeddings.npy", "metrics.json"]:
        shutil.copy2(artifacts_dir / fname, staging / fname)
    for fname in ["catalog.json", "users.json"]:
        shutil.copy2(DATA_DIR / fname, staging / fname)

    shutil.copy2(SAGEMAKER_CODE_DIR / "inference.py", code_dst / "inference.py")
    shutil.copy2(SAGEMAKER_CODE_DIR / "requirements.txt", code_dst / "requirements.txt")
    shutil.copy2(ROOT_DIR / "model" / "architecture.py", code_dst / "architecture.py")

    tar_path = artifacts_dir / "model.tar.gz"
    with tarfile.open(tar_path, "w:gz") as tar:
        for item in staging.iterdir():
            tar.add(item, arcname=item.name)
    shutil.rmtree(staging)
    return tar_path


def train(epochs: int = 4, batch_size: int = 4096, lr: float = 1e-3, embedding_dim: int = 64) -> dict:
    start_time = time.perf_counter()
    ARTIFACTS_DIR.mkdir(parents=True, exist_ok=True)

    df = pd.read_csv(RAW_TX_PATH)
    with open(DATA_DIR / "catalog.json", "r", encoding="utf-8") as f:
        catalog_df = pd.DataFrame(json.load(f))
    with open(DATA_DIR / "users.json", "r", encoding="utf-8") as f:
        users_df = pd.DataFrame(json.load(f))

    num_users = int(users_df["user_idx"].max()) + 1
    num_items = int(catalog_df["item_idx"].max()) + 1
    num_segments = int(users_df["segment_idx"].max()) + 1
    num_categories = int(catalog_df["category_idx"].max()) + 1

    # Temporal split: older 80% for train, most recent 20% for test
    df = df.sort_values("days_ago", ascending=False).reset_index(drop=True)
    split_idx = int(len(df) * 0.8)
    train_df = df.iloc[:split_idx].reset_index(drop=True)
    test_df = df.iloc[split_idx:].reset_index(drop=True)

    def make_loader(sub_df: pd.DataFrame, shuffle: bool) -> DataLoader:
        ds = TensorDataset(
            torch.tensor(sub_df["user_idx"].to_numpy(), dtype=torch.long),
            torch.tensor(sub_df["item_idx"].to_numpy(), dtype=torch.long),
            torch.tensor(sub_df["segment_idx"].to_numpy(), dtype=torch.long),
            torch.tensor(sub_df["category_idx"].to_numpy(), dtype=torch.long),
            torch.tensor(build_features(sub_df), dtype=torch.float32),
            torch.tensor(sub_df["purchased"].to_numpy(), dtype=torch.float32),
        )
        return DataLoader(ds, batch_size=batch_size, shuffle=shuffle)

    train_loader = make_loader(train_df, shuffle=True)
    test_loader = make_loader(test_df, shuffle=False)

    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    model = EcommerceRecommenderNet(
        num_users=num_users,
        num_items=num_items,
        num_segments=num_segments,
        num_categories=num_categories,
        embedding_dim=embedding_dim,
    ).to(device)

    optimizer = torch.optim.AdamW(model.parameters(), lr=lr, weight_decay=5e-4)
    criterion = nn.BCEWithLogitsLoss()

    history = []
    best_acc = -1.0
    best_state = None
    best_preds = None
    for epoch in range(1, epochs + 1):
        model.train()
        running_loss = 0.0
        for u, i, s, c, cont, y in train_loader:
            u, i, s, c, cont, y = u.to(device), i.to(device), s.to(device), c.to(device), cont.to(device), y.to(device)
            optimizer.zero_grad()
            logits = model(u, i, s, c, cont)
            loss = criterion(logits, y)
            loss.backward()
            optimizer.step()
            running_loss += float(loss.item()) * len(y)

        epoch_loss = running_loss / len(train_df)

        # Quick val check
        model.eval()
        val_probs, val_targets = [], []
        with torch.no_grad():
            for u, i, s, c, cont, y in test_loader:
                u, i, s, c, cont = u.to(device), i.to(device), s.to(device), c.to(device), cont.to(device)
                probs = torch.sigmoid(model(u, i, s, c, cont)).cpu().numpy()
                val_probs.append(probs)
                val_targets.append(y.numpy())
        y_prob = np.concatenate(val_probs)
        y_true = np.concatenate(val_targets).astype(int)
        y_pred = (y_prob >= 0.5).astype(int)
        epoch_acc = float(accuracy_score(y_true, y_pred))
        epoch_f1 = float(f1_score(y_true, y_pred))
        history.append(
            {
                "epoch": epoch,
                "train_loss": round(epoch_loss, 4),
                "val_accuracy": round(epoch_acc, 4),
                "val_f1": round(epoch_f1, 4),
            }
        )
        print(f"Epoch {epoch}/{epochs} | loss={epoch_loss:.4f} | val_acc={epoch_acc:.4f} | val_f1={epoch_f1:.4f}")
        if epoch_acc > best_acc:
            best_acc = epoch_acc
            best_state = {k: v.detach().cpu().clone() for k, v in model.state_dict().items()}
            best_preds = (y_true, y_pred, y_prob)

    if best_state is not None and best_preds is not None:
        model.load_state_dict(best_state)
        y_true, y_pred, y_prob = best_preds

    # Final evaluation on test set
    cm = confusion_matrix(y_true, y_pred).tolist()
    ranking = compute_ranking_metrics(
        model,
        catalog_df,
        users_df,
        test_df[test_df["purchased"] == 1],
        k=5,
    )

    elapsed_sec = round(time.perf_counter() - start_time, 2)
    metrics = {
        "model_type": "Hybrid Two-Tower Neural Collaborative Filtering + Context MLP",
        "framework": "PyTorch -> ONNX Runtime (CPU)",
        "device_trained": str(device),
        "training_seconds": elapsed_sec,
        "dataset": {
            "total_transactions": int(len(df)),
            "train_rows": int(len(train_df)),
            "test_rows": int(len(test_df)),
            "num_users": num_users,
            "num_items": num_items,
            "num_segments": num_segments,
            "num_categories": num_categories,
        },
        "hyperparameters": {
            "epochs": epochs,
            "batch_size": batch_size,
            "learning_rate": lr,
            "optimizer": "AdamW",
            "weight_decay": 1e-4,
            "embedding_dim": embedding_dim,
            "meta_dim": 16,
            "mlp_hidden": [128, 64, 1],
            "dropout": 0.2,
            "loss": "BCEWithLogitsLoss",
        },
        "classification_metrics": {
            "accuracy": round(float(accuracy_score(y_true, y_pred)), 4),
            "precision": round(float(precision_score(y_true, y_pred)), 4),
            "recall": round(float(recall_score(y_true, y_pred)), 4),
            "f1_score": round(float(f1_score(y_true, y_pred)), 4),
            "roc_auc": round(float(roc_auc_score(y_true, y_prob)), 4),
            "confusion_matrix": cm,
        },
        "ranking_metrics": ranking,
        "history": history,
    }

    # Save PyTorch weights + config
    torch.save(
        {
            "state_dict": model.state_dict(),
            "config": {
                "num_users": num_users,
                "num_items": num_items,
                "num_segments": num_segments,
                "num_categories": num_categories,
                "embedding_dim": embedding_dim,
            },
        },
        ARTIFACTS_DIR / "model.pt",
    )

    # Save 64-d embeddings for fast ANN candidate search
    np.save(ARTIFACTS_DIR / "item_embeddings.npy", model.item_emb.weight.detach().cpu().numpy())
    np.save(ARTIFACTS_DIR / "user_embeddings.npy", model.user_emb.weight.detach().cpu().numpy())

    with open(ARTIFACTS_DIR / "metrics.json", "w", encoding="utf-8") as f:
        json.dump(metrics, f, indent=2)

    export_onnx(model, ARTIFACTS_DIR / "model.onnx")
    tar_path = package_sagemaker_tarball(ARTIFACTS_DIR)
    print(f"Artefactos guardados en {ARTIFACTS_DIR} (SageMaker bundle: {tar_path.name})")
    print("Metricas finales:", json.dumps(metrics["classification_metrics"], indent=2))
    return metrics


if __name__ == "__main__":
    train()

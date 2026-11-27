"""Generate realistic Shopify e-commerce dataset (500,000 transactions + catalog + users)."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

import numpy as np
import pandas as pd

ROOT_DIR = Path(__file__).resolve().parents[1]
DATA_DIR = ROOT_DIR / "data"
RAW_DIR = DATA_DIR / "raw"

CATEGORIES = [
    "Electronica",
    "Hogar",
    "Moda",
    "Deportes",
    "Belleza",
    "Accesorios",
    "Gaming",
    "Oficina",
]

SEGMENTS = [
    "tech_lover",
    "home_decor",
    "fashionista",
    "fitness",
    "gamer",
    "office_pro",
]

SEGMENT_CATEGORY_AFFINITY = {
    "tech_lover": [0.42, 0.08, 0.04, 0.05, 0.03, 0.14, 0.14, 0.10],
    "home_decor": [0.07, 0.45, 0.10, 0.05, 0.10, 0.10, 0.03, 0.10],
    "fashionista": [0.05, 0.08, 0.45, 0.08, 0.20, 0.10, 0.02, 0.02],
    "fitness": [0.08, 0.06, 0.12, 0.48, 0.08, 0.10, 0.03, 0.05],
    "gamer": [0.25, 0.05, 0.04, 0.04, 0.02, 0.10, 0.42, 0.08],
    "office_pro": [0.22, 0.14, 0.06, 0.05, 0.03, 0.12, 0.04, 0.34],
}

ADJECTIVES = ["Pro", "Smart", "Eco", "Ultra", "Essential", "Lite", "Studio", "Prime", "Max", "Air"]
NOUNS_BY_CATEGORY = {
    "Electronica": ["Audifonos", "Parlante", "Smartwatch", "Cargador USB-C", "Tablet", "Camara Web"],
    "Hogar": ["Lampara LED", "Cafetera", "Organizador", "Difusor", "Tetera", "Cojin Nordico"],
    "Moda": ["Chaqueta", "Poleron", "Zapatillas Urbanas", "Pantalon", "Camisa Lino", "Bolso"],
    "Deportes": ["Mat Yoga", "Mancuernas", "Botella Termica", "Zapatillas Running", "Banda Elastica", "Mochila Trail"],
    "Belleza": ["Serum Facial", "Crema Hidratante", "Protector Solar", "Set Brochas", "Limpiador", "Aceite Capilar"],
    "Accesorios": ["Billetera", "Lentes de Sol", "Cinturon", "Estuche", "Llaveros", "Reloj"],
    "Gaming": ["Teclado Mecanico", "Mouse RGB", "Silla Gamer", "Headset 7.1", "Mousepad XL", "Control"],
    "Oficina": ["Soporte Laptop", "Silla Ergonomica", "Hub USB", "Cuaderno Inteligente", "Escritorio", "Monitor Arm"],
}


def pseudonymize_user_id(raw_id: int, salt: str = "ep3_ley21719_salt") -> str:
    digest = hashlib.sha256(f"{salt}:{raw_id}".encode("utf-8")).hexdigest()[:12]
    return f"usr_{digest}"


def generate(
    num_users: int = 10_000,
    num_items: int = 2_000,
    num_transactions: int = 500_000,
    seed: int = 42,
) -> dict[str, int]:
    rng = np.random.default_rng(seed)
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    RAW_DIR.mkdir(parents=True, exist_ok=True)

    # 1. Generate product catalog
    item_categories = rng.integers(0, len(CATEGORIES), size=num_items)
    base_prices = np.round(rng.uniform(12.0, 420.0, size=num_items), 2)
    popularities = np.round(rng.beta(1.8, 5.0, size=num_items), 4)
    # ~5% out of stock so business-rule filtering can be demonstrated and tested
    stocks = np.where(rng.random(num_items) < 0.05, 0, rng.integers(5, 250, size=num_items))

    catalog = []
    items_by_cat: dict[int, np.ndarray] = {c: np.where(item_categories == c)[0] for c in range(len(CATEGORIES))}
    for idx in range(num_items):
        cat_idx = int(item_categories[idx])
        cat_name = CATEGORIES[cat_idx]
        noun = NOUNS_BY_CATEGORY[cat_name][idx % len(NOUNS_BY_CATEGORY[cat_name])]
        adj = ADJECTIVES[(idx // len(NOUNS_BY_CATEGORY[cat_name])) % len(ADJECTIVES)]
        catalog.append(
            {
                "item_idx": idx,
                "sku": f"SHOP-{cat_name[:3].upper()}-{idx:05d}",
                "title": f"{noun} {adj} #{idx}",
                "category": cat_name,
                "category_idx": cat_idx,
                "price": float(base_prices[idx]),
                "stock": int(stocks[idx]),
                "popularity": float(popularities[idx]),
                "margin_pct": round(float(rng.uniform(0.18, 0.55)), 2),
            }
        )

    # 2. Generate pseudonymized user profiles
    user_segments = rng.integers(0, len(SEGMENTS), size=num_users)
    age_groups = rng.choice(["18-24", "25-34", "35-44", "45-54", "55+"], size=num_users, p=[0.22, 0.35, 0.23, 0.13, 0.07])
    user_avg_price = np.round(rng.uniform(35.0, 260.0, size=num_users), 2)

    users = []
    for uid in range(num_users):
        seg_idx = int(user_segments[uid])
        users.append(
            {
                "user_idx": uid,
                "user_hash": pseudonymize_user_id(uid),
                "segment": SEGMENTS[seg_idx],
                "segment_idx": seg_idx,
                "age_group": str(age_groups[uid]),
                "avg_budget": float(user_avg_price[uid]),
                "country": "CL",
            }
        )

    # 3. Generate 500,000 realistic positive + negative interaction transactions over 2 years
    half = num_transactions // 2
    pos_users = rng.integers(0, num_users, size=half)
    pos_segs = user_segments[pos_users]

    # Sample preferred category per user segment and favor items matching budget & popularity
    affinity_matrix = np.array([SEGMENT_CATEGORY_AFFINITY[s] for s in SEGMENTS])
    pos_cats = np.array([rng.choice(len(CATEGORIES), p=affinity_matrix[s]) for s in pos_segs])

    pos_items = np.empty(half, dtype=np.int64)
    for c in range(len(CATEGORIES)):
        mask_c = pos_cats == c
        count_c = int(mask_c.sum())
        if count_c == 0:
            continue
        c_items = items_by_cat[c]
        c_weights = 0.3 + popularities[c_items]
        c_weights /= c_weights.sum()
        pos_items[mask_c] = rng.choice(c_items, size=count_c, p=c_weights)

    # Users tend to buy within 1.4x of their average budget (realistic price sensitivity)
    pos_budget = user_avg_price[pos_users]
    over_budget = base_prices[pos_items] > pos_budget * 1.45
    for idx_pos in np.where(over_budget & (rng.random(half) < 0.85))[0]:
        c = item_categories[pos_items[idx_pos]]
        affordable = items_by_cat[c][base_prices[items_by_cat[c]] <= pos_budget[idx_pos] * 1.35]
        if len(affordable) > 0:
            pos_items[idx_pos] = rng.choice(affordable)

    pos_labels = np.ones(half, dtype=np.int8)

    # Negative / non-converted impressions (mostly mismatched category or far from budget)
    neg_count = num_transactions - half
    neg_users = rng.integers(0, num_users, size=neg_count)
    neg_segs = user_segments[neg_users]
    inv_affinity = 1.0 / (affinity_matrix + 0.05)
    inv_affinity /= inv_affinity.sum(axis=1, keepdims=True)
    neg_cats = np.array([rng.choice(len(CATEGORIES), p=inv_affinity[s]) for s in neg_segs])
    neg_items = np.array([rng.choice(items_by_cat[c]) for c in neg_cats])
    neg_labels = np.zeros(neg_count, dtype=np.int8)

    all_users = np.concatenate([pos_users, neg_users])
    all_items = np.concatenate([pos_items, neg_items])
    all_labels = np.concatenate([pos_labels, neg_labels])

    # Random timestamps over the last 730 days (2 years)
    timestamps = rng.integers(0, 730 * 86400, size=num_transactions)
    order = rng.permutation(num_transactions)

    df = pd.DataFrame(
        {
            "user_idx": all_users[order],
            "item_idx": all_items[order],
            "segment_idx": user_segments[all_users[order]],
            "category_idx": item_categories[all_items[order]],
            "price": base_prices[all_items[order]],
            "popularity": popularities[all_items[order]],
            "user_budget": user_avg_price[all_users[order]],
            "days_ago": np.round(timestamps[order] / 86400.0, 2),
            "purchased": all_labels[order],
        }
    )

    tx_path = RAW_DIR / "transactions_500k.csv"
    df.to_csv(tx_path, index=False)
    df.head(1000).to_csv(DATA_DIR / "sample_transactions.csv", index=False)

    with open(DATA_DIR / "catalog.json", "w", encoding="utf-8") as f:
        json.dump(catalog, f, ensure_ascii=False, indent=2)
    with open(DATA_DIR / "users.json", "w", encoding="utf-8") as f:
        json.dump(users, f, ensure_ascii=False, indent=2)

    summary = {
        "num_users": num_users,
        "num_items": num_items,
        "num_transactions": len(df),
        "positive_rate": round(float(df["purchased"].mean()), 4),
    }
    with open(DATA_DIR / "dataset_summary.json", "w", encoding="utf-8") as f:
        json.dump(summary, f, indent=2)
    return summary


if __name__ == "__main__":
    info = generate()
    print("Dataset generado exitosamente:", json.dumps(info))

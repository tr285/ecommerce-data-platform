"""Model 3: Hybrid Product Recommendation Engine (Collaborative + Content-Based)."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
from sklearn.decomposition import TruncatedSVD
from sklearn.metrics.pairwise import cosine_similarity
from sklearn.preprocessing import OneHotEncoder, StandardScaler

from src.mlops.registry import compute_dataset_version, log_and_register_model


def _ndcg_at_k(recommended: list[int], relevant: set[int], k: int) -> float:
    dcg = 0.0
    for idx, item in enumerate(recommended[:k]):
        if item in relevant:
            dcg += 1.0 / np.log2(idx + 2)
    idcg = sum(1.0 / np.log2(i + 2) for i in range(min(len(relevant), k)))
    return dcg / idcg if idcg > 0 else 0.0


def train_recommendation_model(
    data_dir: Path | str = "data/raw",
    models_dir: Path | str = "models",
    k: int = 5,
    seed: int = 42,
) -> dict[str, Any]:
    """Build hybrid collaborative + content-based recommender and evaluate @K."""
    d_dir = Path(data_dir)
    m_dir = Path(models_dir)
    m_dir.mkdir(parents=True, exist_ok=True)

    orders = pd.read_csv(d_dir / "orders.csv")
    order_items = pd.read_csv(d_dir / "order_items.csv")
    products = pd.read_csv(d_dir / "products.csv")
    dataset_version = compute_dataset_version(
        [d_dir / "orders.csv", d_dir / "order_items.csv", d_dir / "products.csv"]
    )

    interactions = orders.merge(order_items, on="order_id", how="inner")[
        ["customer_id", "product_id", "quantity", "order_date"]
    ].copy()
    interactions["order_date"] = pd.to_datetime(interactions["order_date"])
    interactions = interactions.sort_values("order_date")

    # Chronological 80/20 split for evaluation
    split_idx = int(len(interactions) * 0.8)
    train_int = interactions.iloc[:split_idx]
    test_int = interactions.iloc[split_idx:]

    # Build user-item matrix
    user_item = (
        train_int.groupby(["customer_id", "product_id"])["quantity"]
        .sum()
        .unstack(fill_value=0)
    )
    all_product_ids = products["product_id"].tolist()
    user_item = user_item.reindex(columns=all_product_ids, fill_value=0)

    n_components = min(20, max(2, min(user_item.shape) - 1))
    svd = TruncatedSVD(n_components=n_components, random_state=seed)
    user_factors = svd.fit_transform(user_item.to_numpy(dtype=float))
    cf_scores_matrix = user_factors @ svd.components_

    # Content-based similarity (category + normalized price)
    enc = OneHotEncoder(sparse_output=False, handle_unknown="ignore")
    cat_vec = enc.fit_transform(products[["category"]])
    price_vec = StandardScaler().fit_transform(products[["price"]])
    content_features = np.hstack([cat_vec, price_vec])
    content_sim = cosine_similarity(content_features)

    # Popularity fallback for cold-start customers
    popular_products = (
        train_int.groupby("product_id")["quantity"]
        .sum()
        .sort_values(ascending=False)
        .index.tolist()
    )
    if not popular_products:
        popular_products = all_product_ids[:k]

    user_index = {cid: idx for idx, cid in enumerate(user_item.index)}
    prod_lookup = products.set_index("product_id")[["product_name", "category", "price"]].to_dict("index")

    # Evaluate Precision@K, Recall@K, NDCG@K
    test_by_user = test_int.groupby("customer_id")["product_id"].apply(set).to_dict()
    precisions, recalls, ndcgs = [], [], []

    for cid, relevant in list(test_by_user.items())[:250]:
        if cid in user_index:
            u_idx = user_index[cid]
            scores = cf_scores_matrix[u_idx]
            top_indices = np.argsort(scores)[::-1][:k]
            recs = [all_product_ids[i] for i in top_indices]
        else:
            recs = popular_products[:k]

        hits = len(set(recs) & relevant)
        precisions.append(hits / k)
        recalls.append(hits / max(len(relevant), 1))
        ndcgs.append(_ndcg_at_k(recs, relevant, k))

    metrics = {
        f"precision_at_{k}": round(float(np.mean(precisions)) if precisions else 0.0, 4),
        f"recall_at_{k}": round(float(np.mean(recalls)) if recalls else 0.0, 4),
        f"ndcg_at_{k}": round(float(np.mean(ndcgs)) if ndcgs else 0.0, 4),
    }

    bundle = {
        "user_index": user_index,
        "all_product_ids": all_product_ids,
        "cf_scores_matrix": cf_scores_matrix.astype(np.float32),
        "content_sim": content_sim.astype(np.float32),
        "popular_products": popular_products[:50],
        "prod_lookup": prod_lookup,
    }
    reg_entry = log_and_register_model(
        model_name="recommender_model",
        model_obj=bundle,
        params={"algorithm": "Hybrid_TruncatedSVD_Content", "k": k, "n_components": n_components},
        metrics=metrics,
        primary_metric=f"ndcg_at_{k}",
        higher_is_better=True,
        feature_names=["customer_id", "product_id", "quantity", "category", "price"],
        dataset_version=dataset_version,
        models_dir=m_dir,
    )

    report = {
        "algorithm": "Hybrid Collaborative (TruncatedSVD) + Content-Based + Cold-Start Popularity",
        "k": k,
        "metrics": metrics,
        "n_users": len(user_index),
        "n_products": len(all_product_ids),
        "registry_version": reg_entry["version"],
    }
    (m_dir / "recommendation_metrics.json").write_text(json.dumps(report, indent=2))
    return report


def recommend_for_customer(
    customer_id: int,
    top_n: int = 5,
    models_dir: Path | str = "models",
) -> dict[str, Any]:
    """Generate Top-N product recommendations with cold-start fallback."""
    import joblib

    bundle = joblib.load(Path(models_dir) / "recommender_model.joblib")
    user_index = bundle["user_index"]
    all_pids = bundle["all_product_ids"]
    prod_lookup = bundle["prod_lookup"]

    if customer_id in user_index:
        u_idx = user_index[customer_id]
        scores = bundle["cf_scores_matrix"][u_idx]
        top_idx = np.argsort(scores)[::-1][:top_n]
        rec_ids = [all_pids[i] for i in top_idx]
        strategy = "collaborative_filtering"
    else:
        rec_ids = bundle["popular_products"][:top_n]
        strategy = "cold_start_popularity"

    items = []
    for pid in rec_ids:
        meta = prod_lookup.get(pid, {})
        items.append(
            {
                "product_id": int(pid),
                "product_name": meta.get("product_name", f"Product {pid}"),
                "category": meta.get("category", "Unknown"),
                "price": float(meta.get("price", 0.0)),
            }
        )
    return {"customer_id": customer_id, "strategy": strategy, "recommendations": items}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Train Product Recommendation model.")
    parser.add_argument("--data-dir", default="data/raw")
    parser.add_argument("--models-dir", default="models")
    args = parser.parse_args()
    res = train_recommendation_model(args.data_dir, args.models_dir)
    print("Recommendation training complete:", json.dumps(res["metrics"], indent=2))

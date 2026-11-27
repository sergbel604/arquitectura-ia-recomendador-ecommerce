"""Shared PyTorch Neural Collaborative Filtering + Context Recommender architecture."""
from __future__ import annotations

import torch
import torch.nn as nn


class EcommerceRecommenderNet(nn.Module):
    """Hybrid Two-Tower + MLP recommender producing 64-d embeddings and interaction logits."""

    def __init__(
        self,
        num_users: int,
        num_items: int,
        num_segments: int,
        num_categories: int,
        embedding_dim: int = 64,
        meta_dim: int = 16,
        num_cont_features: int = 4,
    ) -> None:
        super().__init__()
        self.embedding_dim = embedding_dim
        self.user_emb = nn.Embedding(num_users, embedding_dim)
        self.item_emb = nn.Embedding(num_items, embedding_dim)
        self.segment_emb = nn.Embedding(num_segments, meta_dim)
        self.category_emb = nn.Embedding(num_categories, meta_dim)

        input_dim = embedding_dim * 2 + meta_dim * 2 + num_cont_features + 1  # +1 for dot product
        self.mlp = nn.Sequential(
            nn.Linear(input_dim, 128),
            nn.ReLU(),
            nn.Dropout(0.2),
            nn.Linear(128, 64),
            nn.ReLU(),
            nn.Linear(64, 1),
        )

        self._init_weights()

    def _init_weights(self) -> None:
        for module in self.modules():
            if isinstance(module, nn.Embedding):
                nn.init.normal_(module.weight, mean=0.0, std=0.05)
            elif isinstance(module, nn.Linear):
                nn.init.xavier_uniform_(module.weight)
                nn.init.zeros_(module.bias)

    def forward(
        self,
        user_idx: torch.Tensor,
        item_idx: torch.Tensor,
        segment_idx: torch.Tensor,
        category_idx: torch.Tensor,
        cont_features: torch.Tensor,
    ) -> torch.Tensor:
        u_vec = self.user_emb(user_idx)
        i_vec = self.item_emb(item_idx)
        s_vec = self.segment_emb(segment_idx)
        c_vec = self.category_emb(category_idx)
        dot = (u_vec * i_vec).sum(dim=-1, keepdim=True)
        x = torch.cat([u_vec, i_vec, s_vec, c_vec, cont_features, dot], dim=-1)
        return self.mlp(x).squeeze(-1)

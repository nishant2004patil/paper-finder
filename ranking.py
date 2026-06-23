"""Ranking helpers for scoring and ordering paper results."""
from __future__ import annotations

import math
from typing import Any

import pandas as pd


def rank_dataframe(df: pd.DataFrame, *, current_year: int | None = None) -> pd.DataFrame:
    """Compute a weighted ranking score and sort the dataframe in descending order."""
    if df.empty:
        return df.copy()

    ranked_df = df.copy()
    current_year_value = int(current_year or pd.Timestamp.now().year)

    ranked_df["keyword_relevance"] = pd.to_numeric(ranked_df["keyword_relevance"], errors="coerce").fillna(0.0)
    ranked_df["citations"] = pd.to_numeric(ranked_df["citations"], errors="coerce").fillna(0.0)
    ranked_df["year"] = pd.to_numeric(ranked_df["year"], errors="coerce").fillna(0.0)

    ranked_df["citation_score"] = ranked_df["citations"].apply(lambda value: math.log10(float(value) + 1))
    ranked_df["recency_score"] = ranked_df["year"].apply(
        lambda value: 1 / (current_year_value - int(value) + 1) if pd.notna(value) and int(value) > 0 else 0.0
    )
    ranked_df["score"] = (
        0.50 * ranked_df["keyword_relevance"]
        + 0.35 * ranked_df["citation_score"]
        + 0.15 * ranked_df["recency_score"]
    )

    return ranked_df.sort_values(by="score", ascending=False).reset_index(drop=True)
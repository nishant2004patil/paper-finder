"""Keyword-based filtering and scoring helpers for paper results."""
from __future__ import annotations

import re
from typing import Any, Iterable, Optional

import pandas as pd


def filter_dataframe(
    df: pd.DataFrame,
    *,
    required_keywords: Optional[Iterable[str]] = None,
    optional_keywords: Optional[Iterable[str]] = None,
    excluded_keywords: Optional[Iterable[str]] = None,
) -> pd.DataFrame:
    """Filter papers by required/optional/excluded keywords and add relevance scores."""
    if df.empty:
        return df.copy()

    normalized_df = df.copy()
    normalized_df["title"] = normalized_df["title"].fillna("").astype(str)
    normalized_df["abstract"] = normalized_df["abstract"].fillna("").astype(str)

    required = _normalize_keywords(required_keywords)
    optional = _normalize_keywords(optional_keywords)
    excluded = _normalize_keywords(excluded_keywords)

    def _score_row(row: pd.Series) -> float:
        text = " ".join([row["title"], row["abstract"]]).lower()
        required_matches = sum(1 for kw in required if kw and re.search(rf"\b{re.escape(kw)}\b", text))
        optional_matches = sum(1 for kw in optional if kw and re.search(rf"\b{re.escape(kw)}\b", text))
        excluded_matches = sum(1 for kw in excluded if kw and re.search(rf"\b{re.escape(kw)}\b", text))

        if required and required_matches < len(required):
            return -1.0
        if excluded_matches > 0:
            return -1.0
        return float(required_matches + (optional_matches * 0.5))

    normalized_df["keyword_relevance"] = normalized_df.apply(_score_row, axis=1)
    filtered_df = normalized_df[normalized_df["keyword_relevance"] >= 0.0].copy()
    filtered_df = filtered_df.sort_values(by="keyword_relevance", ascending=False).reset_index(drop=True)
    return filtered_df


def _normalize_keywords(keywords: Optional[Iterable[str]]) -> list[str]:
    if not keywords:
        return []
    normalized: list[str] = []
    for keyword in keywords:
        if keyword is None:
            continue
        text = str(keyword).strip().lower()
        if text:
            normalized.append(text)
    return normalized
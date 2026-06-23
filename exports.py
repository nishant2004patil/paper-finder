"""Export helpers for CSV and Markdown downloads."""
from __future__ import annotations

import pandas as pd


def export_to_csv(df: pd.DataFrame) -> str:
    """Return CSV content for the supplied dataframe."""
    return df.to_csv(index=False)


def export_to_markdown(df: pd.DataFrame) -> str:
    """Return Markdown table content for the supplied dataframe."""
    if df.empty:
        return ""

    columns = list(df.columns)
    rows = ["| " + " | ".join(columns) + " |", "| " + " | ".join(["---"] * len(columns)) + " |"]
    for _, row in df.iterrows():
        values = [str(row[column]) for column in columns]
        rows.append("| " + " | ".join(values) + " |")
    return "\n".join(rows)
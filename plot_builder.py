"""Plotly visualization helpers for ranking results."""
from __future__ import annotations

import pandas as pd
import plotly.graph_objects as go


def build_scatter_plot(df: pd.DataFrame) -> go.Figure:
    """Create an interactive Plotly scatter plot for papers."""
    if df.empty:
        return go.Figure()

    plot_df = df.copy()
    plot_df["year"] = pd.to_numeric(plot_df["year"], errors="coerce")
    plot_df["citations"] = pd.to_numeric(plot_df["citations"], errors="coerce")
    plot_df["score"] = pd.to_numeric(plot_df["score"], errors="coerce").fillna(0.0)
    plot_df["journal"] = plot_df["journal"].fillna("").astype(str)
    plot_df["title"] = plot_df["title"].fillna("").astype(str)

    figure = go.Figure()
    figure.add_trace(
        go.Scatter(
            x=plot_df["year"],
            y=plot_df["citations"],
            mode="markers",
            marker=dict(
                size=[8 for _ in range(len(plot_df))],
                color="rgba(31, 119, 180, 0.75)",
                line=dict(color="rgba(31, 119, 180, 1.0)", width=0.5),
            ),
            hovertemplate=(
                "title: %{customdata[0]}<br>"
                "year: %{x}<br>"
                "citations: %{y}<br>"
                "journal: %{customdata[1]}<extra></extra>"
            ),
            customdata=plot_df[["title", "journal"]].values,
        )
    )

    figure.update_layout(
        title="Research Papers",
        xaxis_title="Publication Year",
        yaxis_title="Citation Count",
        template="plotly_white",
        margin=dict(l=40, r=20, t=60, b=40),
        hovermode="closest",
    )
    return figure
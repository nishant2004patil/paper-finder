"""AG Grid table helpers for rendering and selecting ranked papers."""
from __future__ import annotations

from typing import Any

import pandas as pd
from st_aggrid import AgGrid, GridOptionsBuilder


def build_results_table(df: pd.DataFrame) -> dict[str, Any]:
    """Prepare a dataframe and AG Grid configuration for interactive results display."""
    if df.empty:
        prepared_df = pd.DataFrame(columns=[
            "Sl No",
            "Title",
            "Authors",
            "Year",
            "Citations",
            "DOI",
            "Journal",
            "Article Link",
        ])
        return {"dataframe": prepared_df, "selected_rows": []}

    prepared_df = df.copy()
    prepared_df.insert(0, "Sl No", range(1, len(prepared_df) + 1))
    prepared_df["Title"] = prepared_df["title"].fillna("").astype(str)
    prepared_df["Authors"] = prepared_df["authors"].fillna("").astype(str)
    prepared_df["Year"] = prepared_df["year"].fillna("").astype(str)
    prepared_df["Citations"] = prepared_df["citations"].fillna("").astype(str)
    prepared_df["DOI"] = prepared_df["doi"].fillna("").astype(str)
    prepared_df["Journal"] = prepared_df["journal"].fillna("").astype(str)
    prepared_df["Article Link"] = prepared_df["article_url"].fillna("").astype(str)

    columns_to_keep = [
        "Sl No",
        "Title",
        "Authors",
        "Year",
        "Citations",
        "DOI",
        "Journal",
        "Article Link",
    ]
    prepared_df = prepared_df[columns_to_keep]

    builder = GridOptionsBuilder.from_dataframe(prepared_df)
    builder.configure_default_column(filter=True, sortable=True, resizable=True)
    builder.configure_selection(selection_mode="single", use_checkbox=False)
    builder.configure_pagination(enabled=True)
    builder.configure_grid_options(domLayout="normal")
    builder.configure_column("Sl No", width=80, sortable=True, filter=False)
    builder.configure_column("Title", width=280)
    builder.configure_column("Authors", width=220)
    builder.configure_column("Year", width=90)
    builder.configure_column("Citations", width=110)
    builder.configure_column("DOI", width=220)
    builder.configure_column("Journal", width=180)
    builder.configure_column("Article Link", width=220)

    grid_options = builder.build()
    grid_options["defaultColDef"]["flex"] = 1

    return {"dataframe": prepared_df, "selected_rows": [], "grid_options": grid_options}


def render_results_table(df: pd.DataFrame, *, key: str = "results_table", selected_index: int | None = None) -> dict[str, Any]:
    """Render results table in Streamlit and return selected row information."""
    table_config = build_results_table(df)
    prepared_df = table_config["dataframe"]
    grid_options = table_config["grid_options"]

    if selected_index is not None and 0 <= selected_index < len(prepared_df):
        grid_options["preSelectedRows"] = [{"index": selected_index}]

    grid_response = AgGrid(
        prepared_df,
        gridOptions=grid_options,
        fit_columns_on_grid_load=True,
        theme="streamlit",
        allow_unsafe_jscode=True,
        key=key,
        update_mode="SELECTION_CHANGED",
    )

    selected_rows = grid_response.get("selected_rows", []) if isinstance(grid_response, dict) else []
    return {"dataframe": prepared_df, "selected_rows": selected_rows}
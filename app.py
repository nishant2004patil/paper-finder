"""Streamlit application entry point."""
from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd
import streamlit as st

if __package__ in {None, ""}:
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from paper_finder.exports import export_to_csv, export_to_markdown
from paper_finder.openalex_client import OpenAlexClient
from paper_finder.plot_builder import build_scatter_plot
from paper_finder.query_builder import filter_dataframe
from paper_finder.ranking import rank_dataframe
from paper_finder.table_builder import render_results_table


st.set_page_config(page_title="Research Paper Finder", layout="wide")


def _parse_keywords(value: str) -> list[str]:
    return [item.strip() for item in value.split(",") if item.strip()]


def _prepare_results_dataframe(df: pd.DataFrame) -> pd.DataFrame:
    prepared = df.copy()
    if "title" in prepared.columns:
        prepared["title"] = prepared["title"].fillna("").astype(str)
    if "authors" in prepared.columns:
        prepared["authors"] = prepared["authors"].fillna("").astype(str)
    if "year" in prepared.columns:
        prepared["year"] = pd.to_numeric(prepared["year"], errors="coerce")
    if "citations" in prepared.columns:
        prepared["citations"] = pd.to_numeric(prepared["citations"], errors="coerce")
    if "doi" in prepared.columns:
        prepared["doi"] = prepared["doi"].fillna("").astype(str)
    if "journal" in prepared.columns:
        prepared["journal"] = prepared["journal"].fillna("").astype(str)
    if "article_url" in prepared.columns:
        prepared["article_url"] = prepared["article_url"].fillna("").astype(str)
    return prepared


def main() -> None:
    """Render the application UI and connect the search pipeline."""
    st.title("Research Paper Finder")

    if "selected_index" not in st.session_state:
        st.session_state.selected_index = None

    with st.sidebar:
        st.header("Search Filters")
        required_keywords = st.text_input("Required Keywords", value="")
        optional_keywords = st.text_input("Optional Keywords", value="")
        excluded_keywords = st.text_input("Excluded Keywords", value="")
        max_results = st.number_input("Max Results", min_value=1, max_value=200, value=50, step=1)
        search_button = st.button("Search")

    if not search_button:
        st.info("Enter keywords and click Search to begin.")
        return

    client = OpenAlexClient()
    try:
        raw_df = client.search(
            query=required_keywords,
            max_results=int(max_results),
        )
    except Exception as exc:
        st.error(f"Search failed: {exc}")
        return

    if raw_df.empty:
        st.warning("No papers were found for the current query.")
        return

    required = _parse_keywords(required_keywords)
    optional = _parse_keywords(optional_keywords)
    excluded = _parse_keywords(excluded_keywords)

    filtered_df = filter_dataframe(
        raw_df,
        required_keywords=required,
        optional_keywords=optional,
        excluded_keywords=excluded,
    )
    if filtered_df.empty:
        st.warning("No papers matched the keyword filters.")
        return

    ranked_df = _prepare_results_dataframe(rank_dataframe(filtered_df, current_year=2026))
    if "score" not in ranked_df.columns:
        ranked_df["score"] = 0.0

    figure = build_scatter_plot(ranked_df)
    selected_index = st.session_state.selected_index
    if selected_index is not None and 0 <= selected_index < len(ranked_df):
        figure.update_traces(
            selectedpoints=[selected_index],
            selector=dict(type="scatter"),
        )

    selected_points = st.plotly_chart(
        figure,
        use_container_width=True,
        on_select="rerun",
        selection_mode="points",
        key="paper_plot",
    )

    if isinstance(selected_points, dict) and selected_points.get("points"):
        selected_point = selected_points["points"][0]
        point_number = None
        if isinstance(selected_point, dict):
            point_number = selected_point.get("pointNumber") or selected_point.get("point_number")
        elif hasattr(selected_point, "point_number"):
            point_number = selected_point.point_number
        if point_number is not None:
            st.session_state.selected_index = int(point_number)
        else:
            st.session_state.selected_index = None

    st.subheader("Results")
    table_result = render_results_table(ranked_df, key="results_table", selected_index=st.session_state.selected_index)
    selected_rows = table_result.get("selected_rows", [])
    if selected_rows:
        selected_row = selected_rows[0]
        title = selected_row.get("Title", "")
        try:
            st.session_state.selected_index = int(ranked_df.index[ranked_df["title"] == title][0])
        except IndexError:
            st.session_state.selected_index = None
        st.caption(f"Selected paper: {title}")

    if not ranked_df.empty:
        export_col1, export_col2 = st.columns(2)
        with export_col1:
            st.download_button(
                label="Export CSV",
                data=export_to_csv(ranked_df),
                file_name="papers.csv",
                mime="text/csv",
            )
        with export_col2:
            st.download_button(
                label="Export Markdown",
                data=export_to_markdown(ranked_df),
                file_name="papers.md",
                mime="text/markdown",
            )


if __name__ == "__main__":
    main()
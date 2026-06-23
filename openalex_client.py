"""OpenAlex API client for retrieving paper metadata."""
from __future__ import annotations

import hashlib
import json
import logging
import time
from pathlib import Path
from typing import Any, Optional

import pandas as pd
import requests

logger = logging.getLogger(__name__)


class OpenAlexClient:
    """Small, resilient client for the OpenAlex works endpoint."""

    def __init__(
        self,
        *,
        cache_dir: str | Path | None = None,
        cache_ttl_seconds: int = 300,
        timeout: int = 10,
        base_url: str = "https://api.openalex.org/works",
    ) -> None:
        self.cache_dir = Path(cache_dir or Path(__file__).resolve().parent / "cache")
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        self.cache_ttl_seconds = max(1, cache_ttl_seconds)
        self.timeout = max(1, timeout)
        self.base_url = base_url.rstrip("/")
        self.session = requests.Session()
        self.session.headers.update({"User-Agent": "research-paper-finder/1.0"})

    def search(
        self,
        query: str,
        *,
        per_page: int = 25,
        max_results: int = 100,
        filters: Optional[dict[str, str]] = None,
        timeout: Optional[int] = None,
    ) -> pd.DataFrame:
        """Search OpenAlex and return the results as a Pandas DataFrame."""
        if not isinstance(query, str) or not query.strip():
            raise ValueError("Query must be a non-empty string.")

        per_page = max(1, min(int(per_page), 200))
        max_results = max(1, int(max_results))
        request_timeout = timeout if timeout is not None else self.timeout

        page = 1
        records: list[dict[str, Any]] = []
        fetched = 0

        while fetched < max_results:
            params: dict[str, Any] = {
                "search": query.strip(),
                "per-page": per_page,
                "page": page,
            }
            if filters:
                params["filter"] = self._build_filter_string(filters)

            cache_key = self._cache_key(self.base_url, params)
            payload = self._read_cache(cache_key)
            if payload is None:
                try:
                    response = self.session.get(
                        self.base_url,
                        params=params,
                        timeout=request_timeout,
                    )
                    response.raise_for_status()
                except requests.Timeout as exc:
                    logger.warning("OpenAlex request timed out for query '%s'.", query)
                    raise RuntimeError("OpenAlex request timed out.") from exc
                except requests.RequestException as exc:
                    logger.warning("OpenAlex request failed for query '%s': %s", query, exc)
                    raise RuntimeError("OpenAlex request failed.") from exc

                try:
                    payload = response.json()
                except ValueError as exc:
                    logger.warning("OpenAlex returned invalid JSON for query '%s'.", query)
                    raise RuntimeError("OpenAlex returned invalid JSON.") from exc

                self._write_cache(cache_key, payload)

            results = payload.get("results", []) if isinstance(payload, dict) else []
            if not results:
                break

            for work in results:
                if not isinstance(work, dict):
                    continue
                record = build_work_record(work)
                records.append(record)
                fetched += 1
                if fetched >= max_results:
                    break

            if len(results) < per_page:
                break

            page += 1

        return pd.DataFrame(records)

    def _build_filter_string(self, filters: dict[str, str]) -> str:
        return ",".join(f"{key}:{value}" for key, value in filters.items())

    def _cache_key(self, url: str, params: dict[str, Any]) -> str:
        payload = json.dumps({"url": url, "params": params}, sort_keys=True)
        return hashlib.sha256(payload.encode("utf-8")).hexdigest()

    def _read_cache(self, cache_key: str) -> Any:
        cache_path = self.cache_dir / f"{cache_key}.json"
        if not cache_path.exists():
            return None

        try:
            with cache_path.open("r", encoding="utf-8") as handle:
                cached = json.load(handle)
        except (OSError, json.JSONDecodeError):
            return None

        if not isinstance(cached, dict):
            return None

        timestamp = cached.get("timestamp", 0)
        if time.time() - timestamp > self.cache_ttl_seconds:
            return None

        data = cached.get("data")
        return data if data is not None else None

    def _write_cache(self, cache_key: str, payload: Any) -> None:
        cache_path = self.cache_dir / f"{cache_key}.json"
        try:
            with cache_path.open("w", encoding="utf-8") as handle:
                json.dump({"timestamp": int(time.time()), "data": payload}, handle)
        except OSError:
            logger.warning("Unable to write OpenAlex cache entry for %s", cache_key)


def build_work_record(raw_work: dict[str, Any]) -> dict[str, Any]:
    """Convert a raw OpenAlex work payload into a normalized record."""
    if not isinstance(raw_work, dict):
        raise TypeError("raw_work must be a dictionary.")

    authorships = raw_work.get("authorships") or []
    authors = [
        (author.get("author") or {}).get("display_name")
        for author in authorships
        if isinstance(author, dict)
    ]
    authors = [name for name in authors if isinstance(name, str) and name.strip()]

    primary_location = raw_work.get("primary_location") or {}
    if not isinstance(primary_location, dict):
        primary_location = {}
    source = primary_location.get("source") or {}
    if not isinstance(source, dict):
        source = {}

    return {
        "title": _coerce_string(raw_work.get("display_name")),
        "authors": "; ".join(authors),
        "year": _coerce_int(raw_work.get("publication_year")),
        "citations": _coerce_int(raw_work.get("cited_by_count")),
        "doi": normalize_doi(raw_work.get("doi")),
        "journal": _coerce_string(source.get("display_name")),
        "article_url": _coerce_string(primary_location.get("landing_page_url")),
        "abstract": extract_abstract(raw_work),
    }


def normalize_doi(raw_doi: Any) -> str:
    """Normalize OpenAlex DOI values to a plain DOI string."""
    if not isinstance(raw_doi, str) or not raw_doi.strip():
        return ""

    doi = raw_doi.strip()
    doi = doi.removeprefix("https://doi.org/")
    doi = doi.removeprefix("http://doi.org/")
    doi = doi.removeprefix("doi.org/")
    doi = doi.rstrip("/")
    return doi


def extract_abstract(raw_work: dict[str, Any]) -> str:
    """Recover an abstract from the API payload when available."""
    if isinstance(raw_work.get("abstract"), str) and raw_work["abstract"].strip():
        return raw_work["abstract"].strip()

    abstract_inverted_index = raw_work.get("abstract_inverted_index")
    if not isinstance(abstract_inverted_index, dict):
        return ""

    positions: dict[int, str] = {}
    for token, indices in abstract_inverted_index.items():
        if not isinstance(token, str) or not isinstance(indices, list):
            continue
        for index in indices:
            if isinstance(index, int):
                positions[index] = token

    if not positions:
        return ""

    return " ".join(positions[index] for index in sorted(positions))


def _coerce_int(value: Any) -> int | None:
    if isinstance(value, bool):
        return None
    if isinstance(value, int):
        return value
    if isinstance(value, float):
        return int(value)
    if isinstance(value, str) and value.isdigit():
        return int(value)
    return None


def _coerce_string(value: Any) -> str:
    return value.strip() if isinstance(value, str) else ""
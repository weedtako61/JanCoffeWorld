from __future__ import annotations

import re


def normalize_search_text(value: str | None) -> str:
    if not value:
        return ""
    normalized = value.lower().replace("ё", "е")
    normalized = re.sub(r"[^\w\s-]", " ", normalized, flags=re.UNICODE)
    return re.sub(r"\s+", " ", normalized).strip()


def build_fts_query(value: str) -> str:
    tokens = normalize_search_text(value).split()
    if not tokens:
        return ""
    return " AND ".join(f'"{token.replace(chr(34), "")}"*' for token in tokens[:8])

"""Lookup helpers for the bundled aviation abbreviation reference."""

from __future__ import annotations

import json
import re
from typing import Any

from .paths import bundled_data_file


TERMS_FILE = bundled_data_file("aviation_terms.json")


def _key(value: str) -> str:
    return re.sub(r"[^a-z0-9]", "", value.casefold())


def all_terms() -> list[dict[str, Any]]:
    with TERMS_FILE.open("r", encoding="utf-8") as file:
        terms = json.load(file)
    return terms if isinstance(terms, list) else []


def find_term(query: str) -> dict[str, Any] | None:
    query_key = _key(query.strip())
    if not query_key:
        return None
    for term in all_terms():
        if query_key in {_key(term.get("abbreviation", "")), _key(term.get("full_form", ""))}:
            return term
    return None

"""Curated product -> company mapping used by the social trend pipeline.

The catalog is the bridge between "what the community is talking about" and
"which listed company sells it".  It lives in ``backend/data/product_catalog.json``
so the mapping can be curated without touching code.
"""

from __future__ import annotations

import json
import logging
import re
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path
from typing import Any, Iterable

LOGGER = logging.getLogger(__name__)

DEFAULT_CATALOG_PATH = Path(__file__).resolve().parent.parent / "data" / "product_catalog.json"

_ASCII_KEYWORD_PATTERN = re.compile(r"^[\x00-\x7f]+$")


@dataclass(frozen=True)
class SupplyChainLink:
    """A Taiwan-listed company that benefits from a global product."""

    stock_id: str
    name: str
    role: str

    def to_dict(self) -> dict[str, str]:
        return {"stock_id": self.stock_id, "name": self.name, "role": self.role}


@dataclass(frozen=True)
class ProductEntry:
    id: str
    product: str
    category: str
    company: str
    ticker: str | None
    exchange: str | None
    keywords: tuple[str, ...]
    tw_supply_chain: tuple[SupplyChainLink, ...] = field(default=())

    @property
    def is_listed(self) -> bool:
        return bool(self.ticker)

    def matches(self, text: str) -> str | None:
        """Return the first keyword found in ``text`` (already lowercased)."""
        for keyword in self.keywords:
            if _keyword_in_text(keyword, text):
                return keyword
        return None


@dataclass(frozen=True)
class ProductCatalog:
    version: str
    products: tuple[ProductEntry, ...]

    def __len__(self) -> int:
        return len(self.products)

    def __iter__(self):
        return iter(self.products)

    def match(self, *texts: str | None) -> list[tuple[ProductEntry, str]]:
        """Match catalog entries against one or more text fragments.

        Returns ``(product, matched_keyword)`` pairs, at most one per product.
        """
        haystack = normalize_text(" \n ".join(text for text in texts if text))
        if not haystack:
            return []

        matches: list[tuple[ProductEntry, str]] = []
        for product in self.products:
            keyword = product.matches(haystack)
            if keyword is not None:
                matches.append((product, keyword))
        return matches


def normalize_text(text: str) -> str:
    """Lowercase and collapse whitespace so keyword matching is stable."""
    return re.sub(r"\s+", " ", text).strip().lower()


@lru_cache(maxsize=1024)
def _compile_ascii_keyword(keyword: str) -> re.Pattern[str]:
    return re.compile(rf"(?<![a-z0-9]){re.escape(keyword)}(?![a-z0-9])")


def _keyword_in_text(keyword: str, text: str) -> bool:
    if _ASCII_KEYWORD_PATTERN.match(keyword):
        return _compile_ascii_keyword(keyword).search(text) is not None
    # CJK has no word boundaries; substring matching is the pragmatic choice.
    return keyword in text


def _build_supply_chain(raw: Iterable[dict[str, Any]] | None) -> tuple[SupplyChainLink, ...]:
    if not raw:
        return ()
    links: list[SupplyChainLink] = []
    for item in raw:
        stock_id = str(item.get("stock_id", "")).strip()
        name = str(item.get("name", "")).strip()
        if not stock_id or not name:
            continue
        links.append(
            SupplyChainLink(
                stock_id=stock_id,
                name=name,
                role=str(item.get("role", "")).strip(),
            )
        )
    return tuple(links)


def _build_product(raw: dict[str, Any]) -> ProductEntry:
    missing = [key for key in ("id", "product", "company", "keywords") if not raw.get(key)]
    if missing:
        raise ValueError(f"Product catalog entry is missing required fields {missing}: {raw!r}")

    keywords = tuple(
        normalize_text(str(keyword))
        for keyword in raw["keywords"]
        if str(keyword).strip()
    )
    if not keywords:
        raise ValueError(f"Product catalog entry {raw['id']!r} has no usable keywords.")

    ticker = raw.get("ticker")
    return ProductEntry(
        id=str(raw["id"]),
        product=str(raw["product"]),
        category=str(raw.get("category") or "未分類"),
        company=str(raw["company"]),
        ticker=str(ticker).strip() if ticker else None,
        exchange=str(raw["exchange"]).strip() if raw.get("exchange") else None,
        keywords=keywords,
        tw_supply_chain=_build_supply_chain(raw.get("tw_supply_chain")),
    )


def load_product_catalog(path: Path | None = None) -> ProductCatalog:
    catalog_path = path or DEFAULT_CATALOG_PATH
    payload = json.loads(catalog_path.read_text(encoding="utf-8"))

    products: list[ProductEntry] = []
    seen_ids: set[str] = set()
    for raw in payload.get("products", []):
        product = _build_product(raw)
        if product.id in seen_ids:
            raise ValueError(f"Duplicate product id in catalog: {product.id!r}")
        seen_ids.add(product.id)
        products.append(product)

    if not products:
        raise ValueError(f"Product catalog {catalog_path} contains no products.")

    LOGGER.info("Loaded %s products from catalog %s", len(products), catalog_path)
    return ProductCatalog(version=str(payload.get("version", "unknown")), products=tuple(products))

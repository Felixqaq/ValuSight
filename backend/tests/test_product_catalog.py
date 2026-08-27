from __future__ import annotations

import json
from pathlib import Path

import pytest

from src.product_catalog import (
    DEFAULT_CATALOG_PATH,
    ProductCatalog,
    ProductEntry,
    load_product_catalog,
    normalize_text,
)


def _write_catalog(tmp_path: Path, products: list[dict]) -> Path:
    path = tmp_path / "catalog.json"
    path.write_text(json.dumps({"version": "test", "products": products}), encoding="utf-8")
    return path


def test_shipped_catalog_loads_and_is_consistent() -> None:
    catalog = load_product_catalog()

    assert len(catalog) > 0
    assert catalog.version
    assert len({product.id for product in catalog}) == len(catalog)
    for product in catalog:
        assert product.company
        assert product.keywords
        assert all(keyword == normalize_text(keyword) for keyword in product.keywords)
        if product.ticker:
            assert product.exchange, f"{product.id} has a ticker but no exchange"


def test_shipped_catalog_path_exists() -> None:
    assert DEFAULT_CATALOG_PATH.exists()


def test_ascii_keywords_require_token_boundaries(tmp_path: Path) -> None:
    catalog = load_product_catalog(
        _write_catalog(
            tmp_path,
            [
                {
                    "id": "arm",
                    "product": "Arm",
                    "company": "Arm Holdings plc",
                    "ticker": "ARM",
                    "exchange": "NASDAQ",
                    "keywords": ["arm cortex"],
                }
            ],
        )
    )

    assert catalog.match("New Arm Cortex core benchmarks")
    assert not catalog.match("The warm cortex of the debate")
    assert not catalog.match("arm cortexes are everywhere")


def test_cjk_keywords_match_as_substring(tmp_path: Path) -> None:
    catalog = load_product_catalog(
        _write_catalog(
            tmp_path,
            [
                {
                    "id": "tsmc",
                    "product": "台積電先進製程",
                    "company": "台積電",
                    "ticker": "2330.TW",
                    "exchange": "TWSE",
                    "keywords": ["台積電"],
                }
            ],
        )
    )

    matches = catalog.match("請問台積電的封裝產能")
    assert [product.id for product, _ in matches] == ["tsmc"]


def test_match_scans_every_supplied_text_fragment(tmp_path: Path) -> None:
    catalog = load_product_catalog(
        _write_catalog(
            tmp_path,
            [
                {
                    "id": "steamdeck",
                    "product": "Steam Deck",
                    "company": "Valve Corporation",
                    "keywords": ["steam deck"],
                }
            ],
        )
    )

    assert catalog.match("Handheld gaming thoughts", "I moved to a Steam Deck last month")
    assert not catalog.match(None, "")


def test_match_returns_each_product_once(tmp_path: Path) -> None:
    catalog = load_product_catalog(
        _write_catalog(
            tmp_path,
            [
                {
                    "id": "nvidia",
                    "product": "NVIDIA GPU",
                    "company": "NVIDIA Corporation",
                    "ticker": "NVDA",
                    "exchange": "NASDAQ",
                    "keywords": ["rtx 5090", "geforce"],
                }
            ],
        )
    )

    matches = catalog.match("RTX 5090 vs the older GeForce cards")
    assert len(matches) == 1
    assert matches[0][1] == "rtx 5090"


def test_unlisted_products_are_flagged() -> None:
    entry = ProductEntry(
        id="private",
        product="Private Thing",
        category="工具",
        company="Private Co",
        ticker=None,
        exchange=None,
        keywords=("private thing",),
    )

    assert entry.is_listed is False


def test_missing_required_fields_raise(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="missing required fields"):
        load_product_catalog(_write_catalog(tmp_path, [{"id": "broken", "product": "X"}]))


def test_duplicate_ids_raise(tmp_path: Path) -> None:
    entry = {"id": "dup", "product": "X", "company": "Y", "keywords": ["x"]}
    with pytest.raises(ValueError, match="Duplicate product id"):
        load_product_catalog(_write_catalog(tmp_path, [entry, entry]))


def test_empty_catalog_raises(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="contains no products"):
        load_product_catalog(_write_catalog(tmp_path, []))


def test_catalog_is_iterable_and_sized() -> None:
    catalog = ProductCatalog(
        version="test",
        products=(
            ProductEntry(
                id="a",
                product="A",
                category="c",
                company="Co",
                ticker=None,
                exchange=None,
                keywords=("a",),
            ),
        ),
    )

    assert len(catalog) == 1
    assert [product.id for product in catalog] == ["a"]

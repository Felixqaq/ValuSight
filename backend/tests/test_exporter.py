from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

from src.exporter import export_data


def test_export_data_writes_spec_shaped_json(tmp_path: Path) -> None:
    frame = pd.DataFrame(
        [
            {
                "stock_id": "2317",
                "ticker": "2317.TW",
                "stock_name": "鴻海精密",
                "sector": "電子",
                "exchange": "TWSE",
                "close_price": 50.0,
                "market_cap": 5_000_000_000,
                "week52_high": 80.0,
                "week52_low": 40.0,
                "ncav_per_share": 100.0,
                "fcf_yield": 9.5,
                "normalized_value": 90.0,
                "margin_of_safety": 44.44,
                "margin_of_safety_label": "+44.4% 安全邊際",
                "is_contrarian": True,
                "contrarian_drop_pct": -37.5,
                "risk_tags": ["穩定自由現金流", "高流動性"],
                "health_checks": [{"label": "流動比率 >= 150%", "passed": True, "value": "150.0%"}],
                "price_history": [{"date": "2025-01", "price": 60.0, "intrinsic_value": 90.0}],
                "financial_statements": {
                    "income_statement": {
                        "title": "近一年綜合損益表",
                        "periods": ["2025-12-31"],
                        "rows": [{"key": "Revenue", "label": "營業收入", "values": [1_000.0]}],
                    }
                },
                "monthly_revenue": [{"date": "2025-12-01", "revenue": 500.0}],
                "qualified": True,
            }
        ]
    )

    output_path = tmp_path / "data.json"
    export_data(
        frame,
        output_path,
        featured_stock_id="2317",
        market_indicators={"taiex_index": 21000.12, "vix": 18.5},
        updated_at=datetime(2026, 3, 30, 18, 0, tzinfo=timezone.utc),
    )

    payload = json.loads(output_path.read_text(encoding="utf-8"))
    assert set(payload) == {"meta", "market_confidence", "alpha_insight", "featured_stock", "stocks"}
    assert payload["meta"]["total_stocks_scanned"] == 1
    assert payload["meta"]["total_qualified"] == 1
    assert payload["stocks"][0]["ticker"] == "2317.TW"
    assert payload["stocks"][0]["price_history"][0]["intrinsic_value"] == 90.0
    assert payload["featured_stock"]["stock_id"] == "2317"
    assert payload["featured_stock"]["monthly_revenue"][0]["revenue"] == 500.0

from __future__ import annotations

import pandas as pd

from src.screener import screen_stocks


def test_screen_stocks_applies_all_filters() -> None:
    frame = pd.DataFrame(
        [
            {
                "ticker": "A.TW",
                "close_price": 50.0,
                "ncav_per_share": 100.0,
                "normalized_value": 80.0,
                "current_assets": 150.0,
                "current_liabilities": 100.0,
                "operating_cash_flow_year_1": 10.0,
                "operating_cash_flow_year_2": 20.0,
                "operating_cash_flow_year_3": 30.0,
                "week52_high": 80.0,
                "shareholder_equity": 400.0,
                "total_liabilities": 100.0,
                "operating_income": 60.0,
                "finance_costs": -10.0,
                "fcf_is_undervalued": True,
                "margin_of_safety_label": "+37.5% 安全邊際",
            },
            {
                "ticker": "B.TW",
                "close_price": 50.0,
                "ncav_per_share": 100.0,
                "normalized_value": 80.0,
                "current_assets": 110.0,
                "current_liabilities": 100.0,
                "operating_cash_flow_year_1": 10.0,
                "operating_cash_flow_year_2": 20.0,
                "operating_cash_flow_year_3": 30.0,
                "week52_high": 70.0,
                "shareholder_equity": 400.0,
                "total_liabilities": 100.0,
                "operating_income": 60.0,
                "finance_costs": -10.0,
                "fcf_is_undervalued": False,
                "margin_of_safety_label": "+37.5% 安全邊際",
            },
        ]
    )

    screened = screen_stocks(frame)

    assert bool(screened.loc[0, "qualified"]) is True
    assert bool(screened.loc[0, "is_contrarian"]) is True
    assert screened.loc[0, "risk_tags"] == ["穩定自由現金流", "高流動性", "絕佳逆向機會"]
    assert bool(screened.loc[1, "qualified"]) is False
    assert bool(screened.loc[1, "risk_control_pass"]) is False

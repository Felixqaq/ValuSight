# ValuSight 台股資料層強化 Checklist

更新日期: 2026-04-09

- [x] 在 `backend/src/data_fetcher.py` 對 sector `17` 建立官方優先、FinMind 補空值的 fallback 流程
- [x] 保留官方已有的金融股欄位，不讓 FinMind fallback 覆寫
- [x] 補齊 `total_assets`、`retained_earnings`、`revenue`、`ebit` 等 Altman Z-Score 所需欄位
- [x] 在 `backend/src/valuation.py` 新增非金融股 `Altman Z-Score`
- [x] sector `17` 一律輸出空的 `altman_z_score` / `altman_zone`
- [x] 在 `backend/src/screener.py` 為 sector `17` 建立金融股專屬 health checks 與 qualified 規則
- [x] 在 `backend/src/exporter.py` 讓 `market_confidence` / `alpha_insight` 支援金融股估值餘裕摘要
- [x] 在 `backend/src/exporter.py` 將 `altman_z_score` / `altman_zone` 輸出到 payload
- [x] 在 `frontend/lib/types.ts` 同步新增型別
- [x] 更新 `backend/tests/test_data_fetcher.py`
- [x] 更新 `backend/tests/test_valuation.py`
- [x] 更新 `backend/tests/test_exporter.py`
- [x] 跑完整 backend 測試：`uv run pytest -q`
- [x] 跑 backend compile 驗證：`uv run python -m compileall src tests`
- [x] 做 `2408` live smoke，確認非金融股與 pilot enrichment 正常
- [x] 做 `2882` live smoke，確認 sector `17` fallback 可產出可用財務欄位
- [x] 重跑 `2882` / `2801` live smoke，確認金融股專屬 screener 已生效
- [x] 重跑 `2882` / `2801` live smoke，確認摘要層不再對金融股顯示負的安全邊際敘述
- [x] 做全市場 `fetch_financials()` coverage smoke，確認 sector `17` 所需欄位覆蓋提升
- [x] 更新 `backend/README.md`
- [x] 更新 `docs/SPEC.md`
- [x] 更新 `docs/TAIWAN_DATA_SOURCE_NOTES.md`
- [x] 更新 `docs/superpowers/specs/2026-03-31-taiwan-data-source-redesign.md`

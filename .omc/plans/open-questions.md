# Open Questions

## taiwan-financials-expansion - 2026-04-02 (revised)

### Resolved by iteration 2
- [x] ~~Pipeline runtime impact: fetching 5 years x 4 seasons x ~1800 stocks from MOPS could take significant time~~ — Resolved: disk-based caching added as Step 3.0. ~108K requests on first run, ~1K incremental per subsequent run.
- [x] ~~Financial industry stocks use different field structures~~ — Resolved: Phase 1.1 now requires testing with financial (2882) and insurance (2823) stocks. Step 3.1 requires industry-aware normalization following existing `_normalize_balance_sheet_frame(industry=...)` pattern.
- [x] ~~MOPS viability unknown~~ — Resolved: Phase 1.5 Go/No-Go decision gate with concrete pass/fail criteria added. FinMind fallback path is explicit.

### Still open (to be resolved during Phase 1 research)
- [ ] MOPS rate limiting policy unknown -- Phase 1 research must determine safe request intervals to avoid IP blocks — affects batch size and total pipeline runtime
- [ ] MOPS response format unconfirmed (HTML tables vs JSON vs CSV) -- determines parsing complexity in Step 3.1 — affects implementation effort estimate
- [ ] FinMind free tier exact rate limits unknown (suspected 300-600 req/day) -- may be insufficient for ~1800 stocks x 20 quarters — determines viability as fallback
- [ ] ROC year edge cases: fiscal year companies may report on non-calendar boundaries -- need to confirm MOPS handles `year`/`season` parameters consistently across all listed companies
- [ ] Should financial ratios (ROE, ROA, gross margin) be calculated from raw data or fetched pre-computed from MOPS? -- affects whether we add ratio computation logic to `valuation.py` or store fetched values

```text
Micro-Fund Working Group                                Alpha Researcher
Request for Comments: MF-RFC-0304                     Quant Micro-Fund
Category: Experimental (Gate 0 Hypothesis)                 December 2026
Status: Active (Approved for Gate 1 Backtest)
```

# Gate 0 Hypothesis: Institutional Month-End & 60/40 Rebalance Flow (`rebalance_flow_harvester`)

## Abstract

This memo specifies a low-turnover, calendar-and-plumbing strategy (`rebalance_flow_harvester`) that harvests predictable institutional cash flows around month-end: (1) mechanical **60/40 pension & target-date fund rebalancing** between US Equities (`SPY`) and US Treasuries (`TLT`), and (2) **Turn-of-the-Month (TOM)** payroll/401(k) inflows. The strategy sits in cash roughly 70–75% of the month, minimizing both market beta and bid-ask slippage.

## Status of This Memo

This memo records a **Gate 0** Experimental strategy specification approved by `cio-orchestrator` for Gate 1 purged walk-forward testing. Not authorized for live capital (`GATE_4_LIVE`).

## Copyright Notice

Copyright (c) 2026 Quant Micro-Fund Principal. Educational and internal research specification; not external financial advice.

---

## 1. Economic Counterparty Rationale

Trillions of dollars in US target-date retirement funds, sovereign wealth funds, and corporate pensions operate under rigid **fixed-weight mandates** (e.g., 60% Equities / 40% Bonds) plus automatic end-of-month payroll contributions:
1. **Month-End 60/40 Rebalance Window** (last `3` trading days of the calendar month): When equities (`SPY`) significantly outperform long Treasuries (`TLT`) month-to-date (drift $> \delta$), balanced funds are forced to *sell* `SPY` and *buy* `TLT` to restore target weights—and vice versa when bonds outperform stocks.
2. **Turn-of-the-Month Inflow Window** (last `1` trading day through first `3` trading days of the new month): Automatic 401(k) payroll deposits and institutional cash allocations create persistent net buying pressure in broad US equities (`SPY`).

### 1.1. Requirements Language

The key words "MUST", "MUST NOT", "REQUIRED", "SHALL", "SHALL NOT", "SHOULD", "SHOULD NOT", "RECOMMENDED", "NOT RECOMMENDED", "MAY", and "OPTIONAL" in this document are to be interpreted as described in BCP 14 `[RFC2119]` `[RFC8174]`.

---

## 2. Universe and Mathematical Model (`qtmath`)

- **Universe**: Ultra-liquid institutional benchmark ETFs (`SPY`, `TLT`).
- **Causal Calendar & Drift Rules (`generate_intent` at bar $t$, executed at $t+1$)**:
  1. Identify trading day index within the current calendar month using strictly point-in-time bar timestamps (`available_at`).
  2. **Month-End Rebalance Sleeve** (trading days `>= 18` of the month, i.e., final ~3–4 trading days before month-end, strictly causal without peeking at future calendar holidays):
     - Compute Month-to-Date (MTD) log-return gap $d_{\text{MTD}} = \ln(\text{SPY}_t / \text{SPY}_{\text{m0}}) - \ln(\text{TLT}_t / \text{TLT}_{\text{m0}})$.
     - If $|d_{\text{MTD}}| > \delta$ (`drift_threshold = 0.025`, i.e., 2.5% monthly divergence), take a contrarian rebalance position anticipating pension flows:
       - If $d_{\text{MTD}} > +\delta$ (stocks beat bonds): Long `TLT` (`+0.55`) / Short `SPY` (`-0.25`) *(or defensive long `TLT` only when `long_only_rebal=True`)*.
       - If $d_{\text{MTD}} < -\delta$ (bonds beat stocks): Long `SPY` (`+0.55`) / Short `TLT` (`-0.25`).
  3. **Turn-of-the-Month (TOM) Inflow Sleeve** (first `tom_days = 3` trading days of the new month):
     - Allocate volatility-scaled long exposure to `SPY` (`+0.60`, scaled down if trailing 20-day `annualize_vol` exceeds 22%).
  4. **All Other Trading Days**: Sit **100% in cash** (`{}` weights) — zero market exposure and zero churn.

---

## 3. Free Parameters & Falsification Criteria

- **Free Parameters**: `drift_threshold` (`0.025`, bounds `0.015..0.060`), `rebal_start_day` (`18`, bounds `16..20`), `tom_days` (`3`, bounds `1..5`).
- **Falsification Criteria**: Reject at Gate 2 if `sharpe_t_stat < 2.0`, `deflated_sharpe < 65%`, `alpha_annual <= +0.50%/yr`, `max_drawdown > 12%`, or if out-of-sample return fails to beat passive cash + low-beta `SPY` exposure.

---

## 4. Educational Value for the Principal

Teaches **Market Plumbing vs. Price Indicators**: how institutional mandates and calendar liquidity cycles create clean, ultra-low-turnover return windows that stay uncorrelated with both trend followers and daily mean-reversion bots.

---

## 5. Security and Capital Risk Considerations

Because the strategy holds positions only ~6–7 trading days per month (~18–24 round-trips/year), implementation shortfall stays minimal. During crisis volatility spikes, `RiskSentinel` GARCH volatility scaling and `ES_95` circuit breakers automatically cap position size `[MF-RFC-0002]`.

---

## 6. References

- **`[MF-RFC-0002]`** Micro-Fund Charter & 5-Gate Lifecycle, [../governance/rfc-0002-micro-fund-charter-and-gates.md](../governance/rfc-0002-micro-fund-charter-and-gates.md).
- **`[MF-RFC-0101]`** Uncertainty & Statistical Significance, [../math/rfc-0101-uncertainty-and-statistical-truth.md](../math/rfc-0101-uncertainty-and-statistical-truth.md).
- **`[MF-RFC-0103]`** Factor Attribution & Risk Sizing, [../math/rfc-0103-portfolio-construction-and-risk.md](../math/rfc-0103-portfolio-construction-and-risk.md).

## 7. Author's Address

**Quantitative Alpha Researcher (`alpha-researcher`)** — [`souls/alpha-researcher.md`](../../souls/alpha-researcher.md)

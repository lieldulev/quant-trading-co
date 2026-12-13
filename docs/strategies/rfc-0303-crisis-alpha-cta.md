```text
Micro-Fund Working Group                                Alpha Researcher
Request for Comments: MF-RFC-0303                     Quant Micro-Fund
Category: Experimental (Gate 0 Hypothesis)                 December 2026
Status: Active (Approved for Gate 1 Backtest)
```

# Gate 0 Hypothesis: Cross-Asset Crisis-Alpha CTA (`crisis_alpha_cta`)

## Abstract

This memo specifies a multi-horizon, long/short cross-asset trend-following strategy (`crisis_alpha_cta`) inspired by institutional Managed Futures (CTA) programs. Operating across five genuinely distinct macro pillars—US Equities, Long Treasuries, Gold, Broad Commodities/Energy, and the US Dollar—the strategy harvests persistent macro trends in both rising and falling markets, explicitly targeting positive convexity ("crisis alpha") during prolonged equity-and-bond selloffs such as 2022.

## Status of This Memo

This memo records a **Gate 0** Experimental strategy specification approved by `cio-orchestrator` for Gate 1 purged walk-forward testing. Not authorized for live capital (`GATE_4_LIVE`).

## Copyright Notice

Copyright (c) 2026 Quant Micro-Fund Principal. Educational and internal research specification; not external financial advice.

---

## 1. Economic Counterparty Rationale

Central-bank policy shifts, inflation regimes, and corporate hedging programs unfold over quarters rather than days. Commercial hedgers (airlines, miners, exporters) willingly transfer directional price risk to trend followers, while institutional asset allocators under-react to regime shifts due to quarterly investment committees. Because `crisis_alpha_cta` can go **short** falling bonds or equities while going **long** commodities, gold, or the US Dollar, it earns positive skew precisely when traditional long-only portfolios suffer deep drawdowns.

### 1.1. Requirements Language

The key words "MUST", "MUST NOT", "REQUIRED", "SHALL", "SHALL NOT", "SHOULD", "SHOULD NOT", "RECOMMENDED", "NOT RECOMMENDED", "MAY", and "OPTIONAL" in this document are to be interpreted as described in BCP 14 `[RFC2119]` `[RFC8174]`.

---

## 2. Universe and Mathematical Model (`qtmath`)

- **Five Uncorrelated Macro Pillars**:
  - Equities: `SPY`, `QQQ`
  - Sovereign Duration: `TLT`, `IEF`
  - Precious Metals: `GLD`
  - Commodities / Energy: `DBC`, `XLE`
  - Currency Safe-Haven: `UUP` (US Dollar Index Bullish Fund)
- **Causal Multi-Horizon Breakout Signal (`generate_intent` at $t$, executed at $t+1$)**:
  1. For each asset $i$, compute three normalized Donchian / time-series trend scores across **fast (`20d`)**, **medium (`55d`)**, and **slow (`120d`)** trailing windows:
     - $s_{i,h} = \text{clip}\!\left(\frac{\ln P_{i,t} - \ln P_{i,t-h}}{\sigma_{i,\text{daily}}\sqrt{h}},\; -1,\; +1\right)$
  2. Average the three horizons into a composite directional conviction $c_{i,t} \in [-1, +1]$. Apply a deadband (`|c| < 0.15 -> 0`) to suppress flat-market churn.
  3. **Inverse-Volatility Risk Parity Weighting**: Scale each asset's directional weight inversely to its trailing 20-day `annualize_vol` (`qtmath` Level 5) so low-volatility `UUP`/`IEF` and high-volatility `XLE`/`TLT` contribute equal risk budgets.
  4. Normalize total gross exposure to `gross_target <= 0.90`, subject to `RiskSentinel` Half/Quarter-Kelly, `-12%` MaxDD, and `ES_95` circuit breakers.

---

## 3. Free Parameters & Falsification Criteria

- **Free Parameters**: `fast_win` (`20`, bounds `10..35`), `med_win` (`55`, bounds `35..80`), `slow_win` (`120`, bounds `80..180`), `deadband` (`0.15`, bounds `0.05..0.35`).
- **Falsification Criteria**: Reject at Gate 2 if `sharpe_t_stat < 2.0`, `deflated_sharpe < 65%`, `alpha_annual <= +0.50%/yr`, `max_drawdown > 12%`, or if correlation to `SPY` exceeds `0.50` during market drawdowns.

---

## 4. Educational Value for the Principal

Teaches **Positive Skew, Volatility Scaling, and Crisis Alpha**: why a strategy with a modest ~45% win rate can still compound steadily and protect a long-term equity portfolio when winners run across macro cycles and losers are cut swiftly.

---

## 5. Security and Capital Risk Considerations

Short ETF positions (`TLT`, `SPY`, `DBC`, etc.) require margin/shortability eligibility on Alpaca Paper/Live and whole-share flooring in `ExecutionRouter` `[MF-RFC-0202]`.

---

## 6. References

- **`[MF-RFC-0002]`** Micro-Fund Charter & 5-Gate Lifecycle, [../governance/rfc-0002-micro-fund-charter-and-gates.md](../governance/rfc-0002-micro-fund-charter-and-gates.md).
- **`[MF-RFC-0102]`** Time Series Memory & Volatility Clustering, [../math/rfc-0102-time-series-and-stochastic-paths.md](../math/rfc-0102-time-series-and-stochastic-paths.md).
- **`[MF-RFC-0103]`** Portfolio Construction & Tail Risk, [../math/rfc-0103-portfolio-construction-and-risk.md](../math/rfc-0103-portfolio-construction-and-risk.md).

## 7. Author's Address

**Quantitative Alpha Researcher (`alpha-researcher`)** — [`souls/alpha-researcher.md`](../../souls/alpha-researcher.md)

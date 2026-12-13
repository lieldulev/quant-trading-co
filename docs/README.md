# Micro-Fund Documentation Registry (`docs/`)

This directory holds the authoritative specification, educational curriculum, architecture, and operational records for our personal quantitative trading micro-fund.

Every document in `docs/` follows **RFC 7322** structure as adapted in [MF-RFC-0001](./governance/rfc-0001-doc-and-handover-standard.md) and obeys strict context budgets (**< 2,000 lines** and **< 20,000 words** per file; target **150–450 lines**) so both the human Principal and AI agents can load minimal, surgical context without repetition.

---

## 1. Operating Rules (Quick Summary)

1. **Doc-First Mandate**: Create or update the relevant RFC(s) **before** implementing a new feature, major enhancement, new quantitative concept, or major results/retrospective analysis ([MF-RFC-0001, Section 5](./governance/rfc-0001-doc-and-handover-standard.md)).
2. **Reference Over Repetition**: Cite existing definitions by `[MF-RFC-XXXX, Section Y]` instead of duplicating formulas, risk limits, or architectural contracts.
3. **Deterministic Math Only**: Agents MUST NOT perform quantitative arithmetic in-head; calculations MUST reference and execute tested functions (anchored on `qtmath` from `51bodila/quant-trading-math`).

---

## 2. RFC Registry & Directory Map

### `governance/` — Standards, Charter, and Lifecycle Gates
| ID | File | Category | Summary |
|:---|:---|:---|:---|
| `MF-RFC-0001` | [rfc-0001-doc-and-handover-standard.md](./governance/rfc-0001-doc-and-handover-standard.md) | Best Current Practice | RFC 7322 style profile, size budgets, doc-first triggers, and AI agent handover packets. |
| `MF-RFC-0002` | [rfc-0002-micro-fund-charter-and-gates.md](./governance/rfc-0002-micro-fund-charter-and-gates.md) | Best Current Practice | Dual mandate (profit + education), desk governance, and 5-gate simulation-to-live lifecycle. |
| `MF-RFC-0003` | [rfc-0003-soul-refinement-and-feedback-loops.md](./governance/rfc-0003-soul-refinement-and-feedback-loops.md) | Best Current Practice | SOUL mutability layers, anti-overfitting prompt rules, and per-position feedback loops. |

### `math/` — Quantitative Trading Curriculum & `qtmath` Reference
| ID | File | Category | `qtmath` Levels | Summary |
|:---|:---|:---|:---|:---|
| `MF-RFC-0100` | [rfc-0100-curriculum-and-discretionary-bridge.md](./math/rfc-0100-curriculum-and-discretionary-bridge.md) | Informational | Overview (1–10) | Bridging +10% CAGR long-term investing to systematic quant trading; full 50-formula map. |
| `MF-RFC-0101` | [rfc-0101-uncertainty-and-statistical-truth.md](./math/rfc-0101-uncertainty-and-statistical-truth.md) | Informational | Levels 1, 2, 10 | Probability, Sharpe significance, multiple testing, purged walk-forward, Deflated Sharpe, HMMs. |
| `MF-RFC-0102` | [rfc-0102-time-series-and-stochastic-paths.md](./math/rfc-0102-time-series-and-stochastic-paths.md) | Informational | Levels 5, 6 | Log returns, ACF, ADF stationarity, cointegration half-life, GARCH(1,1), GBM, Itô, ruin math. |
| `MF-RFC-0103` | [rfc-0103-portfolio-construction-and-risk.md](./math/rfc-0103-portfolio-construction-and-risk.md) | Informational | Levels 3, 4, 8 | Covariance, PCA, conditioning, Ledoit-Wolf shrinkage, Markowitz traps, factor alpha, Kelly, VaR/ES. |
| `MF-RFC-0104` | [rfc-0104-execution-and-derivatives.md](./math/rfc-0104-execution-and-derivatives.md) | Informational | Levels 7, 9 | Spread, book imbalance, square-root impact, VWAP/TWAP, shortfall, Avellaneda-Stoikov, options/Greeks. |

### `architecture/` — Platform & Tool Specifications
| ID | File | Category | Summary |
|:---|:---|:---|:---|
| `MF-RFC-0200` | [rfc-0200-platform-lifecycle-blueprint.md](./architecture/rfc-0200-platform-lifecycle-blueprint.md) | Standards Track (Active) | End-to-end tool blueprint supporting research, backtesting, multi-week real-data simulation, execution, review, and education. |
| `MF-RFC-0201` | [rfc-0201-data-and-alpaca-adapter.md](./architecture/rfc-0201-data-and-alpaca-adapter.md) | Standards Track (Active) | Point-in-time market store, immutable SQLite audit ledger, and air-gapped Alpaca US Equities adapter. |
| `MF-RFC-0202` | [rfc-0202-research-risk-and-simulation-engine.md](./architecture/rfc-0202-research-risk-and-simulation-engine.md) | Standards Track (Active) | Unified strategy runtime, purged walk-forward runner, Risk Sentinel middleware, and Gate 3 shortfall simulator. |
| `MF-RFC-0203` | [rfc-0203-cli-and-web-cockpit.md](./architecture/rfc-0203-cli-and-web-cockpit.md) | Standards Track (Active) | Deterministic `fund` CLI commands and local Web Cockpit with embedded `quant-educator` math explainers. |

### `strategies/` — Trading Bot Hypotheses & Gate Dossiers
| ID | File | Category | Summary |
|:---|:---|:---|:---|
| `MF-RFC-0301` | [rfc-0301-baseline-etf-strategies.md](./strategies/rfc-0301-baseline-etf-strategies.md) | Experimental (Gate 0) | Initial two orthogonal US ETF bots: `etf_regime_momentum` (HMM-filtered trend) and `etf_pairs_reversion` (ADF/half-life pairs). |
| `MF-RFC-0302` | [rfc-0302-pca-eigen-stat-arb.md](./strategies/rfc-0302-pca-eigen-stat-arb.md) | Experimental (Gate 0) | `pca_stat_arb`: Market-neutral multi-ETF statistical arbitrage trading orthogonal PCA residuals with ADF/half-life gating. |
| `MF-RFC-0303` | [rfc-0303-crisis-alpha-cta.md](./strategies/rfc-0303-crisis-alpha-cta.md) | Experimental (Gate 0) | `crisis_alpha_cta`: Long/short multi-horizon cross-asset breakout trend follower across Equities, Bonds, Gold, Commodities, and USD. |
| `MF-RFC-0304` | [rfc-0304-rebalance-flow-harvester.md](./strategies/rfc-0304-rebalance-flow-harvester.md) | Experimental (Gate 0) | `rebalance_flow_harvester`: Low-turnover calendar & institutional plumbing harvester (month-end 60/40 pension drift + turn-of-month inflows). |

### `retros/` — Simulation Soak Reviews & Calibration Retrospectives
| ID | File | Category | Summary |
|:---|:---|:---|:---|
| `MF-RFC-0401` | [rfc-0401-v1-platform-calibration.md](./retros/rfc-0401-v1-platform-calibration.md) | Informational (Retrospective) | Initial v1 platform calibration, Red-Team audit remediation (`B1`–`B5`), and baseline trial ledger output. |

---

## 3. Agent Context Loading Matrix

To preserve context clarity, agents load ONLY the documents mapped to their active task and [SOUL](../souls/README.md):

- **All Agents**: `MF-RFC-0001` (handover protocol) + `MF-RFC-0002` (gates & authority).
- **Alpha Researcher**: `MF-RFC-0101`, `MF-RFC-0102`, plus active `strategies/` RFC.
- **Risk Sentinel**: `MF-RFC-0101`, `MF-RFC-0103`, plus active `strategies/` RFC.
- **Systems Architect**: `MF-RFC-0200` + target subsystem RFC.
- **Execution Trader**: `MF-RFC-0104` + `MF-RFC-0200` (Execution Plane).
- **Performance Analyst**: `MF-RFC-0103` + `retros/` templates.
- **Quant Educator**: `MF-RFC-0100` through `MF-RFC-0104` as needed for Principal tutoring.

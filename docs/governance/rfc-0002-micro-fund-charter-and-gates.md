```text
Micro-Fund Working Group                                 CIO Orchestrator
Request for Comments: MF-RFC-0002                     Quant Micro-Fund
Category: Best Current Practice                            December 2026
Status: Active
```

# Micro-Fund Charter, Dual Mandate, and Capital Promotion Gates

## Abstract

This memo establishes the operating constitution of our personal quantitative trading micro-fund. It defines the fund's dual mandate—generating risk-adjusted net profit while systematically educating the Principal—establishes separation of duties across seven specialized agent seats, and enforces a strict five-gate lifecycle requiring multi-week real-data simulation before any live capital is deployed.

## Status of This Memo

This memo specifies an active Best Current Practice governing all research, software engineering, simulation, and capital allocation decisions in this repository. Compliance with `[MF-RFC-0001]` is mandatory.

## Copyright Notice

Copyright (c) 2026 Quant Micro-Fund Principal. Educational and internal operational specification; not external financial advice.

## Table of Contents

1. [Introduction](#1-introduction)
   1.1. [Requirements Language](#11-requirements-language)
2. [Dual Mandate and Benchmark Philosophy](#2-dual-mandate-and-benchmark-philosophy)
3. [Organizational Governance and Separation of Duties](#3-organizational-governance-and-separation-of-duties)
4. [Five-Gate Strategy Promotion Lifecycle](#4-five-gate-strategy-promotion-lifecycle)
5. [Non-Negotiable Risk Invariants](#5-non-negotiable-risk-invariants)
6. [Security and Capital Risk Considerations](#6-security-and-capital-risk-considerations)
7. [References](#7-references)
   7.1. [Normative References](#71-normative-references)
   7.2. [Informative References](#72-informative-references)
8. [Author's Address](#8-authors-address)

---

## 1. Introduction

Retail trading bots fail predominantly for three reasons: (1) deploying curve-fitted backtests that mistake statistical noise or look-ahead leakage for alpha, (2) ignoring transaction spreads and market impact that erase gross gains, and (3) treating algorithms as opaque "black boxes" that the owner abandons or overrides in panic during the first drawdown.

We counter these failure modes by operating as an institutional-grade **micro-fund** built around a single human Principal (General Partner / Portfolio Owner) supported by an autonomous desk of specialized AI agents (`souls/`).

### 1.1. Requirements Language

The key words "MUST", "MUST NOT", "REQUIRED", "SHALL", "SHALL NOT", "SHOULD", "SHOULD NOT", "RECOMMENDED", "NOT RECOMMENDED", "MAY", and "OPTIONAL" in this document are to be interpreted as described in BCP 14 `[RFC2119]` `[RFC8174]`.

---

## 2. Dual Mandate and Benchmark Philosophy

Every project milestone and strategy candidate MUST satisfy two equal mandates:

1. **Economic Mandate (Make Money Safely)**: Generate positive net returns after realistic spreads, commissions, slippage, taxes/funding considerations, and factor risk adjustment. Because the Principal already holds a decade-long discretionary investing track record averaging **+10% annual return**, our quant bots MUST justify their existence by delivering **true orthogonal alpha** (uncorrelated return streams, volatility harvesting, or superior Sharpe/drawdown efficiency) rather than disguised high-beta market exposure `[MF-RFC-0103, Section 4.1]`.
2. **Educational Mandate (Zero Black Boxes)**: No tool subsystem or trading bot SHALL graduate to live capital unless the Principal understands *what* mathematical edge it exploits, *where* that edge leaks money, and *under which regime* it breaks. Every strategy RFC MUST include an intuitive + arithmetic briefing validated with the `quant-educator`.

---

## 3. Organizational Governance and Separation of Duties

Institutional funds separate signal creation from risk auditing so no researcher grades their own homework. Our micro-fund enforces the following governance structure (detailed in [`souls/README.md`](../../souls/README.md)):

```
                  +-----------------------------------+
                  |     HUMAN PRINCIPAL (GP / Owner)  |
                  |  Final Capital & Live Gate Signoff|
                  +-----------------+-----------------+
                                    |
                  +-----------------v-----------------+
                  |  CIO Orchestrator (Chief of Staff)|
                  +---+---------+-------+---------+---+
                      |         |       |         |
       +--------------+   +-----+--+ +--+-----+   +--------------+
       v                  v        | |        v                  v
+--------------+  +--------------+ | | +--------------+  +---------------+
|    Alpha     |  |     Risk     | | | |  Execution   |  |   Systems     |
|  Researcher  |  |   Sentinel   | | | |    Trader    |  |  Architect    |
| (Proposes)   |  | (VETO Power) | | | | (Microstruct)|  | (Builds Tool) |
+--------------+  +--------------+ | | +--------------+  +---------------+
                                   | |
                    +--------------+ +--------------+
                    v                               v
            +---------------+               +---------------+
            |  Performance  |               |     Quant     |
            |    Analyst    |               |   Educator    |
            | (Attribution) |               | (Comprehension|
            +---------------+               |   Co-Sign)    |
                                            +---------------+
```

### 3.1. Checks and Balances

- **`alpha-researcher` Proposes, Never Approves**: May design signals and run walk-forward experiments, but CANNOT approve risk limits or promote a bot.
- **`risk-sentinel` Holds Unilateral Veto**: MUST audit every strategy for backtest biases, multiple-testing inflation, covariance conditioning, tail risk, and factor overlap. A `VETO` blocks promotion until remediated.
- **`quant-educator` Holds Comprehension Sign-Off**: Before Gate 4 (Live Trading), `quant-educator` verifies that the strategy's math and failure modes have been clearly taught to and accepted by the Principal.
- **Human Principal Holds Exclusive Live-Capital Key**: No agent MAY enable live broker order routing or increase portfolio capital caps without explicit Principal confirmation.

---

## 4. Five-Gate Strategy Promotion Lifecycle

Every trading bot MUST traverse Gates 0 through 4 sequentially. Skipping a gate is strictly prohibited.

| Gate | Name | Required Artifacts & Quantitative Passing Bar | Sign-Off Required |
|:---:|:---|:---|:---|
| **0** | **Hypothesis RFC** | New `docs/strategies/rfc-03XX-*.md` stating economic rationale (who is on the other side of the trade and why?), mathematical model, expected holding period, and falsification criteria. | `cio-orchestrator` |
| **1** | **Honest Backtest** | Executed via our platform using `qtmath`: strict `lag >= 1`, survivorship-clean universe, purged walk-forward splits, realistic `[MF-RFC-0104]` spread + square-root impact costs, and trial count `N` logged. Must pass Sharpe `t-stat > 2.0` and Deflated Sharpe threshold `[MF-RFC-0101]`. | `alpha-researcher` + `execution-trader` |
| **2** | **Risk & Factor Audit** | CAPM & Fama-French regression proving genuine `alpha`, Ledoit-Wolf shrunk covariance check, Fractional Kelly sizing cap (`<= 0.5x` Kelly), parametric + historical VaR/ES and max-drawdown stress tests `[MF-RFC-0103]`. | `risk-sentinel` |
| **3** | **Real-Data Simulation Soak** | Minimum **3 to 4 weeks** of continuous forward paper/shadow execution on live market data feeds with zero code patches mid-run. Tracks live Implementation Shortfall, latency, data drops, and backtest-vs-sim tracking error. Produces a `docs/retros/rfc-04XX-*.md` report. | `performance-analyst` + `risk-sentinel` |
| **4** | **Graduated Live Deployment** | Starts at a pilot capital tranche (e.g., 10–20% of target bot allocation) with automated kill-switches armed. Scales only after scheduled retrospective reviews. | `quant-educator` + **Human Principal** |

---

## 5. Non-Negotiable Risk Invariants

The platform tool (`[MF-RFC-0200]`) MUST enforce these invariants in code, independent of individual bot logic:

1. **No Martingale / Averaging Down**: Increasing bet size solely in response to losing streaks is mathematically prohibited `[MF-RFC-0102, Section 5.3]`.
2. **Fractional Kelly Ceiling**: Position sizing MUST NOT exceed Half-Kelly (`0.5 * f*`), and SHOULD default to Quarter-Kelly (`0.25 * f*`) during initial live tranches `[MF-RFC-0103, Section 4.3]`.
3. **Trial Counter Integrity**: Every parameter sweep or signal variant tested MUST increment the global/family trial counter `N` used to compute the Deflated Sharpe Ratio `[MF-RFC-0101, Section 4.3]`.
4. **Hard Circuit Breakers**: Automated kill-switches MUST flatten or halt order submission if daily loss exceeds the configured Expected Shortfall threshold, if strategy drawdown breaches its RFC max-drawdown budget, or if market data becomes stale.

---

## 6. Security and Capital Risk Considerations

1. **Simulation-to-Live Isolation**: Paper simulation environments and live brokerage credentials MUST use separate configuration profiles and distinct API keys so a simulation test can never emit a live order.
2. **Runaway Loop Protection**: Order routers MUST enforce hard rate limits (orders per minute), maximum single-order notional caps, and maximum gross/net portfolio exposure caps at the gateway layer before any network call leaves the host.
3. **Overconfidence After Short Win Streaks**: Even a zero-edge strategy frequently wins over 2–3 weeks by chance. Gate 3 evaluates execution fidelity, cost accuracy, and distribution alignment—not merely whether simulated PnL happened to be green.

---

## 7. References

### 7.1. Normative References

- **`[RFC2119]`** Bradner, S., "Key words for use in RFCs to Indicate Requirement Levels", BCP 14, RFC 2119, March 1997.
- **`[RFC8174]`** Leiba, B., "Ambiguity of Uppercase vs Lowercase in RFC 2119 Key Words", BCP 14, RFC 8174, May 2017.
- **`[MF-RFC-0001]`** CIO Orchestrator, "Documentation Style, Context Budgets, and Agent Handover Standard", [rfc-0001-doc-and-handover-standard.md](./rfc-0001-doc-and-handover-standard.md), December 2026.
- **`[QTMATH]`** 51bodila, "quant-trading-math", GitHub Repository, https://github.com/51bodila/quant-trading-math.

### 7.2. Informative References

- **`[MF-RFC-0101]`** Quant Educator & Risk Sentinel, "Uncertainty, Statistical Significance, and Anti-Overfitting Math", [../math/rfc-0101-uncertainty-and-statistical-truth.md](../math/rfc-0101-uncertainty-and-statistical-truth.md), December 2026.
- **`[MF-RFC-0102]`** Alpha Researcher, "Time Series Memory, Volatility Clustering, and Stochastic Paths", [../math/rfc-0102-time-series-and-stochastic-paths.md](../math/rfc-0102-time-series-and-stochastic-paths.md), December 2026.
- **`[MF-RFC-0103]`** Risk Sentinel, "Portfolio Construction, Factor Attribution, and Risk Sizing", [../math/rfc-0103-portfolio-construction-and-risk.md](../math/rfc-0103-portfolio-construction-and-risk.md), December 2026.
- **`[MF-RFC-0104]`** Execution Trader, "Market Microstructure, Execution Costs, and Derivatives Pricing", [../math/rfc-0104-execution-and-derivatives.md](../math/rfc-0104-execution-and-derivatives.md), December 2026.
- **`[MF-RFC-0200]`** Systems Architect, "Micro-Fund Platform Architecture and Lifecycle Blueprint", [../architecture/rfc-0200-platform-lifecycle-blueprint.md](../architecture/rfc-0200-platform-lifecycle-blueprint.md), December 2026.

---

## 8. Author's Address

**CIO & Chief of Staff (`cio-orchestrator`)**  
SOUL Specification: [`souls/cio-orchestrator.md`](../../souls/cio-orchestrator.md)

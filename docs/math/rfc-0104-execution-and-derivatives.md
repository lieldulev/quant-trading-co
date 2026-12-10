```text
Micro-Fund Working Group                                Execution Trader
Request for Comments: MF-RFC-0104                     Quant Micro-Fund
Category: Informational                                    December 2026
Status: Active
```

# Market Microstructure, Execution Costs, and Derivatives Pricing

## Abstract

This memo covers **Microstructure & Execution (Level 9)** and **Derivatives Pricing (Level 7)** from `[QTMATH]`. Level 9 explains *where theoretical bot alpha leaks out* between signal decision and real fills (`bid-ask spread`, `order-book imbalance`, `square-root market impact`, `VWAP/TWAP`, `implementation shortfall`, and `Avellaneda-Stoikov` inventory skew). Level 7 establishes option pricing, arbitrage parity, Greeks hedging, implied-versus-realized volatility, and delta-hedged Gamma P&L.

## Status of This Memo

This memo is an active educational and normative execution reference for Gate 1 cost modeling, Gate 3 multi-week live-data simulation, and optional derivatives overlays `[MF-RFC-0002]`.

## Copyright Notice

Copyright (c) 2026 Quant Micro-Fund Principal. Educational and internal operational reference.

## Table of Contents

1. [Introduction](#1-introduction)
   1.1. [Requirements Language](#11-requirements-language)
2. [Level 9: Microstructure & Execution — Where the Edge Leaks Out](#2-level-9-microstructure--execution--where-the-edge-leaks-out)
3. [Level 7: Derivatives — Pricing Future Volatility and Tail Hedges](#3-level-7-derivatives--pricing-future-volatility-and-tail-hedges)
4. [Principal Self-Check Intuition Anchor](#4-principal-self-check-intuition-anchor)
5. [Security and Capital Risk Considerations](#5-security-and-capital-risk-considerations)
6. [References](#6-references)
   6.1. [Normative References](#61-normative-references)
   6.2. [Informative References](#62-informative-references)
7. [Author's Address](#7-authors-address)

---

## 1. Introduction

When buying and holding equities for years, execution mechanics barely register on total return. When running quantitative bots that rebalance weekly, daily, or intraday, **execution is often the difference between +25% and -10%**. Every backtest and every week of our real-data simulation soak MUST explicitly model and measure the Level 9 cost equations below.

### 1.1. Requirements Language

The key words "MUST", "MUST NOT", "REQUIRED", "SHALL", "SHALL NOT", "SHOULD", "SHOULD NOT", "RECOMMENDED", "NOT RECOMMENDED", "MAY", and "OPTIONAL" in this document are to be interpreted as described in BCP 14 `[RFC2119]` `[RFC8174]`.

---

## 2. Level 9: Microstructure & Execution — Where the Edge Leaks Out

Module: `qtmath.level09_microstructure` (`qm.microstructure`).

### 2.1. Mid Price and Quoted Spread (`9.1`)

$$\text{mid} = \frac{\text{bid} + \text{ask}}{2}, \qquad \text{spread}_{\text{bps}} = \frac{\text{ask} - \text{bid}}{\text{mid}} \times 10^4$$

- **The Round-Trip Hurdle**: At bid `99.98` and ask `100.02`, mid is `100.00` and quoted spread is **4.0 bps** (1 bp = 0.01%). Crossing the spread with market orders pays half the spread on entry (2 bps) and half on exit (2 bps). Market makers earn that 4 bps in exchange for bearing **inventory risk** and **adverse selection** (trading against better-informed order flow).
- **`qtmath` Functions**: `mid_price`, `spread_bps`, `half_spread_cost_bps`.

### 2.2. Order-Book Imbalance and Size-Weighted Mid (`9.2`)

$$I = \frac{Q_{\text{bid}}}{Q_{\text{bid}} + Q_{\text{ask}}}, \qquad P_w = \frac{P_{\text{bid}} Q_{\text{ask}} + P_{\text{ask}} Q_{\text{bid}}}{Q_{\text{bid}} + Q_{\text{ask}}}$$

- **Where It Makes Money**: When bid `99.98` holds size `10` and ask `100.02` holds size `30`, imbalance $I = 0.25$ (heavy seller queue) and micro-price $P_w = 99.99$ sits closer to the thinner bid side—because the thin side depletes first. Smart limit-order routers inspect $I$ and $P_w$ to avoid buying right before a tick down.
- **`qtmath` Functions**: `book_imbalance`, `weighted_mid`.

### 2.3. Square-Root Market Impact Law (`9.3`)

$$\frac{\Delta P}{P} \approx Y\,\sigma \sqrt{\frac{Q}{V}}$$

where $\sigma$ is daily volatility, $Q$ is your order size, $V$ is daily market volume, and $Y \approx 0.5\text{--}1.0$ is a market constant.
- **Why Strategy Capacity Is Finite**: On an asset with $\sigma = 2\%$ (`0.02`), trading $Q/V = 1\%$ of daily volume ($Y=1$) moves the price against you by $0.02 \times \sqrt{0.01} = \mathbf{0.20\%}$ (20 bps!). If your signal's gross edge is 10 bps, trading that size loses money. Splitting the order into 4 time-spaced slices of $0.25\%$ volume cuts per-slice impact to $10$ bps while accepting drift risk during execution.
- **`qtmath` Functions**: `sqrt_impact(sigma, order_size, daily_volume, y=1.0)`.

### 2.4. VWAP, TWAP, and Implementation Shortfall (`9.4`)

$$\mathrm{VWAP} = \frac{\sum p_i q_i}{\sum q_i}, \qquad \mathrm{TWAP} = \frac{1}{n}\sum_{i=1}^n p_i, \qquad \text{Shortfall} = \text{Paper P\&L} - \text{Real P\&L}$$

- **Benchmarks**: `VWAP` schedules child orders proportionally to market volume depth; `TWAP` slices evenly across time (preferred in thin markets or when avoiding predictable crowd schedules).
- **Implementation Shortfall (Our Gate 3 Truth Metric)**: If our signal decides to buy `100` shares when mid is `100.00` (paper cost \$10,000), and our simulated/real fills execute `50 @ 100.10` and `50 @ 100.30` (actual cost \$10,020), Implementation Shortfall is **\$20.00** (20 bps). Every order in Gate 3 simulation MUST log shortfall.
- **`qtmath` Functions**: `vwap`, `twap`, `implementation_shortfall`.

### 2.5. Avellaneda-Stoikov Optimal Quoting (`9.5`)

$$r = s - q\gamma\sigma^2(T - t), \qquad \delta_{\text{bid}} + \delta_{\text{ask}} = \gamma\sigma^2(T - t) + \frac{2}{\gamma}\ln\!\left(1 + \frac{\gamma}{k}\right)$$

- **Plain Meaning**: Shows how passive limit-order bots manage inventory $q$. When long $q > 0$, reservation price $r$ shifts *below* mid $s$, lowering both your bid and ask so buyers hit your ask sooner and you stop accumulating more inventory.
- **`qtmath` Functions**: `reservation_price`, `optimal_spread`, `as_quotes`.

---

## 3. Level 7: Derivatives — Pricing Future Volatility and Tail Hedges

Module: `qtmath.level07_derivatives` (`qm.derivatives`). Even if our initial bots trade spot equities, ETFs, or futures/crypto without options, Level 7 provides essential literacy for tail hedging and volatility signals.

### 3.1. Black-Scholes (`7.1`) & Put-Call Parity (`7.2`)

$$C = S\,N(d_1) - K e^{-rT} N(d_2), \qquad C - P = S - K e^{-rT}$$

$$d_1 = \frac{\ln(S/K) + (r + \sigma^2/2)T}{\sigma\sqrt{T}}, \qquad d_2 = d_1 - \sigma\sqrt{T}$$

- **Worked Reference ($S=K=100, r=5\%, \sigma=20\%, T=1$)**: Call $C = \mathbf{10.45}$; by put-call parity, Put $P = 10.45 - 100 + 95.12 = \mathbf{5.57}$. Any violation beyond spread/borrow friction is a static arbitrage (`parity_gap`). Note Black-Scholes assumes constant volatility and continuous jump-free paths—assumptions violated first by crash jumps and the implied volatility skew.
- **`qtmath` Functions**: `d1_d2`, `black_scholes_call`, `black_scholes_put`, `put_from_call`, `call_from_put`, `parity_gap`.

### 3.2. The Greeks (`7.3`), Implied Volatility (`7.4`), and Gamma P&L (`7.5`)

$$\Delta = \frac{\partial V}{\partial S}, \quad \Gamma = \frac{\partial^2 V}{\partial S^2}, \quad \Theta = \frac{\partial V}{\partial t}, \quad \nu = \frac{\partial V}{\partial \sigma}$$

$$\text{Delta-Hedged Gamma P\&L} \approx \tfrac{1}{2}\Gamma S^2\left(\sigma_{\text{realized}}^2 - \sigma_{\text{implied}}^2\right)dt$$

- **Where Volatility Trading Makes Money**: `implied_vol` inverts market option prices to read the fear/movement priced in by dealers (creating a "smile/skew" because downside crash puts command a fat-tail premium). A delta-hedged option position profits when realized market movement exceeds implied volatility (daily break-even move $\approx S\,\sigma_{\text{imp}}\sqrt{dt} = \$1.26$ in the baseline example) and bleeds time decay ($\Theta$) when markets sit flat.
- **`qtmath` Functions**: `delta`, `gamma`, `vega`, `theta`, `rho`, `implied_vol`, `gamma_pnl`, `breakeven_move`.

---

## 4. Principal Self-Check Intuition Anchor

1. **Turnover Budget**: Before approving any daily bot, multiply its annual round-trip trades by (`spread_bps + 2 * sqrt_impact_bps + fees`). If friction consumes $>40\%$ of gross alpha, slow the turnover down or use passive limit orders.
2. **Capacity Discipline**: Because ours is a personal micro-fund rather than a \$5B institution, small order sizes ($Q/V \ll 0.01\%$) are our **greatest structural advantage**—keeping `sqrt_impact` tiny in liquid markets!

---

## 5. Security and Capital Risk Considerations

1. **Illiquid Spread Widening**: Backtesting with fixed 2-bps slippage fails violently during news shocks when spreads widen $10\text{--}50\times$. Execution routers MUST enforce a `MAX_SPREAD_BPS` guard that pauses market orders when live spreads blow out.
2. **Unfilled Limit Order Adverse Selection**: Naive backtests assume limit orders fill whenever price touches the limit level. In reality, limit buys fill 100% of the time when price crashes *through* you, and often miss when price bounces away. Gate 3 live-data simulation MUST use conservative queue/cross-through fill assumptions.

---

## 6. References

### 6.1. Normative References

- **`[RFC2119]`** Bradner, S., "Key words for use in RFCs to Indicate Requirement Levels", BCP 14, RFC 2119, March 1997.
- **`[RFC8174]`** Leiba, B., "Ambiguity of Uppercase vs Lowercase in RFC 2119 Key Words", BCP 14, RFC 8174, May 2017.
- **`[MF-RFC-0002]`** CIO Orchestrator, "Micro-Fund Charter, Dual Mandate, and Capital Promotion Gates", [../governance/rfc-0002-micro-fund-charter-and-gates.md](../governance/rfc-0002-micro-fund-charter-and-gates.md), December 2026.
- **`[QTMATH]`** 51bodila, "quant-trading-math (`level07_derivatives`, `level09_microstructure`)", GitHub Repository, https://github.com/51bodila/quant-trading-math.

### 6.2. Informative References

- **`[MF-RFC-0100]`** Quant Educator, "Quantitative Trading Curriculum and the Discretionary-to-Quant Bridge", [./rfc-0100-curriculum-and-discretionary-bridge.md](./rfc-0100-curriculum-and-discretionary-bridge.md), December 2026.

---

## 7. Author's Address

**Execution & Microstructure Specialist (`execution-trader`)**  
SOUL Specification: [`souls/execution-trader.md`](../../souls/execution-trader.md)

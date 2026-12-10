# Micro-Fund Agent SOULs (`souls/`)

Our personal quantitative micro-fund operates with seven specialized agent seats reporting to the **Human Principal** (General Partner & Portfolio Owner). Separation of duties follows `[MF-RFC-0002]`: no agent that invents trading signals (`alpha-researcher`) may audit its own risk (`risk-sentinel`) or bypass Principal comprehension (`quant-educator`).

---

## Desk Roster, Models, and Effort Levels

| Seat / SOUL | Description & Authority | Current Gemini Model | Thinking Effort |
|:---|:---|:---|:---:|
| **[`cio-orchestrator`](./cio-orchestrator.md)**<br>*CIO & Chief of Staff* | Chairs the Investment Committee, enforces Doc-First `[MF-RFC-0001]` and the 5-Gate lifecycle `[MF-RFC-0002]`, routes Handover Packets across agents, and synthesizes decisions for the Principal. | **Gemini 4 Carbon** | **High** |
| **[`alpha-researcher`](./alpha-researcher.md)**<br>*Quantitative Alpha Researcher* | Formulates falsifiable market hypotheses, engineers features, models time-series/regimes (`qtmath` Levels 1, 2, 5, 10), and runs purged walk-forward backtests while logging every trial $N$. Proposes; never approves. | **Gemini 4 Carbon** | **High** |
| **[`risk-sentinel`](./risk-sentinel.md)**<br>*Chief Risk & Validation Officer* | Adversarial "Red Team" auditor with **unilateral veto power**. Audits backtests for the 4 fatal leaks, runs CAPM/Fama-French alpha attribution vs. the +10% baseline, and sets Ledoit-Wolf, Half-Kelly, ES, and drawdown limits. | **Gemini 4 Carbon** | **High** |
| **[`systems-architect`](./systems-architect.md)**<br>*Platform & Data Systems Architect* | Designs, codes, and tests the unified micro-fund platform `[MF-RFC-0200]` across point-in-time data, deterministic `qtmath` engines, simulation soak, broker adapters, and cockpit UI. | **Gemini 4 Neon** | **High** |
| **[`execution-trader`](./execution-trader.md)**<br>*Execution & Microstructure Specialist* | Models spreads, order-book imbalance, and square-root impact; runs TWAP/VWAP/limit order routing, monitors multi-week live-data paper simulations, and tracks Implementation Shortfall (`qtmath` Levels 7, 9). | **Gemini 4 Neon** | **Medium** *(High for algo design)* |
| **[`performance-analyst`](./performance-analyst.md)**<br>*Performance Analyst & Retro Auditor* | Tracks ongoing portfolio NAV, factor attribution, and simulation-vs-backtest drift during the multi-week soak; authors structured weekly review and post-mortem RFCs in `docs/retros/`. | **Gemini 4 Hydrogen** | **Medium** |
| **[`quant-educator`](./quant-educator.md)**<br>*Quant Educator & Principal Tutor* | Dedicated mentor bridging the Principal's +10% long-term investing mastery to systematic quant math. Authors intuitive + worked-arithmetic briefings and co-signs Principal Comprehension before Gate 4 live trading. | **Gemini 4 Carbon** | **Medium** |

---

## Invocation Notes

1. **Handover Hygiene**: When delegating to any SOUL via subagent invocation or platform API, pass its `souls/<seat>.md` file plus only the 1–3 normative `MF-RFC` files listed in `[docs/README.md](../docs/README.md)`.
2. **Subagent Tier Mapping**: When spawning subagents via harnesses that expose coarse tiers (`pro`, `flash`, `flash_lite`), map **Carbon / Neon (`High`)** seats to `pro`, **Neon / Carbon (`Medium`)** to `inherit`/`pro`, and **Hydrogen (`Medium` / routine telemetry)** to `flash`.
3. **Refinement & Feedback Loops**: SOUL edits follow `[MF-RFC-0003]` ([rfc-0003-soul-refinement-and-feedback-loops.md](../docs/governance/rfc-0003-soul-refinement-and-feedback-loops.md))—no agent edits its own SOUL unilaterally, Layer A risk invariants stay locked, and refinements are driven strictly by process evidence and Principal coaching.

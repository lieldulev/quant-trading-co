# Autonomous Quantitative Micro-Fund

**Run an institutional-grade quantitative trading desk on a personal portfolio—and actually understand every trade it makes.**

![Quant Micro-Fund Web Cockpit](docs/assets/cockpit.gif)

---

## Copy Paste this to your agent:

```text
Clone https://github.com/lieldulev/quant-trading-co and read AGENTS.md, docs/README.md, and souls/README.md first.
Help me set up and run this personal quantitative micro-fund locally:
1. Create a Python virtual environment and install dependencies (`pip install -e ".[dev]"`).
2. Walk me through creating a git-ignored `.env` from `.env.example` (with Alpaca Paper API keys or offline fixture mode, keeping `FUND_EXECUTION_MODE=PAPER`).
3. Sync market history, run the initial purged walk-forward backtests, and launch the local Web Cockpit (`fund cockpit`).
4. Act as the desk's CIO Orchestrator and Quant Educator—follow the Doc-First RFC rules, explain the math and risk audits in plain English, and never unlock live capital without my explicit Gate 4 approval.
```

---

## Why Quant Micro-Fund?

Most retail trading bots fail because they deploy overfit "black-box" backtests, ignore bid-ask spread friction, and leave the owner guessing during the first market storm. Quant Micro-Fund solves both the **profit** and **comprehension** problems together:

- **Zero Black Boxes (Learn While You Run)**: Every metric, chart, and technical term in the Cockpit includes plain-English tooltips, `?` walkthrough guides, and step-by-step worked math tailored for long-term investors entering systematic trading.
- **Institutional Separation of Duties (`SOULs`)**: Operated by seven specialized AI desk positions—the researcher proposing signals never audits its own risk, and the Risk Sentinel holds unilateral veto power.
- **Tested Math Over Chart Folklore**: Built on [`51bodila/quant-trading-math`](https://github.com/51bodila/quant-trading-math) (`qtmath`), enforcing 50 unit-tested formulas across statistical significance, factor alpha, position sizing, and execution slippage.
- **5-Gate Capital Protection**: Every bot must clear written hypotheses, out-of-sample walk-forward tests, adversarial risk audits, and weeks of automatic paper simulation on live market data before live trading can ever be unlocked.

### Fund Positions Agents & Process Flow

```mermaid
flowchart TD
    GP(["Human Principal (Portfolio Owner)"])
    CIO["CIO & Chief of Staff"]
    SYS["Systems Architect (Platform, Data & Cockpit)"]
    RES["Alpha Researcher (Signals & Walk-Forward)"]
    RSK{"Risk Sentinel (Red-Team Veto Gate)"}
    EXE["Execution Trader (Slippage & Paper/Live Routing)"]
    ANA["Performance Analyst (Attribution & Retrospectives)"]
    EDU["Quant Educator (Plain-English Math & Co-Sign)"]

    GP -->|"Mandate & Risk Limits"| CIO
    CIO -->|"Gate 0: Hypothesis RFC"| RES
    SYS -.->|"Deterministic Engine & Feeds"| RES
    SYS -.->|"Safety Guards & Broker Adapter"| EXE
    RES -->|"Gate 1: Out-of-Sample Backtest"| RSK
    RSK -.->|"VETO: Reject Noise, Beta or Leaks"| RES
    RSK -->|"Gate 2: Risk & Sizing Approved"| EXE
    EXE -->|"Gate 3: Multi-Week Live-Data Paper Soak"| ANA
    ANA -.->|"Retrospectives & Drift Alerts"| CIO
    ANA -->|"Soak Passed"| EDU
    EDU -->|"Comprehension Briefing & Co-Sign"| GP
    GP ==>|"Gate 4: Unlock Graduated Live Capital"| EXE
```

---

## Quickstart

### 1. Install

Requires **Python 3.10+**.

```powershell
python -m venv .venv

# Windows (PowerShell)
.\.venv\Scripts\Activate.ps1
# macOS / Linux
# source .venv/bin/activate

pip install -e ".[dev]"
```

### 2. Configure

Copy `.env.example` to `.env` (git-ignored) and set your fund name and free [Alpaca](https://alpaca.markets/) Paper API keys for US Equities & ETFs *(optional—the platform also works offline out of the box)*:

```powershell
Copy-Item .env.example .env
```

```ini
FUND_NAME="My Quant Micro-Fund"
FUND_EXECUTION_MODE=PAPER
FUND_AUTO_TICK_SECONDS=60

ALPACA_PAPER_API_KEY=your_paper_key_here
ALPACA_PAPER_SECRET_KEY=your_paper_secret_here
```

### 3. Run

```powershell
# Sync US ETF market history (use `--source alpaca` once Paper keys are set, or `--source fixture` offline)
fund data sync --source alpaca --timeframe 1d --start 2021-01-01T00:00:00Z

# Run out-of-sample walk-forward backtests + automatic Risk Sentinel audits
fund backtest all --timeframe 1d

# Launch the Web Cockpit & automatic background paper-soak daemon
fund cockpit
```

Open **`http://127.0.0.1:8765`** in your browser. Background paper-simulation ticks run automatically every 60 seconds while the Cockpit is active.

---

## Explore the Fund

- **[Micro-Fund Agent SOULs (`souls/`)](./souls/README.md)** — Meet the 7 desk positions, authorities, and model/effort pairings.
- **[Documentation & Quant Curriculum (`docs/`)](./docs/README.md)** — Governance charter, 5-Gate lifecycle, architecture specs, and the 10-level Quant Math curriculum.

---

## Disclaimer

For educational and personal portfolio research use only—**not financial advice**. Quantitative trading carries significant risk of capital loss. Always run multi-week paper simulations before risking live capital.

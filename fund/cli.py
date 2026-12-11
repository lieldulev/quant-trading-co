"""Deterministic Micro-Fund Command-Line Interface (`fund.cli`).

Implements MF-RFC-0203, Section 2 across all micro-fund lifecycles:
  - `status`      : Desk, data store, Alpaca auth, trial count N, and Gate overview
  - `data sync`   : Sync point-in-time bars from Alpaca or deterministic fixture
  - `backtest`    : Run purged walk-forward backtest + automatic Gate 2 Risk Audit
  - `audit`       : Inspect or re-run `risk-sentinel` Gate 2 checks on a trial
  - `soak step`   : Execute a Gate 3 forward simulation step (`paper_live`/`alpaca_paper`)
  - `retro`       : Generate an RFC 7322 retrospective report
  - `explain`     : Print `quant-educator` worked-arithmetic walkthrough for a trial
  - `flatten-all` : Emergency circuit-breaker flatten
  - `cockpit`     : Launch the local Web Cockpit on `http://127.0.0.1:8765`
"""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import sys
from typing import List, Optional

from .adapters.alpaca import AlpacaAdapter, AlpacaConfig
from .cockpit.server import DESK_SOULS_SUMMARY, run_cockpit_server
from .data import DEFAULT_ETF_UNIVERSE, MarketStore, seed_synthetic_etf_universe
from .ledger import AuditLedger
from .research import EducatorExplainer, SoakRunner, WalkForwardRunner
from .risk import RiskAuditor
from .strategies import create_strategy, list_registered_strategies
from .types import ExecutionMode, GateStage, Timeframe


def _build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="fund",
        description="Quant Micro-Fund Lifecycle CLI (MF-RFC-0203)",
    )
    p.add_argument("--data-dir", default="data/market", help="Market store root directory")
    p.add_argument("--db", default="data/ledger.db", help="Audit ledger SQLite path")

    sub = p.add_subparsers(dest="cmd", required=True)

    # status
    sub.add_parser("status", help="Show micro-fund status, trials N, and strategy gates")

    # data sync
    p_data = sub.add_parser("data", help="Manage point-in-time market data")
    data_sub = p_data.add_subparsers(dest="data_cmd", required=True)
    p_sync = data_sub.add_parser("sync", help="Sync US ETF bars from Alpaca or offline fixture")
    p_sync.add_argument("--source", choices=["fixture", "alpaca"], default="fixture")
    p_sync.add_argument("--timeframe", choices=["1d", "1h", "15m"], default="1d")
    p_sync.add_argument("--symbols", default=",".join(DEFAULT_ETF_UNIVERSE))
    p_sync.add_argument("--start", default="2022-01-01T00:00:00Z")
    p_sync.add_argument("--bars", type=int, default=1008)

    # backtest
    p_bt = sub.add_parser("backtest", help="Run purged walk-forward backtest + Gate 2 audit")
    p_bt.add_argument("strategy", help="Strategy ID (`etf_regime_momentum`, `etf_pairs_reversion`, or `all`)")
    p_bt.add_argument("--timeframe", choices=["1d", "1h", "15m"], default="1d")
    p_bt.add_argument("--capital", type=float, default=100_000.0)
    p_bt.add_argument("--notes", default="")

    # audit
    p_aud = sub.add_parser("audit", help="Run `risk-sentinel` Gate 2 audit on a trial_id")
    p_aud.add_argument("trial_id", type=int)

    # soak
    p_soak = sub.add_parser("soak", help="Gate 3 forward live-data simulation operations")
    soak_sub = p_soak.add_subparsers(dest="soak_cmd", required=True)
    p_step = soak_sub.add_parser("step", help="Execute one forward paper-soak cycle")
    p_step.add_argument("--strategy", default="all")
    p_step.add_argument("--mode", choices=["paper_live", "alpaca_paper"], default="paper_live")
    p_step.add_argument("--timeframe", choices=["1d", "1h", "15m"], default="1d")

    # explain
    p_exp = sub.add_parser("explain", help="`quant-educator` worked-math explanation for a trial")
    p_exp.add_argument("trial_id", type=int)

    # log
    p_log = sub.add_parser("log", help="Print ordered multi-agent decision log (one-liner + reasoning)")
    p_log.add_argument("--agent", default="all", help="Filter by agent seat (or `all`)")
    p_log.add_argument("--limit", type=int, default=50)
    p_log.add_argument("--newest-first", action="store_true", help="Show newest decisions first")

    # retro
    p_ret = sub.add_parser("retro", help="Generate RFC 7322 retrospective report (`performance-analyst`)")
    p_ret.add_argument("--output", default="", help="Optional path under docs/retros/ to write report")

    # flatten-all
    p_flat = sub.add_parser("flatten-all", help="Emergency circuit-breaker flatten")
    p_flat.add_argument("--mode", choices=["paper_live", "alpaca_paper", "alpaca_live"], default="paper_live")

    # cockpit
    p_ui = sub.add_parser("cockpit", help="Launch local Web Cockpit & auto-tick daemon")
    p_ui.add_argument("--host", default="0.0.0.0", help="Bind address (default: 0.0.0.0 for LAN access; use 127.0.0.1 for loopback-only)")
    p_ui.add_argument("--port", type=int, default=8765)
    p_ui.add_argument("--tick-seconds", type=int, default=None, help="Auto-tick interval in seconds (default: FUND_AUTO_TICK_SECONDS or 60)")

    return p


def _print_trial_dossier(trial: dict) -> None:
    print(f"\n=== Trial #{trial['trial_id']} · {trial['strategy_id']} ({trial['timeframe']}, {trial['data_source']}) ===")
    print(
        f"  Out-of-Sample Bars : {trial['n_obs']}   | Trades Executed : {trial['n_trades']}\n"
        f"  Net Total Return   : {trial['total_return']:+.2%} (Gross before Level 9 friction: {trial['gross_total_return']:+.2%})\n"
        f"  CAGR / Ann Vol     : {trial['cagr']:+.2%} / {trial['annual_vol']:.2%} (Vol-Drag Drift ~ {trial['vol_drag_growth']:+.2%})\n"
        f"  Annualized Sharpe  : {trial['sharpe_annual']:.2f}   | Sharpe t-Stat   : {trial['sharpe_t_stat']:.2f} (bar >= 2.00)\n"
        f"  Luck Hurdle (SR0)  : {trial['expected_max_sr']:.2f}   | Deflated Sharpe : {trial['deflated_sharpe']:.1%}\n"
        f"  Fama-French Alpha  : {trial['alpha_annual']:+.2%}/yr | Beta (MKT/SMB/HML): "
        f"{trial['beta_mkt']:+.2f} / {trial['beta_smb']:+.2f} / {trial['beta_hml']:+.2f}\n"
        f"  Max Drawdown       : {trial['max_drawdown']:.2%}   | Daily VaR_95 / ES_95: "
        f"${trial['var_95_usd']:,.0f} / ${trial['es_95_usd']:,.0f}\n"
        f"  Impl. Shortfall    : ${trial['total_shortfall_usd']:,.2f}"
    )
    audit = trial.get("latest_audit")
    if audit:
        print(f"\n  [risk-sentinel] {audit['summary']}")
        for c in audit["checks"]:
            tag = "PASS" if c["passed"] else "VETO"
            print(f"    [{tag}] {c['name']}: {c['metric_value']} (bar: {c['threshold']})")


def _generate_retro_markdown(ledger: AuditLedger) -> str:
    now_str = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    trials = ledger.list_trials(limit=20)
    fills = ledger.list_fills(limit=50)
    navs = ledger.list_nav(limit=50)
    total_shortfall = sum(float(f["shortfall_usd"]) for f in fills)

    trial_lines = []
    for t in trials[:10]:
        trial_lines.append(
            f"| #{t['trial_id']} | `{t['strategy_id']}` | `{t['timeframe']}` | "
            f"{t['cagr']:+.2%} | {t['sharpe_annual']:.2f} | {t['sharpe_t_stat']:.2f} | "
            f"{t['alpha_annual']:+.2%} | {t['max_drawdown']:.2%} | **{t.get('audit_verdict') or 'N/A'}** |"
        )
    trials_table = "\n".join(trial_lines) if trial_lines else "| — | No trials recorded | — | — | — | — | — | — | — |"

    return f"""```text
Micro-Fund Working Group                             Performance Analyst
Request for Comments: MF-RFC-0401                     Quant Micro-Fund
Category: Informational (Retrospective)                    December 2026
Status: Active
```

# Research & Simulation Soak Retrospective ({now_str})

## Abstract

This retrospective summarizes cumulative research trials ($N = {ledger.get_trial_count()}$), factor-adjusted alpha attribution against the Principal's +10% equity baseline, and Gate 3 paper-simulation implementation shortfall recorded in `data/ledger.db`.

## Status of This Memo

Generated deterministically by `performance-analyst` (`fund retro`) in compliance with `[MF-RFC-0001]`.

## Copyright Notice

Copyright (c) 2026 Quant Micro-Fund Principal. Internal operational retrospective.

## 1. Trial Ledger Summary ($N = {ledger.get_trial_count()}$)

| Trial | Strategy | TF | CAGR | Sharpe | t-Stat | FF Alpha | MaxDD | Gate 2 Verdict |
|:---|:---|:---:|:---:|:---:|:---:|:---:|:---:|:---:|
{trials_table}

## 2. Gate 3 Forward Paper-Soak Telemetry

- **Logged Simulation NAV Snapshots**: `{len(navs)}`
- **Logged Simulated/Paper Fills**: `{len(fills)}`
- **Cumulative Implementation Shortfall**: `\\${total_shortfall:,.2f}`

## 3. Security and Capital Risk Considerations

Live execution remains air-gapped (`FUND_EXECUTION_MODE=PAPER`). Promotion to `GATE_4_LIVE` requires multi-week real-data Alpaca Paper soak completion, `risk-sentinel` exit sign-off, `quant-educator` comprehension co-sign, and explicit Principal authorization `[MF-RFC-0002]`.

## 4. References

### 4.1. Normative References
- **`[MF-RFC-0001]`** CIO Orchestrator, "Documentation Style, Context Budgets, and Agent Handover Standard", [../governance/rfc-0001-doc-and-handover-standard.md](../governance/rfc-0001-doc-and-handover-standard.md), December 2026.
- **`[MF-RFC-0002]`** CIO Orchestrator, "Micro-Fund Charter, Dual Mandate, and Capital Promotion Gates", [../governance/rfc-0002-micro-fund-charter-and-gates.md](../governance/rfc-0002-micro-fund-charter-and-gates.md), December 2026.

## 5. Author's Address

**Performance Analyst (`performance-analyst`)** — [`souls/performance-analyst.md`](../../souls/performance-analyst.md)
"""


def main(argv: Optional[List[str]] = None) -> int:
    parser = _build_parser()
    args = parser.parse_args(argv)

    store = MarketStore(args.data_dir)
    ledger = AuditLedger(args.db)

    if args.cmd == "status":
        alp_paper = AlpacaConfig.from_env(live=False)
        print("=== QUANT MICRO-FUND STATUS ===")
        print(f"  Desk Roster         : {len(DESK_SOULS_SUMMARY)} SOULs active")
        print(f"  Alpaca Paper Keys   : {'CONFIGURED' if alp_paper.is_configured else 'NOT SET (using offline fixture)'}")
        print(f"  Market Store        : {json.dumps(store.inventory())}")
        print(f"  Logged Trials (N)   : {ledger.get_trial_count()}")
        for s in list_registered_strategies():
            g = ledger.ensure_strategy_gate(s["strategy_id"], s["rfc_id"], GateStage.GATE_0_RFC)
            print(f"  Strategy Gate       : {s['strategy_id']:<22} -> {g['gate']}")
        return 0

    if args.cmd == "data" and args.data_cmd == "sync":
        tf = Timeframe(args.timeframe)
        syms = [s.strip().upper() for s in args.symbols.split(",") if s.strip()]
        if args.source == "fixture":
            info = seed_synthetic_etf_universe(store, timeframe=tf, n_bars=args.bars)
            ledger.record_decision(
                agent_seat="systems-architect",
                action_type="DATA_SYNC",
                oneliner=(
                    f"DATA SYNC · synthetic_fixture ({tf.value}) | Generated {info['n_bars']} bars across "
                    f"{len(info['symbols'])} US ETFs ({info['first_timestamp']} -> {info['last_timestamp']})"
                ),
                reasoning=(
                    "Seeded deterministic multi-regime offline market store with bar-completion UTC bounds so "
                    "automated tests and educational labs can execute causally without external network dependencies."
                ),
            )
            print(f"Synced offline multi-regime ETF fixture: {info['n_bars']} {tf.value} bars across {len(info['symbols'])} tickers.")
        else:
            cfg = AlpacaConfig.from_env(live=False)
            adapter = AlpacaAdapter(cfg)
            series_map = adapter.fetch_historical_bars(syms, tf, start_iso=args.start)
            for ser in series_map.values():
                store.write_series(ser)
            sample_ser = next(iter(series_map.values()), None)
            bars_n = sample_ser.size if sample_ser else 0
            last_ts = str(sample_ser.available_at[-1]) if (sample_ser and sample_ser.size) else ""
            ledger.record_decision(
                agent_seat="systems-architect",
                action_type="DATA_SYNC",
                oneliner=(
                    f"DATA SYNC · alpaca_{cfg.data_feed} ({tf.value}) | Stored {len(series_map)} US ETFs, "
                    f"{bars_n} completed bars/symbol through {last_ts}, point-in-time close bounds verified"
                ),
                reasoning=(
                    "Converted Alpaca bar-start timestamps into finalized market-close completion timestamps and "
                    "dropped unfinished candles so strategies cannot peek ahead into incomplete market bars."
                ),
            )
            print(f"Synced {len(series_map)} symbols ({tf.value}) from Alpaca ({cfg.data_feed} feed).")
        return 0

    if args.cmd == "backtest":
        tf = Timeframe(args.timeframe)
        target_ids = (
            [s["strategy_id"] for s in list_registered_strategies()]
            if args.strategy == "all"
            else [args.strategy]
        )
        runner = WalkForwardRunner(store, ledger)
        for sid in target_ids:
            strat = create_strategy(sid, timeframe=tf)
            trial = runner.run(strat, initial_capital=args.capital, notes=args.notes)
            _print_trial_dossier(trial)
        return 0

    if args.cmd == "audit":
        trial = ledger.get_trial(args.trial_id)
        if not trial:
            print(f"Trial #{args.trial_id} not found.", file=sys.stderr)
            return 1
        verdict = RiskAuditor().audit_trial(trial)
        ledger.record_audit_verdict(verdict)
        refreshed = ledger.get_trial(args.trial_id)
        assert refreshed is not None
        _print_trial_dossier(refreshed)
        return 0

    if args.cmd == "soak" and args.soak_cmd == "step":
        tf = Timeframe(args.timeframe)
        mode = ExecutionMode(args.mode)
        alpaca = AlpacaAdapter(AlpacaConfig.from_env(live=False)) if mode is ExecutionMode.ALPACA_PAPER else None
        soak = SoakRunner(store, ledger, alpaca=alpaca)
        target_ids = (
            [s["strategy_id"] for s in list_registered_strategies()]
            if args.strategy == "all"
            else [args.strategy]
        )
        for sid in target_ids:
            snap = soak.step(sid, mode=mode, timeframe=tf)
            print(
                f"[Gate 3 Soak · {snap['mode']}] {sid}: Equity=${snap['equity']:,.2f} | "
                f"Fills={snap['fills_count']} | Shortfall=${snap['shortfall_usd']:.2f} | "
                f"ES_95=${snap['es_95_usd']:,.0f} | {snap['rationale']}"
            )
        return 0

    if args.cmd == "explain":
        trial = ledger.get_trial(args.trial_id)
        if not trial:
            print(f"Trial #{args.trial_id} not found.", file=sys.stderr)
            return 1
        cards = EducatorExplainer.explain_trial(
            trial, total_trials=max(ledger.get_trial_count(), args.trial_id)
        )
        print(f"\n=== QUANT EDUCATOR WALKTHROUGH · Trial #{args.trial_id} ({trial['strategy_id']}) ===")
        for c in cards:
            print(f"\n--- {c['metric']} [{c['rfc']}] ---")
            print(f"Meaning : {c['plain_meaning']}")
            print(c["worked_math"])
            print(f"Bridge  : {c['discretionary_bridge']}")
        return 0

    if args.cmd == "log":
        ledger.backfill_decisions_if_empty(store.inventory())
        decisions = ledger.list_decisions(
            agent_seat=args.agent,
            chronological=not args.newest_first,
            limit=args.limit,
        )
        print(f"=== FUND DECISION LOG ({len(decisions)} entries shown) ===")
        for d in decisions:
            print(f"\n[#{d['decision_id']} · {d['timestamp']} · {d['agent_seat']} · {d['action_type']}]")
            print(f"  {d['oneliner']}")
            print(f"  Why: {d['reasoning']}")
        return 0

    if args.cmd == "retro":
        md = _generate_retro_markdown(ledger)
        ledger.record_decision(
            agent_seat="performance-analyst",
            action_type="RETRO",
            oneliner=(
                f"RETROSPECTIVE GENERATED · Trials N={ledger.get_trial_count()}, "
                f"SoakFills={len(ledger.list_fills(limit=500))}, Output={args.output or 'stdout'}"
            ),
            reasoning=(
                "Compiled normalized percentage and $100,000 index-notional attribution summary across cumulative "
                "walk-forward trials and Gate 3 paper-soak fills to preserve institutional audit memory."
            ),
        )
        if args.output:
            out_p = Path(args.output)
            out_p.parent.mkdir(parents=True, exist_ok=True)
            out_p.write_text(md, encoding="utf-8")
            print(f"Wrote retrospective RFC to {out_p}")
        else:
            print(md)
        return 0

    if args.cmd == "flatten-all":
        mode = ExecutionMode(args.mode)
        if mode in (ExecutionMode.ALPACA_PAPER, ExecutionMode.ALPACA_LIVE):
            cfg = AlpacaConfig.from_env(
                live=(mode is ExecutionMode.ALPACA_LIVE),
                strategy_gate=GateStage.GATE_4_LIVE if mode is ExecutionMode.ALPACA_LIVE else None,
            )
            adapter = AlpacaAdapter(cfg)
            adapter.flatten_all_positions(cancel_orders=True)
            print(f"Issued emergency flatten-all to Alpaca ({mode.value}).")
        else:
            for s in list_registered_strategies():
                navs = ledger.list_nav(mode="paper_live", strategy_id=s["strategy_id"], limit=1)
                eq = float(navs[-1]["equity"]) if navs else 100_000.0
                ledger.record_nav(
                    timestamp=datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
                    mode="paper_live",
                    strategy_id=s["strategy_id"],
                    equity=eq,
                    cash=eq,
                    gross_exposure=0.0,
                    net_exposure=0.0,
                    garch_annual_vol=0.0,
                    var_95_usd=0.0,
                    es_95_usd=0.0,
                    drawdown=0.0,
                    weights={},
                )
            print("Flattened all local paper_live strategy positions to 100% cash.")
        ledger.record_decision(
            agent_seat="execution-trader",
            action_type="FLATTEN_ALL",
            oneliner=f"EMERGENCY FLATTEN-ALL ({mode.value}) | All open orders canceled and strategy positions set to 100% cash",
            reasoning=(
                "Executed operator-triggered emergency circuit-breaker flatten to immediately eliminate market "
                "exposure and return portfolio capital to zero-risk cash."
            ),
        )
        return 0

    if args.cmd == "cockpit":
        run_cockpit_server(store, ledger, host=args.host, port=args.port, tick_seconds=args.tick_seconds)
        return 0

    return 0

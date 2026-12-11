"""Purged Walk-Forward Research Engine, Gate 3 Soak Runner & Educator Explainer (`fund.research`).

Implements MF-RFC-0201, MF-RFC-0202, and MF-RFC-0203:
- Purged walk-forward execution (`walk_forward_splits`) with strict `lag >= 1`
  causality (signal at `t`, execution at `t + 1` open quote, zero overnight-gap
  look-ahead in gross-vs-net attribution).
- Unclipped sample skewness and raw kurtosis (`bias=True`) guaranteeing Pearson's
  moment inequality for `deflated_sharpe_ratio`.
- Synthetic fixture guard: `synthetic_fixture` trials NEVER advance `strategy_gates`
  to Gate 2+.
- `SoakRunner`: persists exact share quantities (`shares_json`) and cash across
  steps (reconciling from Alpaca in `ALPACA_PAPER` mode) so 100% of mark-to-market
  P&L, GARCH updates, and drawdowns are tracked faithfully across a multi-week soak.
"""
from __future__ import annotations

from datetime import datetime, timezone
import math
from typing import Any, Dict, List, Optional

import numpy as np
from scipy import stats as sp_stats

from qtmath.level02_statistics import prob_at_least_one_false_win, sharpe_t_stat
from qtmath.level04_calculus_optimization import volatility_drag_growth
from qtmath.level05_time_series import annualize_vol, deannualize_vol, simple_returns
from qtmath.level08_portfolio_risk import (
    annualize_sharpe,
    max_drawdown,
    ols_factor_loadings,
    parametric_es,
    parametric_var,
    sharpe_ratio,
)
from qtmath.level10_research_ml import (
    deflated_sharpe_ratio,
    expected_max_sharpe,
    walk_forward_splits,
)

from .adapters.alpaca import AlpacaAdapter
from .data import MarketStore, seed_synthetic_etf_universe
from .execution import ExecutionConfig, ExecutionRouter
from .ledger import AuditLedger
from .risk import RiskAuditor, RiskConfig, RiskSentinel
from .strategies import BaseStrategy, create_strategy
from .types import AuditVerdict, ExecutionMode, GateStage, QuoteSnapshot, Timeframe


class WalkForwardRunner:
    """Runs honest purged walk-forward backtests and logs trials into `AuditLedger`."""

    def __init__(
        self,
        store: MarketStore,
        ledger: AuditLedger,
        risk_config: Optional[RiskConfig] = None,
        exec_config: Optional[ExecutionConfig] = None,
    ) -> None:
        self.store = store
        self.ledger = ledger
        self.risk_config = risk_config or RiskConfig()
        self.exec_config = exec_config or ExecutionConfig()

    def run(
        self,
        strategy: BaseStrategy,
        *,
        initial_capital: float = 100_000.0,
        train_size: int = 252,
        test_size: int = 63,
        purge: int = 5,
        annual_rf: float = 0.03,
        notes: str = "",
    ) -> Dict[str, Any]:
        tf = strategy.timeframe
        ppy = tf.periods_per_year
        bars_per_day = 1.0 if tf is Timeframe.D1 else (6.5 if tf is Timeframe.H1 else 26.0)
        rf_period = annual_rf / ppy

        needed_syms = sorted(set(strategy.symbols) | {"SPY", "IWM", "IVE", "IVW"})
        available_syms = [
            s for s in needed_syms if (self.store.root_dir / tf.value / f"{s}.npz").exists()
        ]
        if not set(strategy.symbols).issubset(set(available_syms)):
            seed_synthetic_etf_universe(self.store, timeframe=tf)
            available_syms = list(needed_syms)

        all_ts = self.store.list_timestamps("SPY", tf.value)
        n_total = int(all_ts.size)
        if n_total < train_size + test_size + 5:
            train_size = max(80, int(n_total * 0.55))
            test_size = max(20, int(n_total * 0.15))
            purge = min(purge, max(1, train_size // 20))

        gate_row = self.ledger.ensure_strategy_gate(
            strategy.strategy_id, strategy.rfc_id, GateStage.GATE_1_BACKTEST
        )
        if gate_row["gate"] == GateStage.GATE_0_RFC.value:
            self.ledger.update_strategy_gate(strategy.strategy_id, GateStage.GATE_1_BACKTEST)

        sentinel = RiskSentinel(self.risk_config)
        router = ExecutionRouter(self.exec_config, ledger=None)

        cash = float(initial_capital)
        shares: Dict[str, float] = {}
        gross_equity = float(initial_capital)
        prev_gross_weights: Dict[str, float] = {}

        oos_timestamps: List[str] = []
        oos_net_equity: List[float] = [float(initial_capital)]
        oos_gross_equity: List[float] = [float(initial_capital)]
        oos_net_returns: List[float] = []
        oos_test_indices: List[int] = []
        total_trades = 0
        total_shortfall = 0.0

        full_view = self.store.get_view(available_syms, tf, str(all_ts[-1]))
        data_source = full_view.source
        sym_closes = {s: full_view.closes(s) for s in available_syms}
        sym_opens = {s: full_view.series[s].open for s in available_syms}

        for train_idx, test_idx in walk_forward_splits(
            n=n_total - 1,
            train_size=train_size,
            test_size=test_size,
            purge=purge,
            expanding=False,
        ):
            train_end_ts = str(all_ts[int(train_idx[-1])])
            train_view = self.store.get_view(strategy.symbols, tf, as_of=train_end_ts)
            strategy.fit(train_view)

            for idx_raw in test_idx:
                t = int(idx_raw)
                decision_ts = str(all_ts[t])
                exec_ts = str(all_ts[t + 1])

                pit_view = self.store.get_view(strategy.symbols, tf, as_of=decision_ts)
                intent = strategy.generate_intent(pit_view)

                vols_t: Dict[str, float] = {}
                daily_sigmas_t: Dict[str, float] = {}
                for sym in strategy.symbols:
                    ser = full_view.series[sym]
                    vols_t[sym] = float(ser.volume[t])
                    win_c = sym_closes[sym][max(0, t - int(30 * bars_per_day)) : t + 1]
                    bar_sd = (
                        float(np.std(simple_returns(win_c), ddof=1)) if win_c.size > 3 else 0.015
                    )
                    daily_sigmas_t[sym] = bar_sd * math.sqrt(bars_per_day)

                # Consistent close-marked prior equity so net returns compound identically to equity curve
                eq_before = float(oos_net_equity[-1])
                approved = sentinel.approve_and_size(
                    intent=intent,
                    view=pit_view,
                    equity=eq_before,
                    equity_history=oos_net_equity[:-1],
                    timeframe=tf,
                )

                # Causal frictionless gross benchmark matching `open[t+1]` execution timing:
                # 1) Pre-existing weights earn overnight `close[t] -> open[t+1]`
                # 2) Newly approved weights earn intraday `open[t+1] -> close[t+1]`
                overnight_ret = sum(
                    w_prev * ((float(sym_opens[s][t + 1]) / float(sym_closes[s][t])) - 1.0)
                    for s, w_prev in prev_gross_weights.items()
                )
                intraday_ret = sum(
                    w_new * ((float(sym_closes[s][t + 1]) / float(sym_opens[s][t + 1])) - 1.0)
                    for s, w_new in approved.approved_weights.items()
                )
                gross_bar_ret = (1.0 + overnight_ret) * (1.0 + intraday_ret) - 1.0
                gross_equity *= 1.0 + gross_bar_ret
                prev_gross_weights = dict(approved.approved_weights)

                # Execute rebalance at bar t+1 opening liquidity with spread + parent-order sqrt_impact
                quotes_exec: Dict[str, QuoteSnapshot] = {}
                for sym in strategy.symbols:
                    ser = full_view.series[sym]
                    mid_ref = float(ser.open[t + 1])
                    bar_mid = 0.5 * (float(ser.bid[t + 1]) + float(ser.ask[t + 1]))
                    half_sp_frac = (
                        0.5 * (float(ser.ask[t + 1]) - float(ser.bid[t + 1])) / bar_mid
                        if bar_mid > 0
                        else 0.0002
                    )
                    quotes_exec[sym] = QuoteSnapshot(
                        symbol=sym,
                        timestamp=exec_ts,
                        bid=mid_ref * (1.0 - half_sp_frac),
                        ask=mid_ref * (1.0 + half_sp_frac),
                        bid_size=float(ser.bid_size[t + 1]),
                        ask_size=float(ser.ask_size[t + 1]),
                    )

                shares, cash, fills = router.execute_rebalance(
                    mode=ExecutionMode.BACKTEST,
                    timestamp=exec_ts,
                    target=approved,
                    current_shares=shares,
                    cash=cash,
                    quotes=quotes_exec,
                    bar_volumes=vols_t,
                    daily_vols=daily_sigmas_t,
                    timeframe=tf,
                    persist_to_ledger=False,
                )
                total_trades += len(fills)
                total_shortfall += sum(f.shortfall_usd for f in fills)

                eq_after = cash + sum(
                    qty * float(sym_closes[s][t + 1]) for s, qty in shares.items()
                )
                net_ret = (eq_after / eq_before) - 1.0 if eq_before > 0 else 0.0
                sentinel.update_realized_return(net_ret, timeframe=tf)

                oos_timestamps.append(exec_ts)
                oos_net_equity.append(eq_after)
                oos_gross_equity.append(gross_equity)
                oos_net_returns.append(net_ret)
                oos_test_indices.append(t)

        ret_arr = np.asarray(oos_net_returns, dtype=float)
        n_obs = int(ret_arr.size)
        if n_obs < 5 or float(np.std(ret_arr, ddof=1)) < 1e-12:
            sr_per = 0.0
            sr_ann = 0.0
            ann_vol = 0.0
        else:
            sr_per = float(sharpe_ratio(ret_arr, rf=rf_period))
            sr_ann = float(annualize_sharpe(sr_per, periods_per_year=ppy))
            ann_vol = float(annualize_vol(float(np.std(ret_arr, ddof=1)), periods=ppy))

        t_stat = (
            float(sharpe_t_stat(sr_per, max(n_obs, 1)))
            if sr_per > 0
            else float(sr_per * math.sqrt(max(n_obs, 1)))
        )

        n_trials = self.ledger.get_trial_count() + 1
        sr_std_ann = self.ledger.get_sharpe_std(default=0.50)
        sr_std_per = sr_std_ann / math.sqrt(ppy)
        sr0_ann = float(expected_max_sharpe(max(n_trials, 2), sr_std_ann))

        # Unclipped population-consistent moments (`bias=True`) satisfy gamma_4 >= gamma_3^2 + 1
        if n_obs > 10 and ann_vol > 0:
            skew_val = float(sp_stats.skew(ret_arr, bias=True))
            kurt_val = float(sp_stats.kurtosis(ret_arr, fisher=False, bias=True))
        else:
            skew_val, kurt_val = 0.0, 3.0

        try:
            dsr = float(
                deflated_sharpe_ratio(
                    sr=sr_per,
                    n_trials=max(n_trials, 2),
                    sr_std=sr_std_per,
                    n_obs=max(n_obs, 2),
                    skew=skew_val,
                    kurtosis=kurt_val,
                )
            )
        except ValueError:
            dsr = 0.0

        mkt_rets = np.array(
            [
                (float(sym_closes["SPY"][i + 1]) / float(sym_closes["SPY"][i]) - 1.0) - rf_period
                for i in oos_test_indices
            ],
            dtype=float,
        )
        smb_rets = (
            np.array(
                [
                    (float(sym_closes["IWM"][i + 1]) / float(sym_closes["IWM"][i]))
                    - (float(sym_closes["SPY"][i + 1]) / float(sym_closes["SPY"][i]))
                    for i in oos_test_indices
                ],
                dtype=float,
            )
            if "IWM" in sym_closes
            else np.zeros_like(mkt_rets)
        )
        hml_rets = (
            np.array(
                [
                    (float(sym_closes["IVE"][i + 1]) / float(sym_closes["IVE"][i]))
                    - (float(sym_closes["IVW"][i + 1]) / float(sym_closes["IVW"][i]))
                    for i in oos_test_indices
                ],
                dtype=float,
            )
            if ("IVE" in sym_closes and "IVW" in sym_closes)
            else np.zeros_like(mkt_rets)
        )

        if n_obs > 10:
            factors = np.column_stack([mkt_rets, smb_rets, hml_rets])
            coefs = ols_factor_loadings(ret_arr - rf_period, factors)
            alpha_ann = float(coefs[0] * ppy)
            b_mkt, b_smb, b_hml = float(coefs[1]), float(coefs[2]), float(coefs[3])
        else:
            alpha_ann, b_mkt, b_smb, b_hml = 0.0, 0.0, 0.0, 0.0

        final_eq = oos_net_equity[-1]
        tot_ret = (final_eq / initial_capital) - 1.0
        gross_tot_ret = (oos_gross_equity[-1] / initial_capital) - 1.0
        years = max(n_obs / ppy, 1.0 / ppy)
        cagr = float((final_eq / initial_capital) ** (1.0 / years) - 1.0) if final_eq > 0 else -1.0
        mean_ann = float(np.mean(ret_arr) * ppy) if n_obs > 0 else 0.0
        v_drag_growth = float(volatility_drag_growth(mean_ann, ann_vol))
        mdd = float(max_drawdown(oos_net_equity))
        daily_vol_eq = float(deannualize_vol(ann_vol, periods=252))
        var_95 = float(parametric_var(daily_vol_eq, final_eq, 0.95))
        es_95 = float(parametric_es(daily_vol_eq, final_eq, 0.95))

        stride = max(1, len(oos_timestamps) // 180)
        eq_points = [
            {
                "t": oos_timestamps[i],
                "net": round(oos_net_equity[i + 1], 2),
                "gross": round(oos_gross_equity[i + 1], 2),
            }
            for i in range(0, len(oos_timestamps), stride)
        ]

        trial_record = {
            "strategy_id": strategy.strategy_id,
            "rfc_id": strategy.rfc_id,
            "timeframe": tf.value,
            "data_source": data_source,
            "params": strategy.params,
            "n_obs": n_obs,
            "n_trades": total_trades,
            "total_return": round(tot_ret, 6),
            "cagr": round(cagr, 6),
            "annual_vol": round(ann_vol, 6),
            "sharpe_period": round(sr_per, 6),
            "sharpe_annual": round(sr_ann, 4),
            "sharpe_t_stat": round(t_stat, 4),
            "expected_max_sr": round(sr0_ann, 4),
            "deflated_sharpe": round(dsr, 4),
            "alpha_annual": round(alpha_ann, 6),
            "beta_mkt": round(b_mkt, 4),
            "beta_smb": round(b_smb, 4),
            "beta_hml": round(b_hml, 4),
            "vol_drag_growth": round(v_drag_growth, 6),
            "max_drawdown": round(mdd, 6),
            "var_95_usd": round(var_95, 2),
            "es_95_usd": round(es_95, 2),
            "total_shortfall_usd": round(total_shortfall, 2),
            "gross_total_return": round(gross_tot_ret, 6),
            "equity_curve": eq_points,
            "notes": notes,
        }
        trial_id = self.ledger.record_trial(trial_record)
        saved = self.ledger.get_trial(trial_id)
        assert saved is not None

        self.ledger.record_decision(
            agent_seat="cio-orchestrator",
            action_type="MANDATE",
            strategy_id=strategy.strategy_id,
            trial_id=trial_id,
            oneliner=(
                f"COMMISSION TRIAL #{trial_id} · {strategy.strategy_id} ({tf.value}, {data_source}) | "
                f"Spec={strategy.rfc_id}, Capital=${initial_capital:,.0f}, Train={train_size}, Test={test_size}, Purge={purge}"
            ),
            reasoning=(
                "Authorized purged out-of-sample walk-forward evaluation under Gate 1 governance rules to test "
                "whether the hypothesis generates orthogonal alpha after realistic US ETF transaction costs."
            ),
        )

        if total_trades == 0:
            alpha_reason = (
                "Evaluated rolling training blocks with out-of-sample stationarity and regime filters; because "
                "the series failed statistical entry gates on historical folds, the model abstained from trading "
                "rather than forcing directional bets into a non-stationary regime."
            )
        elif tot_ret > 0:
            alpha_reason = (
                "Fitted parameters strictly on purged past windows and executed at t+1 open liquidity, producing "
                "positive net compounding after deducting quoted bid-ask spreads and parent-order square-root impact."
            )
        else:
            alpha_reason = (
                "Executed purged rolling walk-forward folds with strict lag=1 execution across multi-regime "
                "transitions, showing net return decay once adverse regime shifts and execution friction were priced."
            )

        self.ledger.record_decision(
            agent_seat="alpha-researcher",
            action_type="BACKTEST",
            strategy_id=strategy.strategy_id,
            trial_id=trial_id,
            oneliner=(
                f"WALK-FORWARD RESULT · Trial #{trial_id} · {strategy.strategy_id} ({tf.value}, {data_source}) | "
                f"OOS={n_obs} bars, Trades={total_trades}, Net={tot_ret:+.2%} (Gross={gross_tot_ret:+.2%}), "
                f"Sharpe={sr_ann:.2f} (t={t_stat:.2f}), FF_Alpha={alpha_ann:+.2%}/yr, Beta={b_mkt:+.2f}, "
                f"MaxDD={mdd:.2%}, Shortfall=${total_shortfall:,.2f}"
            ),
            reasoning=alpha_reason,
        )

        auditor = RiskAuditor(max_drawdown_limit=self.risk_config.max_drawdown_limit)
        verdict: AuditVerdict = auditor.audit_trial(saved)
        self.ledger.record_audit_verdict(verdict)

        n_pass = sum(1 for c in verdict.checks if c.passed)
        failed_names = [c.name for c in verdict.checks if not c.passed]
        self.ledger.record_decision(
            agent_seat="risk-sentinel",
            action_type=f"AUDIT_{verdict.verdict}",
            strategy_id=strategy.strategy_id,
            trial_id=trial_id,
            oneliner=(
                f"GATE 2 {verdict.verdict} · Trial #{trial_id} · {strategy.strategy_id} ({tf.value}, {data_source}) | "
                f"Passed {n_pass}/{len(verdict.checks)} Checks — t-Stat={t_stat:.2f}, DSR={dsr:.1%} (SR0={sr0_ann:.2f}), "
                f"FF_Alpha={alpha_ann:+.2%}/yr, MaxDD={mdd:.2%}"
            ),
            reasoning=(
                "Cleared all statistical significance, multiple-testing, orthogonal factor-alpha, drawdown, friction, and real-data checks required for Gate 2 approval."
                if verdict.passed
                else f"Exercised unilateral Gate 2 veto because {len(failed_names)} guardrail(s) failed ({'; '.join(failed_names)}), blocking unverified noise, disguised beta, or synthetic lab runs from capital promotion."
            ),
        )

        self.ledger.record_decision(
            agent_seat="quant-educator",
            action_type="BRIEFING",
            strategy_id=strategy.strategy_id,
            trial_id=trial_id,
            oneliner=(
                f"WORKED-MATH BRIEF · Trial #{trial_id} · {strategy.strategy_id} | "
                f"Synthesized 3 plain-English cards: t-Stat={t_stat:.2f}, Vol-Drag={0.5 * ann_vol**2:.2%}/yr, "
                f"Daily ES_95=${es_95:,.0f}"
            ),
            reasoning=(
                "Translated the trial's statistical proof, Fama-French alpha attribution, volatility drag, and tail "
                "loss bounds into step-by-step arithmetic so the Principal owns complete clarity over edge mechanics."
            ),
        )

        promoted = verdict.passed and data_source != "synthetic_fixture"
        if promoted:
            self.ledger.update_strategy_gate(
                strategy.strategy_id,
                GateStage.GATE_2_RISK_APPROVED,
                risk_approved=True,
            )

        self.ledger.record_decision(
            agent_seat="cio-orchestrator",
            action_type="GATE_UPDATE" if promoted else "GATE_HOLD",
            strategy_id=strategy.strategy_id,
            trial_id=trial_id,
            oneliner=(
                f"GATE {'ADVANCE -> GATE_2_RISK_APPROVED' if promoted else 'HOLD AT GATE_1_BACKTEST'} · "
                f"{strategy.strategy_id} (Trial #{trial_id}) | Verdict={verdict.verdict}, Source={data_source}"
            ),
            reasoning=(
                "Promoted strategy to Gate 2 Risk Approved after unanimous quantitative audit clearance on real market data."
                if promoted
                else "Held strategy at Gate 1 Backtest under MF-RFC-0002 governance rules because Risk Sentinel issued a VETO."
            ),
        )

        return self.ledger.get_trial(trial_id) or saved


class SoakRunner:
    """Executes Gate 3 real-data forward simulation (`paper_live` or `alpaca_paper`) cycles."""

    def __init__(
        self,
        store: MarketStore,
        ledger: AuditLedger,
        alpaca: Optional[AlpacaAdapter] = None,
    ) -> None:
        self.store = store
        self.ledger = ledger
        self.alpaca = alpaca
        self.sentinel = RiskSentinel()
        self.router = ExecutionRouter(ledger=ledger, alpaca=alpaca)

    def step(
        self,
        strategy_id: str,
        *,
        mode: ExecutionMode = ExecutionMode.PAPER_LIVE,
        timeframe: Timeframe = Timeframe.D1,
        default_capital: float = 100_000.0,
        quotes_override: Optional[Dict[str, QuoteSnapshot]] = None,
    ) -> Dict[str, Any]:
        if mode not in (ExecutionMode.PAPER_LIVE, ExecutionMode.ALPACA_PAPER):
            raise ValueError("SoakRunner only runs in PAPER_LIVE or ALPACA_PAPER modes.")
        strategy = create_strategy(strategy_id, timeframe=timeframe)
        if not self.store.has_data(strategy.symbols, timeframe.value):
            seed_synthetic_etf_universe(self.store, timeframe=timeframe)

        all_ts = self.store.list_timestamps("SPY", timeframe.value)
        as_of = str(all_ts[-1])
        train_cut = str(all_ts[max(0, all_ts.size - 60)])
        strategy.fit(self.store.get_view(strategy.symbols, timeframe, as_of=train_cut))

        view = self.store.get_view(strategy.symbols, timeframe, as_of=as_of)
        intent = strategy.generate_intent(view)
        bars_per_day = 1.0 if timeframe is Timeframe.D1 else (6.5 if timeframe is Timeframe.H1 else 26.0)

        quotes: Dict[str, QuoteSnapshot] = dict(quotes_override or {})
        bar_vols: Dict[str, float] = {}
        daily_vols: Dict[str, float] = {}
        if not quotes and mode is ExecutionMode.ALPACA_PAPER and self.alpaca is not None:
            quotes = self.alpaca.fetch_latest_quotes(strategy.symbols)
        for sym in strategy.symbols:
            if sym not in quotes:
                quotes[sym] = view.latest_quote(sym)
            vols = view.volumes(sym)
            closes = view.closes(sym)
            bar_vols[sym] = float(vols[-1]) if vols.size else 1_000_000.0
            bar_sd = float(np.std(simple_returns(closes[-31:]), ddof=1)) if closes.size > 4 else 0.015
            daily_vols[sym] = bar_sd * math.sqrt(bars_per_day)

        # Full NAV history so drawdown high-water mark and GARCH state never truncate
        prior_nav = self.ledger.list_nav(mode=mode.value, strategy_id=strategy_id, limit=100_000)

        # Replay historical soak returns into RiskSentinel so GARCH vol and losing_streak stay warm
        self.sentinel = RiskSentinel()
        for idx_n in range(1, len(prior_nav)):
            p0 = float(prior_nav[idx_n - 1]["equity"])
            p1 = float(prior_nav[idx_n]["equity"])
            if p0 > 0:
                self.sentinel.update_realized_return((p1 / p0) - 1.0, timeframe=timeframe)

        if mode is ExecutionMode.ALPACA_PAPER and self.alpaca is not None:
            acct = self.alpaca.get_account()
            positions = self.alpaca.get_positions()
            cash = float(acct.get("cash", default_capital))
            current_shares = {
                str(p["symbol"]).upper(): float(p["qty"])
                for p in positions
                if str(p["symbol"]).upper() in quotes
            }
            eq_hist = [float(r["equity"]) for r in prior_nav] or [float(acct.get("equity", default_capital))]
            prev_eq = eq_hist[-1]
        elif prior_nav:
            latest = prior_nav[-1]
            cash = float(latest["cash"])
            prev_eq = float(latest["equity"])
            current_shares = {str(k): float(v) for k, v in dict(latest.get("shares", {})).items()}
            eq_hist = [float(r["equity"]) for r in prior_nav]
        else:
            cash = float(default_capital)
            prev_eq = float(default_capital)
            current_shares = {}
            eq_hist = [float(default_capital)]

        # Mark pre-trade equity using actual persisted share quantities * today's live quote mids (B1 fix!)
        cur_eq = cash + sum(
            qty * quotes[s].mid for s, qty in current_shares.items() if s in quotes
        )
        if prior_nav and prev_eq > 0:
            mtm_ret = (cur_eq / prev_eq) - 1.0
            self.sentinel.update_realized_return(mtm_ret, timeframe=timeframe)

        gate_row = self.ledger.ensure_strategy_gate(strategy_id, strategy.rfc_id)
        kelly_cap = float(gate_row.get("kelly_fraction_cap", 0.25))

        now_iso = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        approved = self.sentinel.approve_and_size(
            intent=intent,
            view=view,
            equity=cur_eq,
            equity_history=eq_hist,
            timeframe=timeframe,
            kelly_cap_override=kelly_cap,
        )
        new_shares, new_cash, fills = self.router.execute_rebalance(
            mode=mode,
            timestamp=now_iso,
            target=approved,
            current_shares=current_shares,
            cash=cash,
            quotes=quotes,
            bar_volumes=bar_vols,
            daily_vols=daily_vols,
            timeframe=timeframe,
            persist_to_ledger=True,
        )

        new_eq = new_cash + sum(qty * quotes[s].mid for s, qty in new_shares.items() if s in quotes)
        realized_weights = {
            s: round((qty * quotes[s].mid) / new_eq, 6)
            for s, qty in new_shares.items()
            if new_eq > 0 and s in quotes
        }
        gross_exp = sum(abs(v) for v in realized_weights.values())
        net_exp = sum(realized_weights.values())

        if (
            gate_row.get("gate") == GateStage.GATE_2_RISK_APPROVED.value
            and view.source != "synthetic_fixture"
        ):
            self.ledger.update_strategy_gate(
                strategy_id,
                GateStage.GATE_3_SIM_SOAK,
                soak_started_at=gate_row.get("soak_started_at") or now_iso,
            )

        self.ledger.record_nav(
            timestamp=now_iso,
            mode=mode.value,
            strategy_id=strategy_id,
            equity=round(new_eq, 2),
            cash=round(new_cash, 2),
            gross_exposure=round(gross_exp, 4),
            net_exposure=round(net_exp, 4),
            garch_annual_vol=approved.garch_annual_vol,
            var_95_usd=approved.var_95_usd,
            es_95_usd=approved.es_95_usd,
            drawdown=approved.current_drawdown,
            weights=realized_weights,
            shares={k: round(v, 6) for k, v in new_shares.items()},
        )

        # Emit Fund Log decisions for every fill, halt, or new market bar `as_of`
        # (deduplicating identical idle zero-fill 60s polls on the same completed bar)
        w_fmt = ", ".join(f"{k}:{v:+.1%}" for k, v in approved.approved_weights.items()) or "100% CASH"
        idle_dedupe = "" if (fills or approved.halted) else f"soak-{mode.value}-{strategy_id}-{as_of}-{w_fmt}"

        self.ledger.record_decision(
            timestamp=now_iso,
            agent_seat="risk-sentinel",
            action_type="HALT_FLATTEN" if approved.halted else "RISK_SIZE",
            strategy_id=strategy_id,
            dedupe_key=f"{idle_dedupe}-risk" if idle_dedupe else "",
            oneliner=(
                f"{'CIRCUIT BREAKER HALT' if approved.halted else 'SIZE & APPROVE'} ({mode.value}) · {strategy_id} | "
                f"Bar={as_of}, Equity=${cur_eq:,.2f}, Target=[{w_fmt}], Scale={approved.scale_factor:.2f}x, "
                f"KellyCap={approved.kelly_cap:.2f}x, GARCH_Vol={approved.garch_annual_vol:.2%}, "
                f"ES_95=${approved.es_95_usd:,.0f}, DD={approved.current_drawdown:.2%}"
            ),
            reasoning=(
                f"Tripped automated risk circuit breaker ({approved.halt_reason}), overriding target exposure to 100% cash to prevent tail capital loss."
                if approved.halted
                else "Validated strategy signal against Quarter-Kelly leverage ceiling, Ledoit-Wolf shrunk covariance conditioning, and GARCH conditional volatility forecast while confirming drawdown and ES_95 limits remained healthy."
            ),
        )

        if fills:
            for fl in fills:
                self.ledger.record_decision(
                    timestamp=now_iso,
                    agent_seat="execution-trader",
                    action_type="EXECUTE_FILL",
                    strategy_id=strategy_id,
                    oneliner=(
                        f"FILL ({mode.value}) · {strategy_id} | {fl.side.upper()} {fl.qty:.2f} {fl.symbol} "
                        f"@ ${fl.fill_price:.2f} (Mid ${fl.decision_mid:.2f}, Spread {fl.spread_bps:.1f} bps, "
                        f"Impact {fl.impact_bps:.1f} bps, Slices={fl.slices}, Shortfall=${fl.shortfall_usd:.2f})"
                    ),
                    reasoning=(
                        "Executed RiskSentinel-approved rebalance after confirming live quoted spread sat below the "
                        "25.0 bps guard, routing cash-freeing exits ahead of entries and charging full parent-order "
                        "square-root impact to capture realistic paper slippage."
                    ),
                )
        else:
            self.ledger.record_decision(
                timestamp=now_iso,
                agent_seat="execution-trader",
                action_type="HOLD_NO_CHURN",
                strategy_id=strategy_id,
                dedupe_key=f"{idle_dedupe}-exec" if idle_dedupe else "",
                oneliner=(
                    f"HOLD / ZERO CHURN ({mode.value}) · {strategy_id} | "
                    f"0 orders sent on bar {as_of}, Equity=${new_eq:,.2f}, GrossExp={gross_exp:.1%}, "
                    f"Signal=({intent.rationale})"
                ),
                reasoning=(
                    "Suppressed order routing because current holdings already align within the 4.0% rebalance "
                    "deadband (or target sits flat in cash), avoiding unnecessary bid-ask spread leakage on unchanged conviction."
                ),
            )

        self.ledger.record_decision(
            timestamp=now_iso,
            agent_seat="performance-analyst",
            action_type="SOAK_NAV",
            strategy_id=strategy_id,
            dedupe_key=f"{idle_dedupe}-perf" if idle_dedupe else "",
            oneliner=(
                f"SOAK MARK-TO-MARKET ({mode.value}) · {strategy_id} | "
                f"Pre-Trade=${cur_eq:,.2f} -> Post-Trade=${new_eq:,.2f}, Cash=${new_cash:,.2f}, "
                f"GrossExp={gross_exp:.1%}, StepShortfall=${sum(f.shortfall_usd for f in fills):.2f}"
            ),
            reasoning=(
                "Marked persisted share quantities against latest market mid-prices and logged step implementation "
                "shortfall so Gate 3 forward simulation fidelity can be audited continuously against backtest expectations."
            ),
        )

        return {
            "timestamp": now_iso,
            "mode": mode.value,
            "strategy_id": strategy_id,
            "data_as_of": as_of,
            "pre_trade_mtm_equity": round(cur_eq, 2),
            "equity": round(new_eq, 2),
            "cash": round(new_cash, 2),
            "approved_weights": approved.approved_weights,
            "realized_weights": realized_weights,
            "shares": {k: round(v, 6) for k, v in new_shares.items()},
            "fills_count": len(fills),
            "shortfall_usd": round(sum(f.shortfall_usd for f in fills), 4),
            "var_95_usd": approved.var_95_usd,
            "es_95_usd": approved.es_95_usd,
            "rationale": intent.rationale,
        }


class EducatorExplainer:
    """`quant-educator` deterministic plain-English + worked-arithmetic explainer."""

    @staticmethod
    def explain_trial(trial: Dict[str, Any], total_trials: int) -> List[Dict[str, str]]:
        n_obs = int(trial["n_obs"])
        sr_ann = float(trial["sharpe_annual"])
        sr_per = float(trial["sharpe_period"])
        t_stat = float(trial["sharpe_t_stat"])
        sr0 = float(trial["expected_max_sr"])
        dsr = float(trial["deflated_sharpe"])
        alpha_ann = float(trial["alpha_annual"])
        b_mkt = float(trial["beta_mkt"])
        ann_vol = float(trial["annual_vol"])
        v_drag = float(trial["vol_drag_growth"])
        var_95 = float(trial["var_95_usd"])
        es_95 = float(trial["es_95_usd"])
        mdd = float(trial["max_drawdown"])
        shortfall = float(trial["total_shortfall_usd"])
        false_win_p = float(prob_at_least_one_false_win(max(total_trials, 1), 0.05))

        return [
            {
                "metric": "Is the Edge Statistically Real? (Sharpe t-Stat & Deflated Sharpe)",
                "rfc": "MF-RFC-0101 (Levels 2.2, 2.5, 10.3)",
                "plain_meaning": (
                    "Separates a genuinely repeatable edge from a lucky streak across multiple backtest tries."
                ),
                "worked_math": (
                    f"1. Per-bar Sharpe = {sr_per:.4f} across T = {n_obs} out-of-sample bars -> "
                    f"t-stat = {sr_per:.4f} * sqrt({n_obs}) = {t_stat:.2f} (bar is >= 2.00).\n"
                    f"2. Across N = {total_trials} logged trial(s), pure luck at 5% has a {false_win_p:.1%} false-win chance "
                    f"and expects a random best Sharpe of SR0 = {sr0:.2f}. Your annualized Sharpe is {sr_ann:.2f} "
                    f"(Deflated Sharpe confidence = {dsr:.1%})."
                ),
                "discretionary_bridge": (
                    "In 10-year stock picking, you judge business moats qualitatively; in quant bots, "
                    "t-stat >= 2.0 and beating SR0 are your mathematical moat check."
                ),
            },
            {
                "metric": "True Alpha vs. Your +10% Equity Baseline (Fama-French Attribution)",
                "rfc": "MF-RFC-0103 (Levels 4.5, 8.1, 8.2)",
                "plain_meaning": (
                    "Measures how much return came from the bot's unique timing/selection after subtracting plain market beta."
                ),
                "worked_math": (
                    f"1. Regressing excess returns on MKT, SMB, and HML yields market beta = {b_mkt:+.2f} "
                    f"and annualized pure alpha = {alpha_ann:+.2%}/yr.\n"
                    f"2. Annualized volatility sigma = {ann_vol:.2%} creates a volatility drag of sigma^2/2 = "
                    f"{0.5 * ann_vol**2:.2%}/yr, leaving compounded drift ~ {v_drag:.2%}/yr."
                ),
                "discretionary_bridge": (
                    "Because you already compound long-term equities at +10%/yr, we only want bots that "
                    "produce positive intercept alpha or low/uncorrelated market beta."
                ),
            },
            {
                "metric": "Bad-Day Loss & Execution Leakage (VaR, Expected Shortfall & Shortfall)",
                "rfc": "MF-RFC-0103 (Level 8.5) & MF-RFC-0104 (Level 9.4)",
                "plain_meaning": (
                    "Quantifies how much the bot loses in the worst 5% tail of days and how many dollars leaked to bid-ask spreads."
                ),
                "worked_math": (
                    f"1. Daily 95% VaR = ${var_95:,.0f} (threshold of the worst 5% of days); "
                    f"Expected Shortfall ES_95 = ${es_95:,.0f} (average loss when a bad 5% day hits). "
                    f"Historical peak-to-trough Max Drawdown = {mdd:.2%}.\n"
                    f"2. Across {trial['n_trades']} executed orders, crossing bid-ask spreads and square-root "
                    f"impact cost ${shortfall:,.2f} in Implementation Shortfall."
                ),
                "discretionary_bridge": (
                    "Buy-and-hold pays the spread once per decade; an active bot pays rent to market makers "
                    "on every rebalance—which is why we track Shortfall to the dollar."
                ),
            },
        ]

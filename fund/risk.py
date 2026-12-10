"""Risk Sentinel Sizing Middleware and Gate 2 Red-Team Auditor (`fund.risk`).

Implements MF-RFC-0002 (Section 5) and MF-RFC-0202 (Section 4 & Section 6):
- Fail-closed middleware: NaNs, non-PSD covariance, ill-conditioned matrices, or
  unexpected runtime errors default safely to `approved_weights = {}` (`halted=True`).
- Enforces Anti-Martingale invariant (frozen pre-streak baseline), Ledoit-Wolf shrunk
  covariance check, timeframe-scaled GARCH(1,1) conditional volatility, zero-floor
  Half/Quarter-Kelly ceiling, daily 95% VaR/ES calculation, `ES_95` tail-loss
  circuit breaker, and Max Drawdown circuit breaker.
- `RiskAuditor` enforces all Gate 2 mathematical checks PLUS real-data eligibility
  (blocking `synthetic_fixture` runs from Gate 2+ promotion per MF-RFC-0201 Section 5).
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, List, Optional, Sequence

import numpy as np

from qtmath.level03_linear_algebra import (
    condition_number,
    is_positive_semidefinite,
    ledoit_wolf_covariance,
    portfolio_volatility,
)
from qtmath.level05_time_series import (
    annualize_vol,
    deannualize_vol,
    garch_next_variance,
    log_returns,
)
from qtmath.level08_portfolio_risk import (
    kelly_continuous,
    max_drawdown,
    parametric_es,
    parametric_var,
)

from .data import PointInTimeMarketView
from .types import (
    ApprovedTarget,
    AuditCheckResult,
    AuditVerdict,
    RiskVetoError,
    SignalIntent,
    Timeframe,
)


@dataclass
class RiskConfig:
    target_annual_vol: float = 0.14
    max_gross_leverage: float = 1.00
    max_single_weight: float = 0.50
    kelly_fraction_multiplier: float = 0.50   # Half-Kelly hard ceiling (<= 0.50, MF-RFC-0002 Section 5.2)
    assumed_expected_excess: float = 0.08
    max_drawdown_limit: float = 0.12
    es_circuit_breaker_multiple: float = 2.0  # Halt if 1-period loss >= multiple * period ES_95
    max_condition_number: float = 5000.0
    strict_anti_martingale: bool = False


class RiskSentinel:
    """Mandatory fail-closed pre-trade sizing and circuit-breaker middleware."""

    def __init__(self, config: RiskConfig | None = None) -> None:
        self.config = config or RiskConfig()
        if self.config.kelly_fraction_multiplier > 0.50 + 1e-9:
            raise ValueError("kelly_fraction_multiplier MUST NOT exceed 0.50 (Half-Kelly, MF-RFC-0002).")
        self._prev_raw_weights: Dict[str, float] = {}
        self._pre_streak_weights: Dict[str, float] = {}
        self._losing_streak: int = 0
        self._garch_var_by_tf: Dict[str, float] = {}
        self._last_period_es_frac: float = 0.0
        self._halted: bool = False
        self._halt_reason: str = ""

    def _get_garch_var(self, timeframe: Timeframe) -> float:
        key = timeframe.value
        if key not in self._garch_var_by_tf:
            # Scale daily baseline variance (0.01^2 = 1e-4) by 252 / ppy (MF-RFC-0202 Section 6.2)
            self._garch_var_by_tf[key] = 1e-4 * (252.0 / float(timeframe.periods_per_year))
        return self._garch_var_by_tf[key]

    def update_realized_return(
        self,
        period_return: float,
        timeframe: Timeframe = Timeframe.D1,
    ) -> None:
        if not np.isfinite(period_return):
            self._halted = True
            self._halt_reason = "Non-finite realized return observed"
            return

        # ES_95 single-period tail-loss circuit breaker (MF-RFC-0002 Section 5.4)
        if (
            self._last_period_es_frac > 1e-6
            and (-period_return) >= self.config.es_circuit_breaker_multiple * self._last_period_es_frac
        ):
            self._halted = True
            self._halt_reason = (
                f"ES_95 tail circuit breaker tripped (loss {-period_return:.2%} >= "
                f"{self.config.es_circuit_breaker_multiple:.1f}x period ES_95 {self._last_period_es_frac:.2%})"
            )

        if period_return < -1e-6:
            self._losing_streak += 1
        elif period_return > 1e-6:
            self._losing_streak = 0

        ppy = float(timeframe.periods_per_year)
        omega_scaled = 1.5e-6 * (252.0 / ppy)
        prev_var = self._get_garch_var(timeframe)
        self._garch_var_by_tf[timeframe.value] = garch_next_variance(
            omega=omega_scaled,
            alpha=0.09,
            beta=0.89,
            eps_prev=float(period_return),
            var_prev=float(prev_var),
        )

    def _fail_closed_target(
        self,
        intent: SignalIntent,
        reason: str,
        garch_ann_vol: float = 0.0,
        cur_dd: float = 0.0,
    ) -> ApprovedTarget:
        return ApprovedTarget(
            strategy_id=intent.strategy_id,
            as_of=intent.as_of,
            approved_weights={},
            raw_weights=dict(intent.target_weights),
            garch_annual_vol=round(garch_ann_vol, 5),
            kelly_cap=0.0,
            scale_factor=0.0,
            var_95_usd=0.0,
            es_95_usd=0.0,
            current_drawdown=round(cur_dd, 5),
            condition_number=999999.0,
            shrinkage_delta=0.0,
            halted=True,
            halt_reason=reason,
        )

    def approve_and_size(
        self,
        intent: SignalIntent,
        view: PointInTimeMarketView,
        equity: float,
        equity_history: Sequence[float],
        timeframe: Timeframe = Timeframe.D1,
        kelly_cap_override: Optional[float] = None,
    ) -> ApprovedTarget:
        try:
            if not np.isfinite(equity) or equity <= 0:
                return self._fail_closed_target(intent, "Non-positive or non-finite equity")
            for k, v in intent.target_weights.items():
                if not np.isfinite(float(v)):
                    return self._fail_closed_target(intent, f"Non-finite target weight for {k}")

            ppy = timeframe.periods_per_year
            garch_period_vol = float(np.sqrt(max(self._get_garch_var(timeframe), 1e-12)))
            garch_ann_vol = float(annualize_vol(garch_period_vol, periods=ppy))
            daily_equiv_vol = float(deannualize_vol(garch_ann_vol, periods=252))

            hist_list = [float(x) for x in equity_history if np.isfinite(float(x)) and float(x) > 0]
            eq_arr = np.asarray(hist_list + [float(equity)], dtype=float)
            cur_dd = float(max_drawdown(eq_arr))

            # 1. Drawdown & Persistent Halt Circuit Breaker
            if self._halted or cur_dd >= self.config.max_drawdown_limit:
                self._halted = True
                self._halt_reason = (
                    self._halt_reason
                    or f"Max drawdown circuit breaker tripped ({cur_dd:.2%} >= {self.config.max_drawdown_limit:.2%})"
                )
                return self._fail_closed_target(intent, self._halt_reason, garch_ann_vol, cur_dd)

            raw_w = {k: float(v) for k, v in intent.target_weights.items() if abs(float(v)) > 1e-6}

            # 2. Anti-Martingale / No-Averaging-Down Invariant (MF-RFC-0002 Section 5.1)
            # Freeze `_pre_streak_weights` across the entire losing streak (`_losing_streak > 0`)
            # so gradual multi-bar ramps cannot evade the baseline cap.
            if self._losing_streak == 0:
                if raw_w:
                    self._pre_streak_weights = dict(raw_w)
            elif self._losing_streak >= 3:
                baseline_map = self._pre_streak_weights or self._prev_raw_weights
                for sym, w_val in list(raw_w.items()):
                    base_w = float(baseline_map.get(sym, 0.0))
                    if abs(base_w) > 0.05 and (base_w * w_val > 0):
                        if self.config.strict_anti_martingale and abs(w_val) >= abs(base_w) * 1.50:
                            raise RiskVetoError(
                                f"Anti-Martingale violation on {sym}: weight increased from pre-streak "
                                f"{base_w:+.2f} to {w_val:+.2f} during a {self._losing_streak}-period losing streak."
                            )
                        if abs(w_val) > abs(base_w):
                            raw_w[sym] = base_w
            self._prev_raw_weights = dict(raw_w)

            # 3. Zero-floor Half/Quarter-Kelly Cap (MF-RFC-0002 Section 5.2)
            kelly_mult = min(
                self.config.kelly_fraction_multiplier,
                float(kelly_cap_override) if kelly_cap_override is not None else self.config.kelly_fraction_multiplier,
            )
            full_kelly_lev = kelly_continuous(
                mu=self.config.assumed_expected_excess,
                rf=0.0,
                sigma=max(garch_ann_vol, 0.08),
            )
            half_kelly_cap = float(
                np.clip(kelly_mult * full_kelly_lev, 0.0, self.config.max_gross_leverage)
            )

            if not raw_w or half_kelly_cap <= 1e-6:
                self._last_period_es_frac = 0.0
                return ApprovedTarget(
                    strategy_id=intent.strategy_id,
                    as_of=intent.as_of,
                    approved_weights={},
                    raw_weights=raw_w,
                    garch_annual_vol=round(garch_ann_vol, 5),
                    kelly_cap=round(half_kelly_cap, 4),
                    scale_factor=0.0 if raw_w else 1.0,
                    var_95_usd=0.0,
                    es_95_usd=0.0,
                    current_drawdown=round(cur_dd, 5),
                    condition_number=1.0,
                    shrinkage_delta=0.0,
                )

            # 4. Single-position cap
            capped_w = {
                sym: float(np.clip(w, -self.config.max_single_weight, self.config.max_single_weight))
                for sym, w in raw_w.items()
            }

            # 5. Ledoit-Wolf Covariance, PSD & Conditioning Check (MF-RFC-0103 Section 2.3)
            active_syms = sorted(capped_w.keys())
            w_vec = np.array([capped_w[s] for s in active_syms], dtype=float)
            cond_num = 1.0
            shrink_delta = 0.0
            est_ann_port_vol = garch_ann_vol * float(np.sum(np.abs(w_vec)))

            ret_cols: List[np.ndarray] = []
            min_len = 999999
            for sym in active_syms:
                closes = view.closes(sym)
                if closes.size >= 32:
                    r = log_returns(closes[-61:])
                    ret_cols.append(r)
                    min_len = min(min_len, r.size)
            if len(ret_cols) == len(active_syms) and min_len >= 20:
                mat = np.column_stack([r[-min_len:] for r in ret_cols])
                if len(active_syms) > 1:
                    shrunk_cov, shrink_delta = ledoit_wolf_covariance(mat)
                    if not is_positive_semidefinite(shrunk_cov):
                        return self._fail_closed_target(
                            intent, "Covariance failed PSD check", garch_ann_vol, cur_dd
                        )
                    cond_num = float(condition_number(shrunk_cov))
                    if not np.isfinite(cond_num) or cond_num > self.config.max_condition_number:
                        return self._fail_closed_target(
                            intent,
                            f"Covariance ill-conditioned (kappa={cond_num:.1f} > {self.config.max_condition_number:.1f})",
                            garch_ann_vol,
                            cur_dd,
                        )
                    per_vol = float(portfolio_volatility(w_vec, shrunk_cov))
                else:
                    per_vol = abs(float(w_vec[0])) * float(np.std(mat[:, 0], ddof=1))
                est_ann_port_vol = max(
                    float(annualize_vol(per_vol, periods=ppy)),
                    0.5 * garch_ann_vol * float(np.sum(np.abs(w_vec))),
                )

            eff_vol = max(est_ann_port_vol, 0.05)
            gross_after_single = float(np.sum(np.abs(w_vec)))
            scale_gross = min(1.0, half_kelly_cap / gross_after_single) if gross_after_single > 0 else 1.0
            scale_vol = min(1.0, self.config.target_annual_vol / eff_vol) if eff_vol > 0 else 1.0
            scale = float(min(scale_gross, scale_vol))

            approved_w = {
                sym: round(w * scale, 6) for sym, w in capped_w.items() if abs(w * scale) > 1e-5
            }
            approved_gross = float(sum(abs(v) for v in approved_w.values()))
            final_ann_vol = est_ann_port_vol * scale
            final_daily_vol = max(
                float(deannualize_vol(final_ann_vol, periods=252)),
                daily_equiv_vol * approved_gross * 0.5,
            )
            final_period_vol = max(
                float(deannualize_vol(final_ann_vol, periods=ppy)),
                garch_period_vol * approved_gross * 0.5,
            )

            var_95 = float(parametric_var(final_daily_vol, equity, confidence=0.95))
            es_95 = float(parametric_es(final_daily_vol, equity, confidence=0.95))
            self._last_period_es_frac = (
                float(parametric_es(final_period_vol, 1.0, confidence=0.95))
                if approved_gross > 0
                else 0.0
            )

            return ApprovedTarget(
                strategy_id=intent.strategy_id,
                as_of=intent.as_of,
                approved_weights=approved_w,
                raw_weights=raw_w,
                garch_annual_vol=round(garch_ann_vol, 5),
                kelly_cap=round(half_kelly_cap, 4),
                scale_factor=round(scale, 4),
                var_95_usd=round(var_95, 2),
                es_95_usd=round(es_95, 2),
                current_drawdown=round(cur_dd, 5),
                condition_number=round(cond_num, 2),
                shrinkage_delta=round(float(shrink_delta), 4),
            )
        except RiskVetoError:
            raise
        except Exception as exc:  # Fail-closed safety net (MF-RFC-0202 Section 6.1)
            return self._fail_closed_target(intent, f"RiskSentinel fail-closed error: {exc}")


class RiskAuditor:
    """Programmatic `risk-sentinel` Gate 2 Red-Team Auditor (MF-RFC-0002, MF-RFC-0202)."""

    def __init__(
        self,
        min_t_stat: float = 2.0,
        min_deflated_sharpe_prob: float = 0.65,
        max_drawdown_limit: float = 0.12,
    ) -> None:
        self.min_t_stat = min_t_stat
        self.min_deflated_sharpe_prob = min_deflated_sharpe_prob
        self.max_drawdown_limit = max_drawdown_limit

    def audit_trial(self, trial: Dict[str, Any]) -> AuditVerdict:
        checks: List[AuditCheckResult] = []
        sid = str(trial["strategy_id"])

        # Check 1: Statistical significance (Sharpe t-stat >= 2.0)
        t_stat = float(trial["sharpe_t_stat"])
        c1_pass = t_stat >= self.min_t_stat
        checks.append(
            AuditCheckResult(
                name="Sharpe t-Statistic (Level 2.2)",
                passed=c1_pass,
                metric_value=f"{t_stat:.2f}",
                threshold=f">= {self.min_t_stat:.2f}",
                detail=(
                    "Signal-to-noise clears single-test significance bar."
                    if c1_pass
                    else "Insufficient signal-to-noise (`sharpe_t_stat < 2.0`); indistinguishable from random drift."
                ),
            )
        )

        # Check 2: Strict Multiple-testing Deflated Sharpe (Level 10.3 — no OR bypass)
        sr_ann = float(trial["sharpe_annual"])
        sr0 = float(trial["expected_max_sr"])
        dsr = float(trial["deflated_sharpe"])
        c2_pass = dsr >= self.min_deflated_sharpe_prob
        checks.append(
            AuditCheckResult(
                name="Deflated Sharpe vs. Trial Count N (Level 10.3)",
                passed=c2_pass,
                metric_value=f"SR={sr_ann:.2f}, SR0={sr0:.2f}, DSR={dsr:.1%}",
                threshold=f"DSR >= {self.min_deflated_sharpe_prob:.0%}",
                detail=(
                    "Outperforms expected luckiest-of-N random trials adjusting for sample length, skew & kurtosis."
                    if c2_pass
                    else "Fails multiple-testing Deflated Sharpe probability hurdle against cumulative trials N."
                ),
            )
        )

        # Check 3: Factor Attribution & Strategy-Specific Beta Cap (Level 8.1-8.2, MF-RFC-0301)
        alpha_ann = float(trial["alpha_annual"])
        beta_mkt = float(trial["beta_mkt"])
        is_market_neutral = "pairs" in sid or "neutral" in sid
        beta_cap = 0.20 if is_market_neutral else 0.85
        c3_pass = (alpha_ann > 0.005) and (abs(beta_mkt) <= beta_cap)
        checks.append(
            AuditCheckResult(
                name="Fama-French Orthogonal Alpha & Beta Cap (Level 8.2)",
                passed=c3_pass,
                metric_value=f"alpha={alpha_ann:+.2%}/yr, beta_MKT={beta_mkt:+.2f}",
                threshold=f"alpha > +0.50%/yr and |beta_MKT| <= {beta_cap:.2f}",
                detail=(
                    "Delivers genuine factor-adjusted alpha within chartered market-beta envelope."
                    if c3_pass
                    else "Fails orthogonal alpha hurdle or exceeds chartered market-beta limit."
                ),
            )
        )

        # Check 4: Drawdown & Tail Risk Budget (Level 8.5)
        mdd = float(trial["max_drawdown"])
        c4_pass = mdd <= self.max_drawdown_limit
        checks.append(
            AuditCheckResult(
                name="Max Drawdown Budget (Level 8.5)",
                passed=c4_pass,
                metric_value=f"{mdd:.2%}",
                threshold=f"<= {self.max_drawdown_limit:.2%}",
                detail=(
                    "Peak-to-trough pain within micro-fund bot risk budget."
                    if c4_pass
                    else "Breaches maximum permissible peak-to-trough drawdown."
                ),
            )
        )

        # Check 5: Net Friction Survival (Level 9.1-9.4)
        tot_ret = float(trial["total_return"])
        gross_ret = float(trial["gross_total_return"])
        friction_share = (
            max(0.0, (gross_ret - tot_ret) / gross_ret)
            if gross_ret > 1e-4
            else (1.0 if tot_ret <= 0 else 0.0)
        )
        c5_pass = (tot_ret > 0.0) and (friction_share < 0.55)
        checks.append(
            AuditCheckResult(
                name="Microstructure Friction Survival (Level 9.4)",
                passed=c5_pass,
                metric_value=f"Net={tot_ret:+.2%}, Gross={gross_ret:+.2%}, Leakage={friction_share:.1%}",
                threshold="Net > 0% and Friction Leakage < 55%",
                detail=(
                    "Edge survives bid-ask spread and parent-order square-root market impact."
                    if c5_pass
                    else "Transaction spread and market impact consume too much of gross edge."
                ),
            )
        )

        # Check 6: Real Market Data Eligibility (MF-RFC-0201 Section 5)
        src = str(trial.get("data_source", "unknown"))
        c6_pass = src != "synthetic_fixture"
        checks.append(
            AuditCheckResult(
                name="Real Market Data Source (MF-RFC-0201 Section 5)",
                passed=c6_pass,
                metric_value=src,
                threshold="!= synthetic_fixture (requires synced Alpaca market data)",
                detail=(
                    "Validated on real market feed."
                    if c6_pass
                    else "Synthetic fixture runs are for offline lab/CI testing only and CANNOT promote a bot to Gate 2+."
                ),
            )
        )

        all_passed = all(c.passed for c in checks)
        verdict_label = "PASS" if all_passed else "VETO"
        failed_names = [c.name for c in checks if not c.passed]
        summary = (
            "Gate 2 Risk Audit PASS: all 6 mathematical, friction, and real-data checks cleared."
            if all_passed
            else f"Gate 2 Risk Audit VETO ({len(failed_names)} failed): {', '.join(failed_names)}."
        )
        return AuditVerdict(
            trial_id=int(trial["trial_id"]),
            strategy_id=sid,
            passed=all_passed,
            verdict=verdict_label,
            checks=tuple(checks),
            summary=summary,
        )

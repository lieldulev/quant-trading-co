"""Unified Strategy Contract and Gate 0 Baseline US ETF Strategies (`fund.strategies`).

Implements MF-RFC-0202, Section 2 and MF-RFC-0301:
- `BaseStrategy`: single codepath across walk-forward backtests, Gate 3 live-data
  paper soaks, and Gate 4 Alpaca execution.
- `EtfRegimeMomentumStrategy` (`etf_regime_momentum`): HMM-filtered cross-asset
  ETF trend rotation with crisis defensive shift (`qtmath` Levels 5 & 10).
- `EtfPairsReversionStrategy` (`etf_pairs_reversion`): ADF-gated cointegrated ETF
  spread mean reversion sized by Ornstein-Uhlenbeck half-life (`qtmath` Level 5).
"""
from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any, Dict, List, Tuple

import numpy as np

from qtmath.level03_linear_algebra import ledoit_wolf_covariance, pca_components
from qtmath.level05_time_series import (
    adf_test,
    annualize_vol,
    half_life_from_series,
    hedge_ratio,
    log_returns,
    spread,
)
from qtmath.level10_research_ml import fit_gaussian_hmm, hmm_filter

from .data import PointInTimeMarketView
from .types import SignalIntent, Timeframe


class BaseStrategy(ABC):
    """Pure point-in-time strategy contract (MF-RFC-0202, Section 2)."""

    strategy_id: str = "base"
    rfc_id: str = "MF-RFC-0301"
    name: str = "Base Strategy"
    description: str = ""

    def __init__(
        self,
        timeframe: Timeframe = Timeframe.D1,
        **params: Any,
    ) -> None:
        self.timeframe = timeframe
        self.params: Dict[str, Any] = dict(params)

    @property
    @abstractmethod
    def symbols(self) -> Tuple[str, ...]:
        """Required point-in-time ticker universe."""

    @property
    @abstractmethod
    def warmup_bars(self) -> int:
        """Minimum historical bars required before emitting non-zero signals."""

    def fit(self, train_view: PointInTimeMarketView) -> None:
        """Optional parameter fit executed strictly on purged past training blocks."""

    @abstractmethod
    def generate_intent(self, view: PointInTimeMarketView) -> SignalIntent:
        """Emit target portfolio weights using ONLY `available_at <= view.as_of`."""


class EtfRegimeMomentumStrategy(BaseStrategy):
    """Strategy 1 (MF-RFC-0301, Section 2): HMM Regime-Filtered Cross-Asset ETF Momentum."""

    strategy_id = "etf_regime_momentum"
    rfc_id = "MF-RFC-0301"
    name = "Regime-Filtered Cross-Asset ETF Momentum"
    description = (
        "Rotates into top volatility-adjusted trending liquid US ETFs during filtered "
        "HMM calm regimes and shifts to TLT/cash when stressed regime odds spike."
    )

    def __init__(
        self,
        timeframe: Timeframe = Timeframe.D1,
        lookback: int = 60,
        top_k: int = 3,
        stress_threshold: float = 0.60,
    ) -> None:
        super().__init__(
            timeframe=timeframe,
            lookback=int(lookback),
            top_k=int(top_k),
            stress_threshold=float(stress_threshold),
        )
        self.lookback = int(lookback)
        self.top_k = int(top_k)
        self.stress_threshold = float(stress_threshold)
        self._risk_symbols: Tuple[str, ...] = ("SPY", "QQQ", "XLK", "XLE", "XLF", "GLD")
        self._defensive_symbol: str = "TLT"
        # Default fallback HMM prior before first fit
        self._hmm_P = np.array([[0.90, 0.10], [0.04, 0.96]], dtype=float)
        self._hmm_means = np.array([-0.002, 0.0006], dtype=float)
        self._hmm_stds = np.array([0.022, 0.0085], dtype=float)
        self._calm_state_idx = 1

    @property
    def symbols(self) -> Tuple[str, ...]:
        return self._risk_symbols + (self._defensive_symbol,)

    @property
    def warmup_bars(self) -> int:
        return max(self.lookback + 15, 75)

    def fit(self, train_view: PointInTimeMarketView) -> None:
        spy_closes = train_view.closes("SPY")
        if spy_closes.size < 40:
            return
        spy_rets = log_returns(spy_closes)
        P, means, stds, _ = fit_gaussian_hmm(spy_rets, n_states=2, n_iter=60, seed=7)
        self._hmm_P = P
        self._hmm_means = means
        self._hmm_stds = stds
        # Calm state is the lower-volatility state (tie-broken by higher mean)
        self._calm_state_idx = int(np.argmin(stds))

    def generate_intent(self, view: PointInTimeMarketView) -> SignalIntent:
        spy_closes = view.closes("SPY")
        if spy_closes.size < self.warmup_bars:
            return SignalIntent(
                strategy_id=self.strategy_id,
                as_of=view.as_of,
                target_weights={},
                rationale="Warmup period",
            )

        # Forward-only filtered regime probability (NO Viterbi / future smoothing)
        spy_rets = log_returns(spy_closes[-(self.lookback + 40) :])
        filtered = hmm_filter(spy_rets, self._hmm_P, self._hmm_means, self._hmm_stds)
        p_calm = float(np.clip(filtered[-1, self._calm_state_idx], 0.0, 1.0))
        p_stress = 1.0 - p_calm

        ppy = self.timeframe.periods_per_year
        scores: List[Tuple[str, float, float]] = []
        for sym in self._risk_symbols:
            closes = view.closes(sym)
            if closes.size <= self.lookback:
                continue
            rets = log_returns(closes[-(self.lookback + 1) :])
            ann_vol = float(annualize_vol(float(np.std(rets, ddof=1)), periods=ppy))
            cum_log_ret = float(np.sum(rets))
            if cum_log_ret > 0.0 and ann_vol > 1e-6:
                score = cum_log_ret / ann_vol
                scores.append((sym, score, ann_vol))

        scores.sort(key=lambda item: item[1], reverse=True)
        selected = scores[: self.top_k]

        weights: Dict[str, float] = {}
        if selected and p_calm > 0.15:
            inv_vols = np.array([1.0 / item[2] for item in selected], dtype=float)
            norm_w = inv_vols / float(inv_vols.sum())
            # Scale by active slot ratio (len(selected)/top_k) so empty trend slots stay in cash
            # rather than concentrating 100% of the book into the last surviving asset.
            slot_scale = float(len(selected)) / float(max(self.top_k, 1))
            base_budget = p_calm if p_stress <= self.stress_threshold else (0.35 * p_calm)
            risk_budget = base_budget * slot_scale
            for (sym, _, _), w_i in zip(selected, norm_w):
                weights[sym] = round(float(risk_budget * w_i), 6)

        # Defensive bond allocation when stressed probability exceeds threshold
        tlt_closes = view.closes(self._defensive_symbol)
        if p_stress > self.stress_threshold and tlt_closes.size > 21:
            tlt_short_ret = float(np.sum(log_returns(tlt_closes[-21:])))
            if tlt_short_ret >= -0.015:
                weights[self._defensive_symbol] = round(float(min(0.60, 0.75 * p_stress)), 6)

        rationale = (
            f"p_calm={p_calm:.2f}, p_stress={p_stress:.2f}, "
            f"selected={[s[0] for s in selected]}"
        )
        return SignalIntent(
            strategy_id=self.strategy_id,
            as_of=view.as_of,
            target_weights=weights,
            rationale=rationale,
            diagnostics={
                "p_calm": round(p_calm, 4),
                "p_stress": round(p_stress, 4),
                "leaders": [s[0] for s in selected],
            },
        )


class EtfPairsReversionStrategy(BaseStrategy):
    """Strategy 2 (MF-RFC-0301, Section 3): ADF-Gated Cointegrated ETF Spread Reversion."""

    strategy_id = "etf_pairs_reversion"
    rfc_id = "MF-RFC-0301"
    name = "Cointegrated ETF Pairs Mean Reversion"
    description = (
        "Trades dollar-neutral log-price spread reversion between cointegrated liquid "
        "US ETFs only when out-of-sample training blocks pass ADF and half-life gates."
    )

    def __init__(
        self,
        timeframe: Timeframe = Timeframe.D1,
        pair_a: str = "XLK",
        pair_b: str = "QQQ",
        entry_z: float = 1.75,
        exit_z: float = 0.35,
        stop_z: float = 3.50,
        gross_target: float = 0.80,
    ) -> None:
        super().__init__(
            timeframe=timeframe,
            pair_a=pair_a.upper(),
            pair_b=pair_b.upper(),
            entry_z=float(entry_z),
            exit_z=float(exit_z),
            stop_z=float(stop_z),
            gross_target=float(gross_target),
        )
        self.pair_a = pair_a.upper()
        self.pair_b = pair_b.upper()
        self.entry_z = float(entry_z)
        self.exit_z = float(exit_z)
        self.stop_z = float(stop_z)
        self.gross_target = float(gross_target)

        # Fitted on training folds
        self._beta: float = 1.0
        self._intercept: float = 0.0
        self._half_life: float = 12.0
        self._adf_stat: float = -3.0
        self._cointegrated_active: bool = True
        self._position_dir: int = 0  # +1 long spread (long A, short B), -1 short spread

    @property
    def symbols(self) -> Tuple[str, ...]:
        return (self.pair_a, self.pair_b, "SPY")

    @property
    def warmup_bars(self) -> int:
        return 65

    def fit(self, train_view: PointInTimeMarketView) -> None:
        ca = train_view.closes(self.pair_a)
        cb = train_view.closes(self.pair_b)
        if min(ca.size, cb.size) < 50:
            self._cointegrated_active = False
            return
        la, lb = np.log(ca), np.log(cb)
        beta, intercept = hedge_ratio(la, lb)
        s_train = spread(ca, cb, beta=beta)
        adf = adf_test(s_train, lags=1)
        hl = half_life_from_series(s_train)

        self._beta = float(beta)
        self._intercept = float(intercept)
        self._adf_stat = float(adf["stat"])
        self._half_life = float(hl) if np.isfinite(hl) else 999.0
        # Stationarity gate (MF-RFC-0301, Section 3)
        self._cointegrated_active = (self._adf_stat < -2.57) and (2.0 <= self._half_life <= 45.0)
        if not self._cointegrated_active:
            self._position_dir = 0

    def generate_intent(self, view: PointInTimeMarketView) -> SignalIntent:
        ca = view.closes(self.pair_a)
        cb = view.closes(self.pair_b)
        if min(ca.size, cb.size) < self.warmup_bars:
            return SignalIntent(self.strategy_id, view.as_of, {}, "Warmup period")

        if not self._cointegrated_active:
            self._position_dir = 0
            return SignalIntent(
                strategy_id=self.strategy_id,
                as_of=view.as_of,
                target_weights={},
                rationale=f"Flat: training cointegration gate inactive (ADF={self._adf_stat:.2f}, HL={self._half_life:.1f})",
                diagnostics={"adf_stat": round(self._adf_stat, 3), "half_life": round(self._half_life, 2)},
            )

        win = max(15, min(60, int(round(2.0 * self._half_life))))
        look_len = min(ca.size, cb.size, win + 45)
        full_s = np.log(ca[-look_len:]) - self._beta * np.log(cb[-look_len:]) - self._intercept
        if full_s.size <= win:
            return SignalIntent(self.strategy_id, view.as_of, {}, "Warmup spread window")

        # Pure stateless hysteresis reconstruction over trailing window (guarantees Gate 1 == Gate 3 parity)
        pos_dir = 0
        z = 0.0
        for end_i in range(win, full_s.size):
            hist = full_s[end_i - win : end_i]
            sd = float(np.std(hist, ddof=1))
            if sd <= 1e-9:
                continue
            z = float((full_s[end_i] - float(np.mean(hist))) / sd)
            if abs(z) > self.stop_z:
                pos_dir = 0
            elif pos_dir == -1 and z <= self.exit_z:
                pos_dir = 0
            elif pos_dir == 1 and z >= -self.exit_z:
                pos_dir = 0
            if pos_dir == 0 and abs(z) <= self.stop_z:
                if z > self.entry_z:
                    pos_dir = -1
                elif z < -self.entry_z:
                    pos_dir = 1

        self._position_dir = pos_dir
        if abs(z) > self.stop_z:
            reason = f"Structural stop triggered (|z|={abs(z):.2f} > {self.stop_z})"
        elif pos_dir == -1:
            reason = f"Short spread ({self.pair_a}-{self.pair_b}) at z={z:.2f}"
        elif pos_dir == 1:
            reason = f"Long spread ({self.pair_a}-{self.pair_b}) at z={z:.2f}"
        else:
            reason = f"Flat spread ({self.pair_a}-{self.pair_b}) at z={z:.2f}"

        weights: Dict[str, float] = {}
        if pos_dir != 0:
            raw_a = float(pos_dir)
            raw_b = float(-pos_dir * self._beta)
            gross = abs(raw_a) + abs(raw_b)
            scale = self.gross_target / gross if gross > 0 else 0.0
            weights[self.pair_a] = round(raw_a * scale, 6)
            weights[self.pair_b] = round(raw_b * scale, 6)

        return SignalIntent(
            strategy_id=self.strategy_id,
            as_of=view.as_of,
            target_weights=weights,
            rationale=reason,
            diagnostics={
                "z_score": round(z, 3),
                "adf_stat": round(self._adf_stat, 3),
                "half_life": round(self._half_life, 2),
                "hedge_beta": round(self._beta, 4),
            },
        )


class PcaEigenStatArbStrategy(BaseStrategy):
    """Strategy 3 (MF-RFC-0302): PCA Eigen-Portfolio Statistical Arbitrage."""

    strategy_id = "pca_stat_arb"
    rfc_id = "MF-RFC-0302"
    name = "PCA Eigen-Portfolio Stat-Arb"
    description = (
        "Strips out common macro factors across 10 US sector/style ETFs using Ledoit-Wolf PCA "
        "and trades dollar-neutral mean reversion on stationary orthogonal residuals."
    )

    _BASKET: Tuple[str, ...] = ("XLK", "XLF", "XLE", "XLV", "XLI", "XLP", "XLY", "XLU", "IVE", "IVW")

    def __init__(
        self,
        timeframe: Timeframe = Timeframe.D1,
        n_factors: int = 2,
        entry_z: float = 1.50,
        exit_z: float = 0.35,
        stop_z: float = 3.50,
        lookback: int = 30,
        gross_target: float = 0.80,
    ) -> None:
        super().__init__(
            timeframe=timeframe,
            n_factors=int(n_factors),
            entry_z=float(entry_z),
            exit_z=float(exit_z),
            stop_z=float(stop_z),
            lookback=int(lookback),
            gross_target=float(gross_target),
        )
        self.n_factors = max(1, min(3, int(n_factors)))
        self.entry_z = float(entry_z)
        self.exit_z = float(exit_z)
        self.stop_z = float(stop_z)
        self.lookback = max(15, int(lookback))
        self.gross_target = float(gross_target)

        # Fitted on training walk-forward folds
        self._proj_orth: np.ndarray = np.eye(len(self._BASKET), dtype=float)
        self._mean_ret: np.ndarray = np.zeros(len(self._BASKET), dtype=float)
        self._active_mask: np.ndarray = np.ones(len(self._BASKET), dtype=bool)
        self._explained_share: float = 0.0

    @property
    def symbols(self) -> Tuple[str, ...]:
        return self._BASKET + ("SPY",)

    @property
    def warmup_bars(self) -> int:
        return max(self.lookback + 20, 60)

    def _aligned_returns(self, view: PointInTimeMarketView, max_len: int = 0) -> np.ndarray:
        closes = [view.closes(s) for s in self._BASKET]
        min_n = min(c.size for c in closes)
        if max_len > 0:
            min_n = min(min_n, max_len)
        if min_n < 10:
            return np.empty((0, len(self._BASKET)), dtype=float)
        cols = [log_returns(c[-min_n:]) for c in closes]
        return np.column_stack(cols)

    def fit(self, train_view: PointInTimeMarketView) -> None:
        r_mat = self._aligned_returns(train_view)
        if r_mat.shape[0] < 45:
            self._active_mask = np.zeros(len(self._BASKET), dtype=bool)
            return
        self._mean_ret = np.mean(r_mat, axis=0)
        sigma_hat, _ = ledoit_wolf_covariance(r_mat)
        shares, loadings = pca_components(sigma_hat, k=self.n_factors)
        self._explained_share = float(np.sum(shares))
        self._proj_orth = np.eye(len(self._BASKET), dtype=float) - (loadings @ loadings.T)

        # Project training returns to orthogonal residuals and check stationarity per ETF
        eps = (r_mat - self._mean_ret) @ self._proj_orth
        cum_res = np.cumsum(eps, axis=0)
        mask = np.zeros(len(self._BASKET), dtype=bool)
        for i in range(len(self._BASKET)):
            s = cum_res[:, i]
            if float(np.std(s)) <= 1e-8:
                continue
            try:
                adf = adf_test(s, lags=1)
                hl = half_life_from_series(s)
                if float(adf["stat"]) < -2.35 and np.isfinite(hl) and (2.0 <= float(hl) <= 45.0):
                    mask[i] = True
            except Exception:
                continue
        self._active_mask = mask

    def generate_intent(self, view: PointInTimeMarketView) -> SignalIntent:
        if not np.any(self._active_mask):
            return SignalIntent(
                strategy_id=self.strategy_id,
                as_of=view.as_of,
                target_weights={},
                rationale="Flat: no sector ETF residuals passed training PCA ADF/half-life stationarity gate.",
                diagnostics={"active_etfs": 0, "pca_var_share": round(self._explained_share, 3)},
            )

        r_win = self._aligned_returns(view, max_len=self.lookback + 1)
        if r_win.shape[0] < self.lookback:
            return SignalIntent(self.strategy_id, view.as_of, {}, "Warmup PCA residual window")

        eps = (r_win - self._mean_ret) @ self._proj_orth
        cum_res = np.cumsum(eps, axis=0)

        longs: List[Tuple[str, float]] = []
        shorts: List[Tuple[str, float]] = []
        for i, sym in enumerate(self._BASKET):
            if not self._active_mask[i]:
                continue
            col = cum_res[:, i]
            sd = float(np.std(col, ddof=1))
            if sd <= 1e-8:
                continue
            z = float((col[-1] - float(np.mean(col))) / sd)
            if abs(z) > self.stop_z:
                continue
            if z < -self.entry_z:
                longs.append((sym, min(3.0, abs(z))))
            elif z > self.entry_z:
                shorts.append((sym, min(3.0, abs(z))))

        weights: Dict[str, float] = {}
        half_gross = 0.5 * self.gross_target
        if longs and shorts:
            l_sum = sum(v for _, v in longs)
            s_sum = sum(v for _, v in shorts)
            for sym, v in longs:
                weights[sym] = round(half_gross * (v / l_sum), 6)
            for sym, v in shorts:
                weights[sym] = round(-half_gross * (v / s_sum), 6)
        elif longs:
            l_sum = sum(v for _, v in longs)
            for sym, v in longs:
                weights[sym] = round(half_gross * (v / l_sum), 6)
            weights["SPY"] = round(-half_gross, 6)
        elif shorts:
            s_sum = sum(v for _, v in shorts)
            for sym, v in shorts:
                weights[sym] = round(-half_gross * (v / s_sum), 6)
            weights["SPY"] = round(half_gross, 6)

        rationale = (
            f"PCA Stat-Arb (K={self.n_factors}, var={self._explained_share:.0%}, "
            f"active={int(np.sum(self._active_mask))}/10): "
            f"L={[s for s, _ in longs]} S={[s for s, _ in shorts]}"
        )
        return SignalIntent(
            strategy_id=self.strategy_id,
            as_of=view.as_of,
            target_weights=weights,
            rationale=rationale,
            diagnostics={
                "active_etfs": int(np.sum(self._active_mask)),
                "pca_var_share": round(self._explained_share, 3),
                "n_longs": len(longs),
                "n_shorts": len(shorts),
            },
        )


class CrisisAlphaCtaStrategy(BaseStrategy):
    """Strategy 4 (MF-RFC-0303): Long/Short Multi-Horizon Cross-Asset Crisis-Alpha CTA."""

    strategy_id = "crisis_alpha_cta"
    rfc_id = "MF-RFC-0303"
    name = "Cross-Asset Crisis-Alpha CTA"
    description = (
        "Long/short multi-horizon breakout trend follower across Equities, Treasuries, Gold, "
        "Commodities, and US Dollar sized by inverse volatility for crisis convexity."
    )

    _PILLARS: Tuple[str, ...] = ("SPY", "QQQ", "TLT", "IEF", "GLD", "DBC", "XLE", "UUP")

    def __init__(
        self,
        timeframe: Timeframe = Timeframe.D1,
        fast_win: int = 20,
        med_win: int = 55,
        slow_win: int = 120,
        deadband: float = 0.15,
        gross_target: float = 0.90,
    ) -> None:
        super().__init__(
            timeframe=timeframe,
            fast_win=int(fast_win),
            med_win=int(med_win),
            slow_win=int(slow_win),
            deadband=float(deadband),
            gross_target=float(gross_target),
        )
        self.fast_win = max(10, int(fast_win))
        self.med_win = max(self.fast_win + 5, int(med_win))
        self.slow_win = max(self.med_win + 10, int(slow_win))
        self.deadband = float(deadband)
        self.gross_target = float(gross_target)

    @property
    def symbols(self) -> Tuple[str, ...]:
        return self._PILLARS

    @property
    def warmup_bars(self) -> int:
        return self.slow_win + 10

    def generate_intent(self, view: PointInTimeMarketView) -> SignalIntent:
        ppy = self.timeframe.periods_per_year
        raw_weights: Dict[str, float] = {}
        conv_diag: Dict[str, float] = {}

        for sym in self._PILLARS:
            c = view.closes(sym)
            if c.size < self.slow_win + 2:
                continue
            r = log_returns(c[-25:])
            sd_day = max(float(np.std(r, ddof=1)), 1e-4)
            ann_v = max(float(annualize_vol(sd_day, ppy)), 0.04)

            s_fast = float(np.clip(np.log(c[-1] / c[-1 - self.fast_win]) / (sd_day * np.sqrt(self.fast_win)), -1.0, 1.0))
            s_med = float(np.clip(np.log(c[-1] / c[-1 - self.med_win]) / (sd_day * np.sqrt(self.med_win)), -1.0, 1.0))
            s_slow = float(np.clip(np.log(c[-1] / c[-1 - self.slow_win]) / (sd_day * np.sqrt(self.slow_win)), -1.0, 1.0))
            conv = (s_fast + s_med + s_slow) / 3.0
            conv_diag[sym] = round(conv, 2)
            if abs(conv) >= self.deadband:
                raw_weights[sym] = conv / ann_v

        weights: Dict[str, float] = {}
        gross = sum(abs(v) for v in raw_weights.values())
        if gross > 0:
            # Scale gently by active pillar participation so partial trends don't over-concentrate
            participation = min(1.0, len(raw_weights) / max(len(self._PILLARS) * 0.6, 1.0))
            target_g = self.gross_target * participation
            for sym, v in raw_weights.items():
                weights[sym] = round(target_g * (v / gross), 6)

        longs = [s for s, w in weights.items() if w > 0]
        shorts = [s for s, w in weights.items() if w < 0]
        return SignalIntent(
            strategy_id=self.strategy_id,
            as_of=view.as_of,
            target_weights=weights,
            rationale=f"Crisis-Alpha CTA ({self.fast_win}/{self.med_win}/{self.slow_win}d): Long={longs} Short={shorts}",
            diagnostics={"convictions": conv_diag, "n_long": len(longs), "n_short": len(shorts)},
        )


class RebalanceFlowHarvesterStrategy(BaseStrategy):
    """Strategy 5 (MF-RFC-0304): Institutional Month-End 60/40 & Turn-of-Month Flow Harvester."""

    strategy_id = "rebalance_flow_harvester"
    rfc_id = "MF-RFC-0304"
    name = "Institutional Rebalance Flow Harvester"
    description = (
        "Low-turnover calendar plumbing bot harvesting Turn-of-the-Month payroll inflows and "
        "Month-End 60/40 pension equity/bond drift rebalancing while sitting in cash ~75% of the month."
    )

    def __init__(
        self,
        timeframe: Timeframe = Timeframe.D1,
        drift_threshold: float = 0.025,
        rebal_start_day: int = 18,
        tom_days: int = 3,
    ) -> None:
        super().__init__(
            timeframe=timeframe,
            drift_threshold=float(drift_threshold),
            rebal_start_day=int(rebal_start_day),
            tom_days=int(tom_days),
        )
        self.drift_threshold = float(drift_threshold)
        self.rebal_start_day = max(15, min(21, int(rebal_start_day)))
        self.tom_days = max(1, min(5, int(tom_days)))

    @property
    def symbols(self) -> Tuple[str, ...]:
        return ("SPY", "TLT")

    @property
    def warmup_bars(self) -> int:
        return 30

    def generate_intent(self, view: PointInTimeMarketView) -> SignalIntent:
        spy_ser = view.series["SPY"]
        tlt_ser = view.series["TLT"]
        if min(spy_ser.size, tlt_ser.size) < self.warmup_bars:
            return SignalIntent(self.strategy_id, view.as_of, {}, "Warmup period")

        ts = spy_ser.available_at
        cur_ym = str(ts[-1])[:7]
        # Count trading bars elapsed in the current calendar month strictly causally
        mtd_idx = 0
        m0_pos = ts.size - 1
        for k in range(ts.size - 1, -1, -1):
            if str(ts[k])[:7] == cur_ym:
                mtd_idx += 1
                m0_pos = k
            else:
                break

        spy_c = spy_ser.close
        tlt_c = tlt_ser.close
        spy_r = log_returns(spy_c[-21:])
        spy_ann_vol = float(annualize_vol(float(np.std(spy_r, ddof=1)), self.timeframe.periods_per_year))
        vol_scale = min(1.0, 0.20 / max(spy_ann_vol, 0.08))

        weights: Dict[str, float] = {}
        drift = 0.0
        if 1 <= mtd_idx <= self.tom_days:
            weights["SPY"] = round(0.60 * vol_scale, 6)
            reason = f"Turn-of-Month inflow window (trading day {mtd_idx}/{self.tom_days}, vol_scale={vol_scale:.2f})"
        elif mtd_idx >= self.rebal_start_day:
            # Align tlt month-start safely
            tlt_m0 = max(0, tlt_c.size - (spy_c.size - m0_pos))
            drift = float(np.log(spy_c[-1] / spy_c[m0_pos]) - np.log(tlt_c[-1] / tlt_c[tlt_m0]))
            if drift > self.drift_threshold:
                weights["TLT"] = round(0.55 * vol_scale, 6)
                weights["SPY"] = round(-0.25 * vol_scale, 6)
                reason = f"Month-End 60/40 rebalance: SPY beat TLT by {drift:+.2%} MTD -> Long TLT / Short SPY"
            elif drift < -self.drift_threshold:
                weights["SPY"] = round(0.55 * vol_scale, 6)
                weights["TLT"] = round(-0.25 * vol_scale, 6)
                reason = f"Month-End 60/40 rebalance: TLT beat SPY by {-drift:+.2%} MTD -> Long SPY / Short TLT"
            else:
                reason = f"Month-End window (day {mtd_idx}): MTD drift {drift:+.2%} within ±{self.drift_threshold:.1%} threshold -> Cash"
        else:
            reason = f"Mid-month quiet window (trading day {mtd_idx}) -> 100% Cash"

        return SignalIntent(
            strategy_id=self.strategy_id,
            as_of=view.as_of,
            target_weights=weights,
            rationale=reason,
            diagnostics={"mtd_day": mtd_idx, "mtd_drift": round(drift, 4), "vol_scale": round(vol_scale, 3)},
        )


STRATEGY_REGISTRY: Dict[str, type[BaseStrategy]] = {
    EtfRegimeMomentumStrategy.strategy_id: EtfRegimeMomentumStrategy,
    EtfPairsReversionStrategy.strategy_id: EtfPairsReversionStrategy,
    PcaEigenStatArbStrategy.strategy_id: PcaEigenStatArbStrategy,
    CrisisAlphaCtaStrategy.strategy_id: CrisisAlphaCtaStrategy,
    RebalanceFlowHarvesterStrategy.strategy_id: RebalanceFlowHarvesterStrategy,
}


def create_strategy(
    strategy_id: str,
    timeframe: Timeframe = Timeframe.D1,
    **params: Any,
) -> BaseStrategy:
    if strategy_id not in STRATEGY_REGISTRY:
        valid = ", ".join(sorted(STRATEGY_REGISTRY))
        raise KeyError(f"Unknown strategy_id '{strategy_id}'. Registered strategies: {valid}")
    return STRATEGY_REGISTRY[strategy_id](timeframe=timeframe, **params)


def list_registered_strategies() -> List[Dict[str, str]]:
    return [
        {
            "strategy_id": cls.strategy_id,
            "rfc_id": cls.rfc_id,
            "name": cls.name,
            "description": cls.description,
        }
        for cls in STRATEGY_REGISTRY.values()
    ]

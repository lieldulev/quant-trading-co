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


STRATEGY_REGISTRY: Dict[str, type[BaseStrategy]] = {
    EtfRegimeMomentumStrategy.strategy_id: EtfRegimeMomentumStrategy,
    EtfPairsReversionStrategy.strategy_id: EtfPairsReversionStrategy,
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

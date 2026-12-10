"""Core domain types, enums, and safety exceptions for the Micro-Fund platform.

Normative references: MF-RFC-0002, MF-RFC-0200, MF-RFC-0201, MF-RFC-0202.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Dict, Tuple


class LookAheadViolationError(RuntimeError):
    """Raised when market data is queried without an explicit point-in-time `as_of` bound."""


class LiveAirGapError(PermissionError):
    """Raised when live broker execution is attempted without Gate 4 and env locks."""


class StaleMarketDataError(RuntimeError):
    """Raised when live quotes exceed maximum permissible staleness."""


class RiskVetoError(RuntimeError):
    """Raised when RiskSentinel blocks an unsafe or anti-invariant strategy action."""


class Timeframe(str, Enum):
    D1 = "1d"
    H1 = "1h"
    M15 = "15m"

    @property
    def periods_per_year(self) -> int:
        """US Equity regular-session annualization periods (MF-RFC-0202, Section 6.2)."""
        if self is Timeframe.D1:
            return 252
        if self is Timeframe.H1:
            return 1638   # 252 * 6.5 regular trading hours
        if self is Timeframe.M15:
            return 6552   # 252 * 26 fifteen-minute bars
        raise ValueError(f"Unsupported timeframe: {self}")


class GateStage(str, Enum):
    GATE_0_RFC = "GATE_0_RFC"
    GATE_1_BACKTEST = "GATE_1_BACKTEST"
    GATE_2_RISK_APPROVED = "GATE_2_RISK_APPROVED"
    GATE_3_SIM_SOAK = "GATE_3_SIM_SOAK"
    GATE_4_LIVE = "GATE_4_LIVE"


class ExecutionMode(str, Enum):
    BACKTEST = "backtest"
    PAPER_LIVE = "paper_live"
    ALPACA_PAPER = "alpaca_paper"
    ALPACA_LIVE = "alpaca_live"


@dataclass(frozen=True)
class QuoteSnapshot:
    symbol: str
    timestamp: str
    bid: float
    ask: float
    bid_size: float
    ask_size: float

    @property
    def mid(self) -> float:
        return 0.5 * (self.bid + self.ask)


@dataclass(frozen=True)
class SignalIntent:
    strategy_id: str
    as_of: str
    target_weights: Dict[str, float]
    rationale: str = ""
    diagnostics: Dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class ApprovedTarget:
    strategy_id: str
    as_of: str
    approved_weights: Dict[str, float]
    raw_weights: Dict[str, float]
    garch_annual_vol: float
    kelly_cap: float
    scale_factor: float
    var_95_usd: float
    es_95_usd: float
    current_drawdown: float
    condition_number: float
    shrinkage_delta: float
    halted: bool = False
    halt_reason: str = ""


@dataclass(frozen=True)
class OrderFill:
    order_id: str
    client_order_id: str
    timestamp: str
    mode: str
    strategy_id: str
    symbol: str
    side: str
    qty: float
    decision_mid: float
    fill_price: float
    spread_bps: float
    impact_bps: float
    commission_usd: float
    shortfall_usd: float
    slices: int = 1


@dataclass(frozen=True)
class AuditCheckResult:
    name: str
    passed: bool
    metric_value: str
    threshold: str
    detail: str


@dataclass(frozen=True)
class AuditVerdict:
    trial_id: int
    strategy_id: str
    passed: bool
    verdict: str  # "PASS" or "VETO"
    checks: Tuple[AuditCheckResult, ...]
    summary: str

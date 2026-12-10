"""Microstructure Execution Cost Model & Paper-Live Router (`fund.execution`).

Implements MF-RFC-0104 (Level 9), MF-RFC-0202 (Section 5), and MF-RFC-0301 (Section 5.1):
- Atomic multi-leg spread check (`spread_bps <= max_spread_bps`) so hedged pairs
  never execute one leg naked when spreads blow out.
- Risk-reducing exits & sells execute BEFORE risk-increasing buys & new shorts so
  freed cash is available immediately.
- Full parent-order `sqrt_impact(sigma_daily, order_qty, daily_adv, y)` (zero
  artificial slice-discount bug) + TWAP child slice scheduling metadata.
- Alpaca short-leg safety: checks `shorting_enabled`, splits `long -> short`
  zero-crossing flips into two legs, and rounds short share quantities to integers.
"""
from __future__ import annotations

from dataclasses import dataclass
import math
from typing import Dict, List, Optional, Tuple
import uuid

import numpy as np

from qtmath.level09_microstructure import (
    implementation_shortfall,
    mid_price,
    spread_bps,
    sqrt_impact,
)

from .adapters.alpaca import AlpacaAdapter
from .ledger import AuditLedger
from .types import ApprovedTarget, ExecutionMode, OrderFill, QuoteSnapshot, Timeframe


@dataclass
class ExecutionConfig:
    max_spread_bps: float = 25.0
    min_rebalance_weight_delta: float = 0.04
    impact_y_coeff: float = 0.75
    slice_participation_threshold: float = 0.0025
    commission_per_share: float = 0.0


class ExecutionRouter:
    """Translates RiskSentinel `ApprovedTarget` weights into fills and shortfall records."""

    def __init__(
        self,
        config: ExecutionConfig | None = None,
        ledger: Optional[AuditLedger] = None,
        alpaca: Optional[AlpacaAdapter] = None,
    ) -> None:
        self.config = config or ExecutionConfig()
        self.ledger = ledger
        self.alpaca = alpaca

    def execute_rebalance(
        self,
        *,
        mode: ExecutionMode,
        timestamp: str,
        target: ApprovedTarget,
        current_shares: Dict[str, float],
        cash: float,
        quotes: Dict[str, QuoteSnapshot],
        bar_volumes: Dict[str, float],
        daily_vols: Dict[str, float],
        timeframe: Timeframe = Timeframe.D1,
        persist_to_ledger: bool = True,
    ) -> Tuple[Dict[str, float], float, List[OrderFill]]:
        mids: Dict[str, float] = {
            sym: float(mid_price(q.bid, q.ask)) for sym, q in quotes.items()
        }
        equity = float(cash) + sum(
            qty * mids[sym] for sym, qty in current_shares.items() if sym in mids
        )
        if equity <= 0:
            return dict(current_shares), float(cash), []

        # Detect dollar-neutral multi-leg spread so spread-guards & short checks act atomically
        tgt_vals = list(target.approved_weights.values())
        is_hedged_pair = (
            len(tgt_vals) >= 2
            and any(v < 0 for v in tgt_vals)
            and any(v > 0 for v in tgt_vals)
            and abs(sum(tgt_vals)) <= 0.20
        )

        # Broker shorting eligibility check when opening short positions on Alpaca
        needs_short = any(float(w) < -1e-6 for w in target.approved_weights.values())
        if needs_short and mode in (ExecutionMode.ALPACA_PAPER, ExecutionMode.ALPACA_LIVE):
            if self.alpaca is None:
                raise RuntimeError(f"AlpacaAdapter required for mode {mode.value}")
            acct = self.alpaca.get_account()
            if not bool(acct.get("shorting_enabled", False)):
                return dict(current_shares), float(cash), []

        all_syms = sorted(set(current_shares.keys()) | set(target.approved_weights.keys()))

        # Build planned orders first so we can (a) check atomic pair spread guards and
        # (b) sort risk-reducing / cash-freeing exits & sells BEFORE risk-increasing entries.
        planned: List[Tuple[int, str, float, float, float, float]] = []
        for sym in all_syms:
            if sym not in quotes:
                if is_hedged_pair and sym in target.approved_weights:
                    return dict(current_shares), float(cash), []
                continue
            q = quotes[sym]
            mid = mids[sym]
            cur_qty = float(current_shares.get(sym, 0.0))
            cur_w = (cur_qty * mid) / equity
            tgt_w = float(target.approved_weights.get(sym, 0.0))

            if (
                not target.halted
                and tgt_w != 0.0
                and abs(tgt_w - cur_w) < self.config.min_rebalance_weight_delta
            ):
                continue
            if tgt_w == 0.0 and abs(cur_qty) < 1e-6:
                continue

            sp_bps = float(spread_bps(q.bid, q.ask))
            is_risk_increasing = abs(tgt_w) > abs(cur_w) + 1e-6
            if is_risk_increasing and sp_bps > self.config.max_spread_bps:
                if is_hedged_pair:
                    # Atomic abort: never enter one leg of a hedged pair without the other!
                    return dict(current_shares), float(cash), []
                continue

            tgt_qty = (tgt_w * equity) / mid
            # Whole-share rounding for target short positions so simulation matches Alpaca v2 rules
            if tgt_qty < 0:
                tgt_qty = -float(math.floor(abs(tgt_qty)))

            delta_qty = tgt_qty - cur_qty
            if abs(delta_qty) * mid < 25.0 and tgt_w != 0.0:
                continue

            # Priority 0: exits & sells of long shares (frees cash / lowers risk)
            # Priority 1: covering shorts (reduces risk)
            # Priority 2: risk-increasing buys / new shorts
            if not is_risk_increasing and delta_qty < 0:
                priority = 0
            elif not is_risk_increasing:
                priority = 1
            else:
                priority = 2
            planned.append((priority, sym, cur_qty, tgt_qty, sp_bps, mid))

        planned.sort(key=lambda item: (item[0], item[1]))

        bars_per_day = 1.0 if timeframe is Timeframe.D1 else (6.5 if timeframe is Timeframe.H1 else 26.0)
        new_shares = dict(current_shares)
        new_cash = float(cash)
        fills: List[OrderFill] = []

        for _, sym, cur_qty, tgt_qty, sp_bps, mid in planned:
            q = quotes[sym]
            # Split zero-crossing orders (`long -> short` or `short -> long`) into two clean legs
            legs: List[Tuple[float, bool, bool]] = []  # (signed_delta_qty, is_short_open, is_risk_reducing)
            if cur_qty > 1e-7 and tgt_qty < -1e-7:
                legs.append((-cur_qty, False, True))
                legs.append((tgt_qty, True, False))
            elif cur_qty < -1e-7 and tgt_qty > 1e-7:
                legs.append((-cur_qty, False, True))
                legs.append((tgt_qty, False, False))
            else:
                delta = tgt_qty - cur_qty
                is_short_open = (tgt_qty < 0) and (delta < 0)
                is_reducing = abs(tgt_qty) < abs(cur_qty)
                legs.append((delta, is_short_open, is_reducing))

            for signed_delta, is_short_open, is_reducing in legs:
                order_qty = abs(signed_delta)
                if is_short_open:
                    order_qty = float(math.floor(order_qty))
                if order_qty <= 1e-7:
                    continue
                side = "buy" if signed_delta > 0 else "sell"

                # Scale intraday bar volume to daily-equivalent ADV for square-root impact law (MF-RFC-0104 Section 2.3)
                daily_adv = max(float(bar_volumes.get(sym, 1_000_000.0)) * bars_per_day, 1.0)
                sigma_daily = max(float(daily_vols.get(sym, 0.015)), 0.002)
                participation = order_qty / daily_adv
                n_slices = max(
                    1,
                    min(8, int(np.ceil(participation / self.config.slice_participation_threshold))),
                )

                # Full meta-order parent impact: dP/P = Y * sigma_daily * sqrt(Q_parent / V_daily)
                imp_frac = float(
                    sqrt_impact(
                        sigma=sigma_daily,
                        order_size=order_qty,
                        daily_volume=daily_adv,
                        y=self.config.impact_y_coeff,
                    )
                )
                imp_bps = imp_frac * 1e4

                if side == "buy":
                    fill_px = float(q.ask + mid * imp_frac)
                    trade_cash_delta = -(order_qty * fill_px)
                    applied_signed_qty = order_qty
                else:
                    fill_px = float(max(0.01, q.bid - mid * imp_frac))
                    trade_cash_delta = +(order_qty * fill_px)
                    applied_signed_qty = -order_qty

                comm = float(order_qty * self.config.commission_per_share)
                client_oid = f"mf-{target.strategy_id[:10]}-{uuid.uuid4().hex[:12]}"
                order_id = client_oid

                if mode in (ExecutionMode.ALPACA_PAPER, ExecutionMode.ALPACA_LIVE):
                    if self.alpaca is None:
                        raise RuntimeError(f"AlpacaAdapter required for mode {mode.value}")
                    broker_resp = self.alpaca.submit_order(
                        symbol=sym,
                        side=side,
                        qty=order_qty,
                        reference_price=mid,
                        is_short=is_short_open,
                        is_risk_reducing=is_reducing,
                        client_order_id=client_oid,
                    )
                    order_id = str(broker_resp.get("id") or client_oid)
                    if broker_resp.get("filled_avg_price"):
                        fill_px = float(broker_resp["filled_avg_price"])
                        trade_cash_delta = (
                            -order_qty * fill_px if side == "buy" else order_qty * fill_px
                        )

                slice_qty = order_qty / n_slices
                shortfall = float(
                    implementation_shortfall(
                        side=side,
                        decision_price=mid,
                        fill_prices=[fill_px] * n_slices,
                        fill_quantities=[slice_qty] * n_slices,
                    )
                ) + comm

                updated_qty = float(new_shares.get(sym, 0.0)) + applied_signed_qty
                if abs(updated_qty) < 1e-7:
                    new_shares.pop(sym, None)
                else:
                    new_shares[sym] = updated_qty
                new_cash += trade_cash_delta - comm

                fill_rec = OrderFill(
                    order_id=order_id,
                    client_order_id=client_oid,
                    timestamp=timestamp,
                    mode=mode.value,
                    strategy_id=target.strategy_id,
                    symbol=sym,
                    side=side,
                    qty=round(order_qty, 6),
                    decision_mid=round(mid, 4),
                    fill_price=round(fill_px, 4),
                    spread_bps=round(sp_bps, 3),
                    impact_bps=round(imp_bps, 3),
                    commission_usd=round(comm, 4),
                    shortfall_usd=round(shortfall, 4),
                    slices=n_slices,
                )
                fills.append(fill_rec)
                if persist_to_ledger and self.ledger is not None:
                    self.ledger.record_fill(fill_rec)

        return new_shares, new_cash, fills

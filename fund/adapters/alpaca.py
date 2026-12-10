"""Alpaca US Equities Market Data & Execution Adapter (`fund.adapters.alpaca`).

Implements MF-RFC-0002 (Section 6.2) and MF-RFC-0201 (Section 4.1):
- Standard-library HTTPS REST client for Alpaca v2 Trading & Market Data APIs.
- Constructor-level (`__post_init__`) and `from_env` Live Air-Gap requiring
  `FUND_EXECUTION_MODE == "LIVE"`, `GateStage.GATE_4_LIVE` (verified against
  `AuditLedger` when provided), and separate `ALPACA_LIVE_*` credentials.
- Converts Alpaca `bar_start` (`r["t"]`) into bar-completion `available_at`
  timestamps (`16:00 ET` close for `1d`; `+1h` / `+15m` for intraday) so unfinished
  bars never leak into point-in-time queries.
- Enforces gateway order rate limits, single-order notional caps, whole-share
  formatting on short orders, and stale-quote rejection.
"""
from __future__ import annotations

from collections import deque
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
import json
import math
import os
import time
from typing import Any, Callable, Deque, Dict, List, Optional, Sequence
import urllib.parse
import urllib.request
import uuid
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

import numpy as np

from ..data import SymbolSeries
from ..ledger import AuditLedger
from ..types import (
    GateStage,
    LiveAirGapError,
    QuoteSnapshot,
    StaleMarketDataError,
    Timeframe,
)

PAPER_TRADING_URL = "https://paper-api.alpaca.markets/v2"
LIVE_TRADING_URL = "https://api.alpaca.markets/v2"
MARKET_DATA_URL = "https://data.alpaca.markets/v2/stocks"

_ALPACA_TF_MAP = {
    Timeframe.D1: "1Day",
    Timeframe.H1: "1Hour",
    Timeframe.M15: "15Min",
}


def _ny_tz():
    try:
        return ZoneInfo("America/New_York")
    except ZoneInfoNotFoundError:
        return timezone(timedelta(hours=-5))


def _load_dotenv_if_present(dotenv_path: str = ".env") -> Dict[str, str]:
    values: Dict[str, str] = {}
    if os.path.exists(dotenv_path):
        with open(dotenv_path, "r", encoding="utf-8") as fh:
            for raw_line in fh:
                line = raw_line.strip()
                if not line or line.startswith("#") or "=" not in line:
                    continue
                k, v = line.split("=", 1)
                values[k.strip()] = v.strip().strip('"').strip("'")
    return values


def _parse_iso_utc(ts: str) -> datetime:
    clean = ts.strip()
    if clean.endswith("Z"):
        clean = clean[:-1] + "+00:00"
    dt = datetime.fromisoformat(clean)
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def _bar_completion_utc(bar_start_iso: str, timeframe: Timeframe) -> str:
    """Convert Alpaca v2 `bar_start` timestamp into finalized `available_at` UTC timestamp."""
    start_utc = _parse_iso_utc(bar_start_iso)
    if timeframe is Timeframe.D1:
        ny = start_utc.astimezone(_ny_tz())
        close_ny = ny.replace(hour=16, minute=0, second=0, microsecond=0)
        return close_ny.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    if timeframe is Timeframe.H1:
        return (start_utc + timedelta(hours=1)).strftime("%Y-%m-%dT%H:%M:%SZ")
    if timeframe is Timeframe.M15:
        return (start_utc + timedelta(minutes=15)).strftime("%Y-%m-%dT%H:%M:%SZ")
    raise ValueError(f"Unsupported timeframe: {timeframe}")


@dataclass(frozen=True)
class AlpacaConfig:
    api_key: str
    secret_key: str
    trading_base_url: str = PAPER_TRADING_URL
    data_base_url: str = MARKET_DATA_URL
    data_feed: str = "iex"
    is_live: bool = False
    max_quote_age_seconds: int = 300
    max_orders_per_minute: int = 40
    max_order_notional_usd: float = 50_000.0

    def __post_init__(self) -> None:
        targets_live_url = "api.alpaca.markets" in self.trading_base_url and "paper-api." not in self.trading_base_url
        if self.is_live or targets_live_url:
            if os.environ.get("FUND_EXECUTION_MODE", "").strip().upper() != "LIVE":
                raise LiveAirGapError(
                    "Constructor Air-Gap: Live Alpaca configuration requires environment variable "
                    "FUND_EXECUTION_MODE='LIVE' (MF-RFC-0200, Section 7)."
                )

    @classmethod
    def from_env(
        cls,
        *,
        live: bool = False,
        strategy_id: Optional[str] = None,
        strategy_gate: Optional[GateStage] = None,
        ledger: Optional[AuditLedger] = None,
        dotenv_path: str = ".env",
    ) -> "AlpacaConfig":
        file_env = _load_dotenv_if_present(dotenv_path)

        def _get(key: str, default: str = "") -> str:
            return os.environ.get(key, file_env.get(key, default)).strip()

        exec_mode = os.environ.get("FUND_EXECUTION_MODE", file_env.get("FUND_EXECUTION_MODE", "PAPER")).strip().upper()
        feed = _get("ALPACA_DATA_FEED", "iex").lower() or "iex"

        if live:
            if exec_mode != "LIVE" or os.environ.get("FUND_EXECUTION_MODE", "").strip().upper() != "LIVE":
                raise LiveAirGapError(
                    "Live Alpaca execution blocked: OS environment FUND_EXECUTION_MODE must be explicitly 'LIVE' (MF-RFC-0200, Section 7)."
                )
            resolved_gate = strategy_gate
            if ledger is not None and strategy_id:
                g_row = ledger.get_strategy_gate(strategy_id)
                if not g_row or g_row["gate"] != GateStage.GATE_4_LIVE.value or not g_row["principal_live_approved"]:
                    raise LiveAirGapError(
                        f"Live Alpaca execution blocked by AuditLedger: {strategy_id} is not approved for GATE_4_LIVE."
                    )
                resolved_gate = GateStage.GATE_4_LIVE

            if resolved_gate is not GateStage.GATE_4_LIVE:
                raise LiveAirGapError(
                    f"Live Alpaca execution blocked: strategy gate is {resolved_gate}, requires GATE_4_LIVE (MF-RFC-0002)."
                )
            key = _get("ALPACA_LIVE_API_KEY")
            secret = _get("ALPACA_LIVE_SECRET_KEY")
            if not key or not secret:
                raise LiveAirGapError("Missing ALPACA_LIVE_API_KEY or ALPACA_LIVE_SECRET_KEY.")
            return cls(
                api_key=key,
                secret_key=secret,
                trading_base_url=LIVE_TRADING_URL,
                data_feed=feed,
                is_live=True,
            )

        key = _get("ALPACA_PAPER_API_KEY")
        secret = _get("ALPACA_PAPER_SECRET_KEY")
        return cls(
            api_key=key,
            secret_key=secret,
            trading_base_url=PAPER_TRADING_URL,
            data_feed=feed,
            is_live=False,
        )

    @property
    def is_configured(self) -> bool:
        return bool(self.api_key and self.secret_key)


class AlpacaAdapter:
    """Alpaca v2 US Equities REST adapter with gateway rate & notional guards."""

    def __init__(
        self,
        config: AlpacaConfig,
        transport: Optional[Callable[[str, str, Dict[str, str], Optional[bytes]], Any]] = None,
    ) -> None:
        self.config = config
        self._transport = transport or self._default_http_transport
        self._order_timestamps: Deque[float] = deque()

    def _headers(self) -> Dict[str, str]:
        if not self.config.is_configured:
            raise RuntimeError(
                "Alpaca API credentials are not configured. Populate ALPACA_PAPER_API_KEY and "
                "ALPACA_PAPER_SECRET_KEY in .env (see .env.example)."
            )
        return {
            "APCA-API-KEY-ID": self.config.api_key,
            "APCA-API-SECRET-KEY": self.config.secret_key,
            "Accept": "application/json",
            "Content-Type": "application/json",
        }

    @staticmethod
    def _default_http_transport(
        method: str,
        url: str,
        headers: Dict[str, str],
        body: Optional[bytes] = None,
    ) -> Any:
        req = urllib.request.Request(url=url, data=body, headers=headers, method=method)
        with urllib.request.urlopen(req, timeout=20) as resp:
            raw = resp.read().decode("utf-8")
            return json.loads(raw) if raw else {}

    def _request(
        self,
        method: str,
        base_url: str,
        path: str,
        params: Optional[Dict[str, str]] = None,
        payload: Optional[Dict[str, Any]] = None,
    ) -> Any:
        url = f"{base_url.rstrip('/')}/{path.lstrip('/')}"
        if params:
            url = f"{url}?{urllib.parse.urlencode(params)}"
        body = json.dumps(payload).encode("utf-8") if payload is not None else None
        return self._transport(method, url, self._headers(), body)

    # -------------------------------------------------------- Market Data

    def fetch_historical_bars(
        self,
        symbols: Sequence[str],
        timeframe: Timeframe,
        start_iso: str,
        end_iso: Optional[str] = None,
        now_utc: Optional[datetime] = None,
    ) -> Dict[str, SymbolSeries]:
        """Fetch multi-symbol US equity bars and stamp `available_at` at bar completion."""
        sym_csv = ",".join(s.upper() for s in symbols)
        bars_by_sym: Dict[str, List[Dict[str, Any]]] = {s.upper(): [] for s in symbols}
        page_token: Optional[str] = None

        while True:
            params: Dict[str, str] = {
                "symbols": sym_csv,
                "timeframe": _ALPACA_TF_MAP[timeframe],
                "start": start_iso,
                "adjustment": "all",
                "feed": self.config.data_feed,
                "limit": "10000",
            }
            if end_iso:
                params["end"] = end_iso
            if page_token:
                params["page_token"] = page_token
            resp = self._request("GET", self.config.data_base_url, "/bars", params=params)
            batch = resp.get("bars", {})
            for sym, rows in batch.items():
                bars_by_sym.setdefault(sym.upper(), []).extend(rows)
            page_token = resp.get("next_page_token")
            if not page_token:
                break

        cutoff_iso = (now_utc or datetime.now(timezone.utc)).strftime("%Y-%m-%dT%H:%M:%SZ")
        out: Dict[str, SymbolSeries] = {}
        for sym, rows in bars_by_sym.items():
            # Filter out any still-open bar whose completion time exceeds `now_utc`
            completed_rows = []
            completed_ts = []
            for r in rows:
                end_ts = _bar_completion_utc(r["t"], timeframe)
                if end_ts <= cutoff_iso:
                    completed_rows.append(r)
                    completed_ts.append(end_ts)
            if not completed_rows:
                continue

            ts = np.array(completed_ts, dtype="<U20")
            close = np.array([float(r["c"]) for r in completed_rows], dtype=float)
            bid = close * (1.0 - 0.00015)
            ask = close * (1.0 + 0.00015)
            out[sym] = SymbolSeries(
                symbol=sym,
                timeframe=timeframe.value,
                source=f"alpaca_{self.config.data_feed}",
                survived=True,
                available_at=ts,
                open=np.array([float(r["o"]) for r in completed_rows], dtype=float),
                high=np.array([float(r["h"]) for r in completed_rows], dtype=float),
                low=np.array([float(r["l"]) for r in completed_rows], dtype=float),
                close=close,
                volume=np.array([float(r["v"]) for r in completed_rows], dtype=float),
                bid=bid,
                ask=ask,
                bid_size=np.full(close.shape, 1000.0),
                ask_size=np.full(close.shape, 1000.0),
            )
        return out

    def fetch_latest_quotes(
        self,
        symbols: Sequence[str],
        now_utc: Optional[datetime] = None,
    ) -> Dict[str, QuoteSnapshot]:
        params = {
            "symbols": ",".join(s.upper() for s in symbols),
            "feed": self.config.data_feed,
        }
        resp = self._request("GET", self.config.data_base_url, "/quotes/latest", params=params)
        quotes_raw = resp.get("quotes", {})
        ref_now = now_utc or datetime.now(timezone.utc)
        out: Dict[str, QuoteSnapshot] = {}
        for sym, q in quotes_raw.items():
            q_dt = _parse_iso_utc(q["t"])
            age = (ref_now - q_dt).total_seconds()
            if self.config.max_quote_age_seconds > 0 and age > self.config.max_quote_age_seconds:
                raise StaleMarketDataError(
                    f"Quote for {sym} is stale ({age:.1f}s > {self.config.max_quote_age_seconds}s)."
                )
            bid = float(q["bp"])
            ask = float(q["ap"])
            if bid <= 0 or ask < bid:
                raise ValueError(f"Invalid quote for {sym}: bid={bid}, ask={ask}")
            out[sym.upper()] = QuoteSnapshot(
                symbol=sym.upper(),
                timestamp=q_dt.strftime("%Y-%m-%dT%H:%M:%SZ"),
                bid=bid,
                ask=ask,
                bid_size=float(q.get("bs", 100.0)),
                ask_size=float(q.get("as", 100.0)),
            )
        return out

    # -------------------------------------------------------- Execution

    def _check_order_rate_limit(self) -> None:
        now_mono = time.monotonic()
        while self._order_timestamps and (now_mono - self._order_timestamps[0]) > 60.0:
            self._order_timestamps.popleft()
        if len(self._order_timestamps) >= self.config.max_orders_per_minute:
            raise RuntimeError(
                f"Gateway order rate limit exceeded ({self.config.max_orders_per_minute}/min, MF-RFC-0002 Section 6.2)."
            )
        self._order_timestamps.append(now_mono)

    def get_account(self) -> Dict[str, Any]:
        return self._request("GET", self.config.trading_base_url, "/account")

    def get_positions(self) -> List[Dict[str, Any]]:
        return self._request("GET", self.config.trading_base_url, "/positions")

    def submit_order(
        self,
        *,
        symbol: str,
        side: str,
        qty: float,
        order_type: str = "market",
        time_in_force: str = "day",
        limit_price: Optional[float] = None,
        reference_price: Optional[float] = None,
        is_short: bool = False,
        is_risk_reducing: bool = False,
        client_order_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        if side not in ("buy", "sell"):
            raise ValueError("side must be 'buy' or 'sell'")
        if qty <= 0:
            raise ValueError("qty must be positive")

        # Alpaca v2 requires whole integer share quantities on short orders
        eff_qty = float(math.floor(qty)) if is_short else float(qty)
        if eff_qty <= 0:
            raise ValueError("Short order rounded to 0 whole shares; skipped.")

        px_check = limit_price or reference_price
        if (
            not is_risk_reducing
            and px_check is not None
            and (eff_qty * px_check) > self.config.max_order_notional_usd
        ):
            raise RuntimeError(
                f"Single-order notional ${eff_qty * px_check:,.2f} exceeds gateway cap "
                f"${self.config.max_order_notional_usd:,.2f} (MF-RFC-0002 Section 6.2)."
            )

        self._check_order_rate_limit()
        qty_str = str(int(eff_qty)) if (is_short or eff_qty == math.floor(eff_qty)) else f"{eff_qty:.6f}"
        payload: Dict[str, Any] = {
            "symbol": symbol.upper(),
            "qty": qty_str,
            "side": side,
            "type": order_type,
            "time_in_force": time_in_force,
            "client_order_id": client_order_id or f"mf-{uuid.uuid4().hex[:20]}",
        }
        if limit_price is not None:
            payload["limit_price"] = f"{limit_price:.2f}"
        return self._request("POST", self.config.trading_base_url, "/orders", payload=payload)

    def cancel_all_orders(self) -> Any:
        return self._request("DELETE", self.config.trading_base_url, "/orders")

    def flatten_all_positions(self, cancel_orders: bool = True) -> Any:
        params = {"cancel_orders": "true" if cancel_orders else "false"}
        return self._request("DELETE", self.config.trading_base_url, "/positions", params=params)

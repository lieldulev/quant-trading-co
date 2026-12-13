"""Point-in-Time Market Data Store and Deterministic ETF Fixture Feed (`fund.data`).

Implements MF-RFC-0201, Sections 2 & 5:
- Columnar compressed NumPy (`.npz`) storage partitioned by timeframe and symbol.
- Strict temporal causality: `normalize_utc_timestamp` converts any ISO-8601 `as_of`
  (including timezone offsets or fractional seconds) into canonical UTC before
  comparing `available_at <= canonical_as_of`, raising `LookAheadViolationError`
  when `as_of` is missing, naive, or unparseable.
- Deterministic multi-regime US ETF universe fixture (`source="synthetic_fixture"`)
  with bar-completion `available_at` timestamps across `1d`, `1h`, and `15m`.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
from typing import Dict, Iterable, List, Optional, Sequence

import numpy as np

from .types import LookAheadViolationError, QuoteSnapshot, Timeframe

DEFAULT_ETF_UNIVERSE: tuple[str, ...] = (
    "SPY",
    "QQQ",
    "IWM",
    "XLK",
    "XLE",
    "XLF",
    "TLT",
    "GLD",
    "IVE",
    "IVW",
    "XLV",
    "XLI",
    "XLP",
    "XLY",
    "XLU",
    "IEF",
    "DBC",
    "UUP",
)


def normalize_utc_timestamp(ts: Optional[str]) -> str:
    """Parse an explicit timezone-aware ISO-8601 timestamp into canonical UTC `YYYY-MM-DDTHH:MM:SSZ`."""
    if not ts or not isinstance(ts, str):
        raise LookAheadViolationError(
            "Point-in-time violation: explicit `as_of` UTC timestamp string MUST be provided (MF-RFC-0201)."
        )
    clean = ts.strip()
    if clean.endswith("Z"):
        clean = clean[:-1] + "+00:00"
    try:
        dt = datetime.fromisoformat(clean)
    except ValueError as exc:
        raise LookAheadViolationError(f"Invalid ISO-8601 `as_of` timestamp: {ts!r}") from exc
    if dt.tzinfo is None:
        raise LookAheadViolationError(
            f"Ambiguous naive `as_of` timestamp {ts!r}; timezone offset or 'Z' is REQUIRED."
        )
    return dt.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


@dataclass(frozen=True)
class SymbolSeries:
    symbol: str
    timeframe: str
    source: str
    survived: bool
    available_at: np.ndarray  # dtype '<U20' canonical UTC 'YYYY-MM-DDTHH:MM:SSZ'
    open: np.ndarray
    high: np.ndarray
    low: np.ndarray
    close: np.ndarray
    volume: np.ndarray
    bid: np.ndarray
    ask: np.ndarray
    bid_size: np.ndarray
    ask_size: np.ndarray

    @property
    def size(self) -> int:
        return int(self.close.size)

    def slice_as_of(self, as_of: Optional[str]) -> "SymbolSeries":
        canonical_as_of = normalize_utc_timestamp(as_of)
        mask = self.available_at <= canonical_as_of
        return SymbolSeries(
            symbol=self.symbol,
            timeframe=self.timeframe,
            source=self.source,
            survived=self.survived,
            available_at=self.available_at[mask],
            open=self.open[mask],
            high=self.high[mask],
            low=self.low[mask],
            close=self.close[mask],
            volume=self.volume[mask],
            bid=self.bid[mask],
            ask=self.ask[mask],
            bid_size=self.bid_size[mask],
            ask_size=self.ask_size[mask],
        )


@dataclass(frozen=True)
class PointInTimeMarketView:
    """Immutable market snapshot bounded strictly at canonical UTC `as_of` (MF-RFC-0201)."""

    as_of: str
    timeframe: Timeframe
    source: str
    series: Dict[str, SymbolSeries]

    def closes(self, symbol: str) -> np.ndarray:
        return self.series[symbol].close

    def volumes(self, symbol: str) -> np.ndarray:
        return self.series[symbol].volume

    def latest_quote(self, symbol: str) -> QuoteSnapshot:
        s = self.series[symbol]
        if s.size == 0:
            raise ValueError(f"No bars available for {symbol} as_of {self.as_of}")
        return QuoteSnapshot(
            symbol=symbol,
            timestamp=str(s.available_at[-1]),
            bid=float(s.bid[-1]),
            ask=float(s.ask[-1]),
            bid_size=float(s.bid_size[-1]),
            ask_size=float(s.ask_size[-1]),
        )


class MarketStore:
    """Local columnar point-in-time market data store."""

    def __init__(self, root_dir: str | Path = "data/market") -> None:
        self.root_dir = Path(root_dir)
        self.root_dir.mkdir(parents=True, exist_ok=True)

    def _symbol_path(self, timeframe: str, symbol: str) -> Path:
        tf_dir = self.root_dir / timeframe
        tf_dir.mkdir(parents=True, exist_ok=True)
        return tf_dir / f"{symbol.upper()}.npz"

    def _meta_path(self, timeframe: str) -> Path:
        tf_dir = self.root_dir / timeframe
        tf_dir.mkdir(parents=True, exist_ok=True)
        return tf_dir / "_metadata.json"

    def write_series(self, series: SymbolSeries) -> None:
        canonical_ts = np.array(
            [normalize_utc_timestamp(str(t)) for t in series.available_at],
            dtype="<U20",
        )
        path = self._symbol_path(series.timeframe, series.symbol)
        np.savez_compressed(
            path,
            available_at=canonical_ts,
            open=series.open.astype(float),
            high=series.high.astype(float),
            low=series.low.astype(float),
            close=series.close.astype(float),
            volume=series.volume.astype(float),
            bid=series.bid.astype(float),
            ask=series.ask.astype(float),
            bid_size=series.bid_size.astype(float),
            ask_size=series.ask_size.astype(float),
            survived=np.array([1 if series.survived else 0], dtype=int),
            source=np.array([series.source], dtype="<U32"),
        )
        meta_file = self._meta_path(series.timeframe)
        meta: Dict[str, object] = {}
        if meta_file.exists():
            meta = json.loads(meta_file.read_text(encoding="utf-8"))
        symbols = sorted(set(list(meta.get("symbols", [])) + [series.symbol.upper()]))
        meta.update(
            {
                "timeframe": series.timeframe,
                "source": series.source,
                "symbols": symbols,
                "bars_per_symbol": series.size,
                "first_timestamp": str(canonical_ts[0]) if series.size else "",
                "last_timestamp": str(canonical_ts[-1]) if series.size else "",
            }
        )
        meta_file.write_text(json.dumps(meta, indent=2), encoding="utf-8")

    def has_data(self, symbols: Sequence[str], timeframe: str = "1d") -> bool:
        return all(self._symbol_path(timeframe, sym).exists() for sym in symbols)

    def inventory(self) -> List[Dict[str, object]]:
        out: List[Dict[str, object]] = []
        if not self.root_dir.exists():
            return out
        for tf_dir in sorted(self.root_dir.iterdir()):
            if tf_dir.is_dir():
                meta_file = tf_dir / "_metadata.json"
                if meta_file.exists():
                    out.append(json.loads(meta_file.read_text(encoding="utf-8")))
        return out

    def _load_raw_series(self, symbol: str, timeframe: str) -> SymbolSeries:
        path = self._symbol_path(timeframe, symbol)
        if not path.exists():
            raise FileNotFoundError(
                f"Market data missing for {symbol} ({timeframe}). Run `fund data sync` first."
            )
        with np.load(path, allow_pickle=False) as d:
            return SymbolSeries(
                symbol=symbol.upper(),
                timeframe=timeframe,
                source=str(d["source"][0]),
                survived=bool(int(d["survived"][0])),
                available_at=d["available_at"],
                open=d["open"],
                high=d["high"],
                low=d["low"],
                close=d["close"],
                volume=d["volume"],
                bid=d["bid"],
                ask=d["ask"],
                bid_size=d["bid_size"],
                ask_size=d["ask_size"],
            )

    def list_timestamps(self, symbol: str = "SPY", timeframe: str = "1d") -> np.ndarray:
        return self._load_raw_series(symbol, timeframe).available_at

    def get_view(
        self,
        symbols: Iterable[str],
        timeframe: Timeframe | str,
        as_of: Optional[str],
    ) -> PointInTimeMarketView:
        """Return a strictly point-in-time market view with `available_at <= canonical_as_of`."""
        canonical_as_of = normalize_utc_timestamp(as_of)
        tf = Timeframe(timeframe) if not isinstance(timeframe, Timeframe) else timeframe
        loaded: Dict[str, SymbolSeries] = {}
        source = "unknown"
        for sym in symbols:
            raw = self._load_raw_series(sym, tf.value)
            sliced = raw.slice_as_of(canonical_as_of)
            loaded[sym.upper()] = sliced
            source = raw.source
        return PointInTimeMarketView(
            as_of=canonical_as_of,
            timeframe=tf,
            source=source,
            series=loaded,
        )


def seed_synthetic_etf_universe(
    store: MarketStore,
    timeframe: Timeframe | str = Timeframe.D1,
    n_bars: int = 1008,
    seed: int = 42,
) -> Dict[str, object]:
    """Generate a realistic, deterministic multi-regime US ETF dataset (MF-RFC-0201, Section 5).

    All `available_at` timestamps represent bar COMPLETION times (`21:00Z` close for `1d`,
    `15:30Z..21:00Z` for `1h` regular session, `14:45Z..21:00Z` for `15m`).
    """
    tf = Timeframe(timeframe) if not isinstance(timeframe, Timeframe) else timeframe
    rng = np.random.default_rng(seed)
    ppy = tf.periods_per_year
    dt = 1.0 / ppy

    timestamps: List[str] = []
    cur = datetime(2022, 1, 3, 21, 0, 0, tzinfo=timezone.utc)
    while len(timestamps) < n_bars:
        if cur.weekday() < 5:
            if tf is Timeframe.D1:
                timestamps.append(cur.strftime("%Y-%m-%dT%H:%M:%SZ"))
            elif tf is Timeframe.H1:
                # 6.5 regular hours: bar-end timestamps 15:30, 16:30, 17:30, 18:30, 19:30, 20:30, 21:00 UTC
                for end_hm in ((15, 30), (16, 30), (17, 30), (18, 30), (19, 30), (20, 30), (21, 0)):
                    if len(timestamps) < n_bars:
                        bar_end = cur.replace(hour=end_hm[0], minute=end_hm[1])
                        timestamps.append(bar_end.strftime("%Y-%m-%dT%H:%M:%SZ"))
            else:
                # 26 fifteen-minute bar-end timestamps from 14:45Z through 21:00Z
                session_open = cur.replace(hour=14, minute=30)
                for b_idx in range(1, 27):
                    if len(timestamps) < n_bars:
                        bar_end = session_open + timedelta(minutes=15 * b_idx)
                        timestamps.append(bar_end.strftime("%Y-%m-%dT%H:%M:%SZ"))
        cur += timedelta(days=1)
    ts_arr = np.array(timestamps, dtype="<U20")

    regimes = np.zeros(n_bars, dtype=int)
    for t in range(1, n_bars):
        if regimes[t - 1] == 0:
            regimes[t] = 1 if rng.random() < 0.025 else 0
        else:
            regimes[t] = 0 if rng.random() < 0.11 else 1

    r_mkt = np.zeros(n_bars)
    trend_state = 0.0
    for t in range(1, n_bars):
        if regimes[t] == 0:
            vol = 0.13 * np.sqrt(dt)
            drift = 0.12 * dt + 0.14 * trend_state
            shock = rng.normal(drift, vol)
        else:
            vol = 0.36 * np.sqrt(dt)
            drift = -0.32 * dt
            shock = rng.normal(drift, vol)
        r_mkt[t] = shock
        trend_state = 0.88 * trend_state + 0.12 * shock

    spy_log = np.log(400.0) + np.cumsum(r_mkt)

    def _make_trend_asset(s0: float, beta_calm: float, beta_stress: float, idio_vol: float, mom_boost: float) -> np.ndarray:
        r = np.zeros(n_bars)
        m_state = 0.0
        for t in range(1, n_bars):
            b = beta_calm if regimes[t] == 0 else beta_stress
            idio = rng.normal(mom_boost * m_state, idio_vol * np.sqrt(dt))
            r[t] = b * r_mkt[t] + idio
            m_state = 0.90 * m_state + 0.10 * r[t]
        return np.log(s0) + np.cumsum(r)

    qqq_log = _make_trend_asset(350.0, 1.18, 1.25, 0.09, 0.18)
    iwm_log = _make_trend_asset(190.0, 1.10, 1.35, 0.11, 0.08)
    xle_log = _make_trend_asset(75.0, 0.75, 0.95, 0.18, 0.22)
    xlf_log = _make_trend_asset(36.0, 0.95, 1.20, 0.12, 0.12)
    tlt_log = _make_trend_asset(110.0, -0.10, -0.48, 0.11, 0.15)
    gld_log = _make_trend_asset(175.0, 0.08, -0.22, 0.12, 0.16)
    ivw_log = _make_trend_asset(68.0, 1.12, 1.22, 0.07, 0.14)

    ou_1 = np.zeros(n_bars)
    for t in range(1, n_bars):
        ou_1[t] = 0.935 * ou_1[t - 1] + rng.normal(0.0, 0.0065)
    xlk_log = (np.log(150.0) - 0.92 * np.log(350.0)) + 0.92 * qqq_log + ou_1

    ou_2 = np.zeros(n_bars)
    for t in range(1, n_bars):
        ou_2[t] = 0.94 * ou_2[t - 1] + rng.normal(0.0, 0.0050)
    ive_log = (np.log(145.0) - 0.96 * np.log(400.0)) + 0.96 * spy_log + ou_2

    # Extended sector & macro ETFs generated with a separate RNG so the base 10 series remain bit-identical
    rng_ext = np.random.default_rng(seed + 101)

    def _make_ext_asset(
        s0: float, beta_calm: float, beta_stress: float, idio_vol: float, mom_boost: float, mr_phi: float = 0.0
    ) -> np.ndarray:
        if mr_phi > 0.0:
            ou = np.zeros(n_bars)
            for t in range(1, n_bars):
                ou[t] = mr_phi * ou[t - 1] + rng_ext.normal(0.0, idio_vol * np.sqrt(dt))
            return (np.log(s0) - beta_calm * np.log(400.0)) + beta_calm * spy_log + ou
        r = np.zeros(n_bars)
        m_state = 0.0
        for t in range(1, n_bars):
            b = beta_calm if regimes[t] == 0 else beta_stress
            idio = rng_ext.normal(mom_boost * m_state, idio_vol * np.sqrt(dt))
            r[t] = b * r_mkt[t] + idio
            m_state = 0.90 * m_state + 0.10 * r[t]
        return np.log(s0) + np.cumsum(r)

    log_map = {
        "SPY": (spy_log, 65_000_000.0, 2.0),
        "QQQ": (qqq_log, 48_000_000.0, 2.5),
        "IWM": (iwm_log, 28_000_000.0, 3.5),
        "XLK": (xlk_log, 12_000_000.0, 3.0),
        "XLE": (xle_log, 18_000_000.0, 4.0),
        "XLF": (xlf_log, 35_000_000.0, 3.0),
        "TLT": (tlt_log, 22_000_000.0, 3.0),
        "GLD": (gld_log, 10_000_000.0, 3.5),
        "IVE": (ive_log, 4_500_000.0, 4.0),
        "IVW": (ivw_log, 5_000_000.0, 4.0),
        "XLV": (_make_ext_asset(130.0, 0.78, 0.80, 0.10, 0.0, mr_phi=0.92), 11_000_000.0, 3.0),
        "XLI": (_make_ext_asset(105.0, 1.02, 1.15, 0.11, 0.0, mr_phi=0.93), 12_000_000.0, 3.0),
        "XLP": (_make_ext_asset(74.0, 0.62, 0.65, 0.09, 0.0, mr_phi=0.91), 13_000_000.0, 3.0),
        "XLY": (_make_ext_asset(175.0, 1.15, 1.25, 0.13, 0.0, mr_phi=0.93), 8_000_000.0, 3.5),
        "XLU": (_make_ext_asset(68.0, 0.55, 0.50, 0.12, 0.0, mr_phi=0.92), 14_000_000.0, 3.5),
        "IEF": (_make_ext_asset(102.0, -0.06, -0.26, 0.06, 0.12), 7_000_000.0, 2.5),
        "DBC": (_make_ext_asset(23.0, 0.35, -0.15, 0.18, 0.24), 4_000_000.0, 5.0),
        "UUP": (_make_ext_asset(27.0, -0.18, -0.35, 0.07, 0.20), 3_500_000.0, 4.0),
    }

    for sym, (lp, base_vol, base_spread_bps) in log_map.items():
        close = np.exp(lp)
        prev_close = np.r_[close[0], close[:-1]]
        open_p = prev_close * np.exp(rng.normal(0.0, 0.0015, n_bars))
        intraday_span = np.abs(rng.normal(0.004, 0.002, n_bars)) * (1.0 + 1.8 * regimes)
        high = np.maximum(open_p, close) * (1.0 + intraday_span)
        low = np.minimum(open_p, close) * (1.0 - intraday_span)
        vol = base_vol * (1.0 + 0.7 * regimes) * rng.uniform(0.75, 1.35, n_bars)
        if tf is not Timeframe.D1:
            vol = vol / (6.5 if tf is Timeframe.H1 else 26.0)

        sp_bps = base_spread_bps * (1.0 + 2.8 * regimes) * rng.uniform(0.85, 1.15, n_bars)
        half_frac = 0.5 * sp_bps * 1e-4
        bid = close * (1.0 - half_frac)
        ask = close * (1.0 + half_frac)
        b_sz = rng.integers(400, 4000, size=n_bars).astype(float)
        a_sz = rng.integers(400, 4000, size=n_bars).astype(float)

        store.write_series(
            SymbolSeries(
                symbol=sym,
                timeframe=tf.value,
                source="synthetic_fixture",
                survived=True,
                available_at=ts_arr,
                open=open_p,
                high=high,
                low=low,
                close=close,
                volume=vol,
                bid=bid,
                ask=ask,
                bid_size=b_sz,
                ask_size=a_sz,
            )
        )

    return {
        "timeframe": tf.value,
        "source": "synthetic_fixture",
        "symbols": list(log_map.keys()),
        "n_bars": n_bars,
        "first_timestamp": str(ts_arr[0]),
        "last_timestamp": str(ts_arr[-1]),
    }

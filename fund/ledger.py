"""Operational and Audit Ledger (`fund.ledger`).

Implements MF-RFC-0201, Section 3:
- Append-only `research_trials` table enforced by SQLite triggers (with
  `PRAGMA recursive_triggers=ON`) so trial count `N` for Deflated Sharpe
  cannot be deleted or overwritten.
- `strategy_gates` tracking monotonic Gate 0..4 status and comprehension sign-off.
- `orders_fills` recording spreads, square-root impact, and `implementation_shortfall`.
- `nav_snapshots` storing portfolio equity, cash, exact share quantities (`shares_json`),
  GARCH vol, VaR, ES, and drawdown.
- `audit_verdicts` persisting `risk-sentinel` Gate 2 check outcomes.
"""
from __future__ import annotations

from datetime import datetime, timezone
import json
from pathlib import Path
import sqlite3
from typing import Any, Dict, List, Optional

from .types import AuditVerdict, GateStage, OrderFill

_GATE_RANK: Dict[str, int] = {
    GateStage.GATE_0_RFC.value: 0,
    GateStage.GATE_1_BACKTEST.value: 1,
    GateStage.GATE_2_RISK_APPROVED.value: 2,
    GateStage.GATE_3_SIM_SOAK.value: 3,
    GateStage.GATE_4_LIVE.value: 4,
}


def _utc_now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


class AuditLedger:
    """SQLite-backed operational and research audit ledger."""

    def __init__(self, db_path: str | Path = "data/ledger.db") -> None:
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_schema()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(str(self.db_path))
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA journal_mode=WAL;")
        conn.execute("PRAGMA foreign_keys=ON;")
        conn.execute("PRAGMA recursive_triggers=ON;")
        return conn

    def _init_schema(self) -> None:
        with self._connect() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS research_trials (
                    trial_id INTEGER PRIMARY KEY AUTOINCREMENT,
                    created_at TEXT NOT NULL,
                    strategy_id TEXT NOT NULL,
                    rfc_id TEXT NOT NULL,
                    timeframe TEXT NOT NULL,
                    data_source TEXT NOT NULL,
                    params_json TEXT NOT NULL,
                    n_obs INTEGER NOT NULL,
                    n_trades INTEGER NOT NULL,
                    total_return REAL NOT NULL,
                    cagr REAL NOT NULL,
                    annual_vol REAL NOT NULL,
                    sharpe_period REAL NOT NULL,
                    sharpe_annual REAL NOT NULL,
                    sharpe_t_stat REAL NOT NULL,
                    expected_max_sr REAL NOT NULL,
                    deflated_sharpe REAL NOT NULL,
                    alpha_annual REAL NOT NULL,
                    beta_mkt REAL NOT NULL,
                    beta_smb REAL NOT NULL,
                    beta_hml REAL NOT NULL,
                    vol_drag_growth REAL NOT NULL,
                    max_drawdown REAL NOT NULL,
                    var_95_usd REAL NOT NULL,
                    es_95_usd REAL NOT NULL,
                    total_shortfall_usd REAL NOT NULL,
                    gross_total_return REAL NOT NULL,
                    equity_curve_json TEXT NOT NULL,
                    notes TEXT NOT NULL DEFAULT ''
                );

                CREATE TRIGGER IF NOT EXISTS prevent_trial_delete
                BEFORE DELETE ON research_trials
                BEGIN
                    SELECT RAISE(ABORT, 'research_trials is append-only (MF-RFC-0201)');
                END;

                CREATE TRIGGER IF NOT EXISTS prevent_trial_update
                BEFORE UPDATE ON research_trials
                BEGIN
                    SELECT RAISE(ABORT, 'research_trials is append-only (MF-RFC-0201)');
                END;

                CREATE TABLE IF NOT EXISTS audit_verdicts (
                    verdict_id INTEGER PRIMARY KEY AUTOINCREMENT,
                    created_at TEXT NOT NULL,
                    trial_id INTEGER NOT NULL,
                    strategy_id TEXT NOT NULL,
                    passed INTEGER NOT NULL,
                    verdict TEXT NOT NULL,
                    summary TEXT NOT NULL,
                    checks_json TEXT NOT NULL,
                    FOREIGN KEY(trial_id) REFERENCES research_trials(trial_id)
                );

                CREATE TABLE IF NOT EXISTS strategy_gates (
                    strategy_id TEXT PRIMARY KEY,
                    rfc_id TEXT NOT NULL,
                    gate TEXT NOT NULL,
                    risk_approved INTEGER NOT NULL DEFAULT 0,
                    educator_cosigned INTEGER NOT NULL DEFAULT 0,
                    principal_live_approved INTEGER NOT NULL DEFAULT 0,
                    soak_started_at TEXT NOT NULL DEFAULT '',
                    max_drawdown_limit REAL NOT NULL DEFAULT 0.12,
                    kelly_fraction_cap REAL NOT NULL DEFAULT 0.25,
                    updated_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS orders_fills (
                    order_id TEXT PRIMARY KEY,
                    client_order_id TEXT NOT NULL UNIQUE,
                    timestamp TEXT NOT NULL,
                    mode TEXT NOT NULL,
                    strategy_id TEXT NOT NULL,
                    symbol TEXT NOT NULL,
                    side TEXT NOT NULL,
                    qty REAL NOT NULL,
                    decision_mid REAL NOT NULL,
                    fill_price REAL NOT NULL,
                    spread_bps REAL NOT NULL,
                    impact_bps REAL NOT NULL,
                    commission_usd REAL NOT NULL,
                    shortfall_usd REAL NOT NULL,
                    slices INTEGER NOT NULL DEFAULT 1
                );

                CREATE TABLE IF NOT EXISTS nav_snapshots (
                    snapshot_id INTEGER PRIMARY KEY AUTOINCREMENT,
                    timestamp TEXT NOT NULL,
                    mode TEXT NOT NULL,
                    strategy_id TEXT NOT NULL,
                    equity REAL NOT NULL,
                    cash REAL NOT NULL,
                    gross_exposure REAL NOT NULL,
                    net_exposure REAL NOT NULL,
                    garch_annual_vol REAL NOT NULL,
                    var_95_usd REAL NOT NULL,
                    es_95_usd REAL NOT NULL,
                    drawdown REAL NOT NULL,
                    weights_json TEXT NOT NULL,
                    shares_json TEXT NOT NULL DEFAULT '{}'
                );
                """
            )
            cols = {
                r["name"]
                for r in conn.execute("PRAGMA table_info(nav_snapshots)").fetchall()
            }
            if "shares_json" not in cols:
                conn.execute(
                    "ALTER TABLE nav_snapshots ADD COLUMN shares_json TEXT NOT NULL DEFAULT '{}'"
                )

    # -------------------------------------------------------- Research Trials

    def get_trial_count(self, strategy_id: Optional[str] = None) -> int:
        with self._connect() as conn:
            if strategy_id:
                row = conn.execute(
                    "SELECT COUNT(*) AS c FROM research_trials WHERE strategy_id = ?",
                    (strategy_id,),
                ).fetchone()
            else:
                row = conn.execute("SELECT COUNT(*) AS c FROM research_trials").fetchone()
            return int(row["c"]) if row else 0

    def get_sharpe_std(self, default: float = 0.50) -> float:
        """Empirical std of annualized Sharpes across DISTINCT strategy/parameter configs.

        Prevents repeated identical trial runs from artificially deflating `sr_std` (B4.3).
        """
        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT AVG(sharpe_annual) AS sr
                FROM research_trials
                GROUP BY strategy_id, timeframe, params_json
                """
            ).fetchall()
        vals = [float(r["sr"]) for r in rows]
        if len(vals) < 3:
            return max(default, 0.35)
        mean = sum(vals) / len(vals)
        var = sum((v - mean) ** 2 for v in vals) / (len(vals) - 1)
        return max((var ** 0.5), 0.35)

    def record_trial(self, record: Dict[str, Any]) -> int:
        created_at = record.get("created_at") or _utc_now()
        with self._connect() as conn:
            cur = conn.execute(
                """
                INSERT INTO research_trials (
                    created_at, strategy_id, rfc_id, timeframe, data_source,
                    params_json, n_obs, n_trades, total_return, cagr, annual_vol,
                    sharpe_period, sharpe_annual, sharpe_t_stat, expected_max_sr,
                    deflated_sharpe, alpha_annual, beta_mkt, beta_smb, beta_hml,
                    vol_drag_growth, max_drawdown, var_95_usd, es_95_usd,
                    total_shortfall_usd, gross_total_return, equity_curve_json, notes
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    created_at,
                    record["strategy_id"],
                    record["rfc_id"],
                    record["timeframe"],
                    record["data_source"],
                    json.dumps(record.get("params", {}), sort_keys=True),
                    int(record["n_obs"]),
                    int(record["n_trades"]),
                    float(record["total_return"]),
                    float(record["cagr"]),
                    float(record["annual_vol"]),
                    float(record["sharpe_period"]),
                    float(record["sharpe_annual"]),
                    float(record["sharpe_t_stat"]),
                    float(record["expected_max_sr"]),
                    float(record["deflated_sharpe"]),
                    float(record["alpha_annual"]),
                    float(record["beta_mkt"]),
                    float(record["beta_smb"]),
                    float(record["beta_hml"]),
                    float(record["vol_drag_growth"]),
                    float(record["max_drawdown"]),
                    float(record["var_95_usd"]),
                    float(record["es_95_usd"]),
                    float(record["total_shortfall_usd"]),
                    float(record["gross_total_return"]),
                    json.dumps(record.get("equity_curve", [])),
                    str(record.get("notes", "")),
                ),
            )
            return int(cur.lastrowid)

    def get_trial(self, trial_id: int) -> Optional[Dict[str, Any]]:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT * FROM research_trials WHERE trial_id = ?", (trial_id,)
            ).fetchone()
            if not row:
                return None
            out = dict(row)
            out["params"] = json.loads(out["params_json"])
            out["equity_curve"] = json.loads(out["equity_curve_json"])
            verdict = conn.execute(
                "SELECT * FROM audit_verdicts WHERE trial_id = ? ORDER BY verdict_id DESC LIMIT 1",
                (trial_id,),
            ).fetchone()
            if verdict:
                v_dict = dict(verdict)
                v_dict["checks"] = json.loads(v_dict["checks_json"])
                out["latest_audit"] = v_dict
            else:
                out["latest_audit"] = None
            return out

    def list_trials(self, limit: int = 100) -> List[Dict[str, Any]]:
        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT t.*,
                       (SELECT verdict FROM audit_verdicts a
                        WHERE a.trial_id = t.trial_id
                        ORDER BY a.verdict_id DESC LIMIT 1) AS audit_verdict
                FROM research_trials t
                ORDER BY t.trial_id DESC
                LIMIT ?
                """,
                (limit,),
            ).fetchall()
            out = []
            for r in rows:
                d = dict(r)
                d["params"] = json.loads(d["params_json"])
                d.pop("equity_curve_json", None)
                out.append(d)
            return out

    # -------------------------------------------------------- Audit Verdicts

    def record_audit_verdict(self, verdict: AuditVerdict) -> int:
        checks_payload = [
            {
                "name": c.name,
                "passed": c.passed,
                "metric_value": c.metric_value,
                "threshold": c.threshold,
                "detail": c.detail,
            }
            for c in verdict.checks
        ]
        with self._connect() as conn:
            cur = conn.execute(
                """
                INSERT INTO audit_verdicts (
                    created_at, trial_id, strategy_id, passed, verdict, summary, checks_json
                ) VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    _utc_now(),
                    verdict.trial_id,
                    verdict.strategy_id,
                    1 if verdict.passed else 0,
                    verdict.verdict,
                    verdict.summary,
                    json.dumps(checks_payload),
                ),
            )
            return int(cur.lastrowid)

    # -------------------------------------------------------- Strategy Gates

    def get_strategy_gate(self, strategy_id: str) -> Optional[Dict[str, Any]]:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT * FROM strategy_gates WHERE strategy_id = ?", (strategy_id,)
            ).fetchone()
            return dict(row) if row else None

    def ensure_strategy_gate(
        self,
        strategy_id: str,
        rfc_id: str,
        default_gate: GateStage = GateStage.GATE_0_RFC,
    ) -> Dict[str, Any]:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT * FROM strategy_gates WHERE strategy_id = ?", (strategy_id,)
            ).fetchone()
            if row:
                return dict(row)
            now = _utc_now()
            conn.execute(
                """
                INSERT INTO strategy_gates (
                    strategy_id, rfc_id, gate, updated_at
                ) VALUES (?, ?, ?, ?)
                """,
                (strategy_id, rfc_id, default_gate.value, now),
            )
            row = conn.execute(
                "SELECT * FROM strategy_gates WHERE strategy_id = ?", (strategy_id,)
            ).fetchone()
            return dict(row)

    def update_strategy_gate(
        self,
        strategy_id: str,
        gate: GateStage,
        risk_approved: Optional[bool] = None,
        educator_cosigned: Optional[bool] = None,
        principal_live_approved: Optional[bool] = None,
        soak_started_at: Optional[str] = None,
        allow_demotion: bool = False,
    ) -> None:
        with self._connect() as conn:
            existing = conn.execute(
                "SELECT * FROM strategy_gates WHERE strategy_id = ?", (strategy_id,)
            ).fetchone()
            if not existing:
                raise KeyError(f"Unknown strategy_id in strategy_gates: {strategy_id}")

            cur_rank = _GATE_RANK.get(existing["gate"], 0)
            new_rank = _GATE_RANK[gate.value]
            if not allow_demotion and new_rank < cur_rank:
                return
            if not allow_demotion and new_rank > cur_rank + 1:
                raise PermissionError(
                    f"Gate jump prohibited ({existing['gate']} -> {gate.value}); gates must advance sequentially (MF-RFC-0002)."
                )

            ra = existing["risk_approved"] if risk_approved is None else int(risk_approved)
            ec = existing["educator_cosigned"] if educator_cosigned is None else int(educator_cosigned)
            pa = (
                existing["principal_live_approved"]
                if principal_live_approved is None
                else int(principal_live_approved)
            )
            ss = existing["soak_started_at"] if soak_started_at is None else soak_started_at

            if gate in (GateStage.GATE_2_RISK_APPROVED, GateStage.GATE_3_SIM_SOAK, GateStage.GATE_4_LIVE) and not ra:
                raise PermissionError("Gate 2+ requires risk_approved=True (`risk-sentinel` sign-off).")
            if gate is GateStage.GATE_4_LIVE and (not ec or not pa):
                raise PermissionError(
                    "GATE_4_LIVE requires both educator_cosigned=True and principal_live_approved=True (MF-RFC-0002)."
                )

            conn.execute(
                """
                UPDATE strategy_gates
                SET gate = ?, risk_approved = ?, educator_cosigned = ?,
                    principal_live_approved = ?, soak_started_at = ?, updated_at = ?
                WHERE strategy_id = ?
                """,
                (gate.value, ra, ec, pa, ss, _utc_now(), strategy_id),
            )

    def list_strategy_gates(self) -> List[Dict[str, Any]]:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT * FROM strategy_gates ORDER BY strategy_id ASC"
            ).fetchall()
            return [dict(r) for r in rows]

    # -------------------------------------------------------- Orders & NAV

    def record_fill(self, fill: OrderFill) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO orders_fills (
                    order_id, client_order_id, timestamp, mode, strategy_id,
                    symbol, side, qty, decision_mid, fill_price, spread_bps,
                    impact_bps, commission_usd, shortfall_usd, slices
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    fill.order_id,
                    fill.client_order_id,
                    fill.timestamp,
                    fill.mode,
                    fill.strategy_id,
                    fill.symbol,
                    fill.side,
                    fill.qty,
                    fill.decision_mid,
                    fill.fill_price,
                    fill.spread_bps,
                    fill.impact_bps,
                    fill.commission_usd,
                    fill.shortfall_usd,
                    fill.slices,
                ),
            )

    def list_fills(self, mode: Optional[str] = None, limit: int = 100) -> List[Dict[str, Any]]:
        with self._connect() as conn:
            if mode:
                rows = conn.execute(
                    "SELECT * FROM orders_fills WHERE mode = ? ORDER BY timestamp DESC LIMIT ?",
                    (mode, limit),
                ).fetchall()
            else:
                rows = conn.execute(
                    "SELECT * FROM orders_fills ORDER BY timestamp DESC LIMIT ?",
                    (limit,),
                ).fetchall()
            return [dict(r) for r in rows]

    def record_nav(
        self,
        *,
        timestamp: str,
        mode: str,
        strategy_id: str,
        equity: float,
        cash: float,
        gross_exposure: float,
        net_exposure: float,
        garch_annual_vol: float,
        var_95_usd: float,
        es_95_usd: float,
        drawdown: float,
        weights: Dict[str, float],
        shares: Optional[Dict[str, float]] = None,
    ) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO nav_snapshots (
                    timestamp, mode, strategy_id, equity, cash, gross_exposure,
                    net_exposure, garch_annual_vol, var_95_usd, es_95_usd,
                    drawdown, weights_json, shares_json
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    timestamp,
                    mode,
                    strategy_id,
                    float(equity),
                    float(cash),
                    float(gross_exposure),
                    float(net_exposure),
                    float(garch_annual_vol),
                    float(var_95_usd),
                    float(es_95_usd),
                    float(drawdown),
                    json.dumps(weights, sort_keys=True),
                    json.dumps(shares or {}, sort_keys=True),
                ),
            )

    def list_nav(
        self,
        mode: Optional[str] = None,
        strategy_id: Optional[str] = None,
        limit: int = 5000,
    ) -> List[Dict[str, Any]]:
        clauses = []
        params: List[Any] = []
        if mode:
            clauses.append("mode = ?")
            params.append(mode)
        if strategy_id:
            clauses.append("strategy_id = ?")
            params.append(strategy_id)
        where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
        params.append(limit)
        with self._connect() as conn:
            rows = conn.execute(
                f"SELECT * FROM nav_snapshots {where} ORDER BY snapshot_id DESC LIMIT ?",
                tuple(params),
            ).fetchall()
            out = []
            for r in reversed(rows):
                d = dict(r)
                d["weights"] = json.loads(d["weights_json"])
                d["shares"] = json.loads(d.get("shares_json") or "{}")
                out.append(d)
            return out

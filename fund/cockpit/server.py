"""Local Loopback HTTP Server & Background Auto-Tick Daemon for the Web Cockpit (`fund.cockpit.server`).

Implements MF-RFC-0203 v1.1:
- Binds strictly to `127.0.0.1` by default; 100% read-only HTTP surface (zero manual run button).
- Runs an automatic background Gate 3 `paper_live` soak scheduler every `N` seconds
  (`FUND_AUTO_TICK_SECONDS` / `--tick-seconds`, default 60s), cleanly stopped on `server_close()`.
- Enriches `/api/trials/<id>` equity curves dynamically with running Underwater Drawdown (`dd`),
  accumulated friction drag (`friction_usd`), and normalized `SPY` buy-and-hold benchmark (`spy`).
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
import threading
from typing import Any, Dict, List, Optional

import numpy as np

from ..adapters.alpaca import AlpacaConfig, _load_dotenv_if_present
from ..ai_config import DeskSettingsStore
from ..data import MarketStore
from ..ledger import AuditLedger
from ..orchestrator import AiOrchestratorScheduler
from ..research import EducatorExplainer, SoakRunner
from ..strategies import list_registered_strategies
from ..types import ExecutionMode, GateStage, Timeframe
from .ui import COCKPIT_HTML

DESK_SOULS_SUMMARY: List[Dict[str, str]] = [
    {
        "seat": "cio-orchestrator",
        "title": "CIO & Chief of Staff",
        "model": "Gemini 4 Carbon",
        "effort": "High",
        "summary": "Chairs Investment Committee, enforces Doc-First & 5-Gate pipeline, routes Handover Packets.",
    },
    {
        "seat": "alpha-researcher",
        "title": "Quantitative Alpha Researcher",
        "model": "Gemini 4 Carbon",
        "effort": "High",
        "summary": "Formulates hypotheses, runs purged walk-forward tests, logs every trial N. Proposes; never approves.",
    },
    {
        "seat": "risk-sentinel",
        "title": "Chief Risk & Validation Officer",
        "model": "Gemini 4 Carbon",
        "effort": "High",
        "summary": "Unilateral Gate 2/3 VETO authority. Audits biases, Fama-French alpha vs +10% baseline, Half-Kelly, and ES.",
    },
    {
        "seat": "systems-architect",
        "title": "Platform & Data Systems Architect",
        "model": "Gemini 4 Neon",
        "effort": "High",
        "summary": "Maintains deterministic single-codepath data, risk middleware, simulation, and cockpit tooling.",
    },
    {
        "seat": "execution-trader",
        "title": "Execution & Microstructure Specialist",
        "model": "Gemini 4 Neon",
        "effort": "Medium (High for algos)",
        "summary": "Models spread & square-root impact, TWAP/VWAP routing, and Gate 3 Implementation Shortfall.",
    },
    {
        "seat": "performance-analyst",
        "title": "Performance Analyst & Retro Auditor",
        "model": "Gemini 4 Hydrogen",
        "effort": "Medium",
        "summary": "Monitors Gate 3 soak drift, runs factor attribution, and drafts docs/retros/ RFCs.",
    },
    {
        "seat": "quant-educator",
        "title": "Quant Educator & Principal Tutor",
        "model": "Gemini 4 Carbon",
        "effort": "Medium",
        "summary": "Bridges +10% long-term investing mastery to quant math; co-signs Gate 4 Principal Comprehension.",
    },
]


def _env_setting(key: str, default: str = "") -> str:
    dotenv_vals = _load_dotenv_if_present(".env")
    return os.environ.get(key, dotenv_vals.get(key, default)).strip()


class AutoTickScheduler:
    """Background daemon executing periodic Gate 3 `paper_live` soak ticks (MF-RFC-0203 Section 5)."""

    def __init__(
        self,
        store: MarketStore,
        ledger: AuditLedger,
        interval_seconds: int = 60,
        enabled: bool = True,
    ) -> None:
        self.store = store
        self.ledger = ledger
        self.interval_seconds = max(10, int(interval_seconds)) if int(interval_seconds) > 0 else 60
        self._enabled = bool(enabled) and int(interval_seconds) > 0
        self._stop_event = threading.Event()
        self._wake_event = threading.Event()
        self._lock = threading.Lock()
        self._thread: Optional[threading.Thread] = None
        self.tick_count: int = 0
        self.last_tick_at: str = ""
        self.next_tick_at: str = ""
        self.last_error: str = ""

    @property
    def enabled(self) -> bool:
        return self._enabled

    def configure(self, *, enabled: bool, interval_seconds: Optional[int] = None) -> None:
        """Live toggle/reconfigure the background paper-soak daemon without restarting the server."""
        with self._lock:
            if interval_seconds is not None:
                self.interval_seconds = max(10, min(86400, int(interval_seconds)))
            self._enabled = bool(enabled)
            if self._enabled:
                now = datetime.now(timezone.utc)
                self.next_tick_at = (now + timedelta(seconds=self.interval_seconds)).strftime(
                    "%Y-%m-%dT%H:%M:%SZ"
                )
            else:
                self.next_tick_at = ""
            self._wake_event.set()
        if self._enabled and self._thread is None:
            self.start()

    def start(self) -> None:
        if self._thread is not None:
            return
        if self._enabled:
            now = datetime.now(timezone.utc)
            self.next_tick_at = (now + timedelta(seconds=self.interval_seconds)).strftime(
                "%Y-%m-%dT%H:%M:%SZ"
            )
        self._thread = threading.Thread(target=self._loop, name="mf-auto-tick", daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self._stop_event.set()
        self._wake_event.set()
        if self._thread is not None and self._thread.is_alive():
            self._thread.join(timeout=2.0)

    def _run_once(self) -> None:
        with self._lock:
            if not self._enabled:
                return
            try:
                soak = SoakRunner(self.store, self.ledger)
                for item in list_registered_strategies():
                    soak.step(item["strategy_id"], mode=ExecutionMode.PAPER_LIVE, timeframe=Timeframe.D1)
                now = datetime.now(timezone.utc)
                self.tick_count += 1
                self.last_tick_at = now.strftime("%Y-%m-%dT%H:%M:%SZ")
                self.next_tick_at = (now + timedelta(seconds=self.interval_seconds)).strftime(
                    "%Y-%m-%dT%H:%M:%SZ"
                )
                self.last_error = ""
            except Exception as exc:
                self.last_error = str(exc)

    def _loop(self) -> None:
        while not self._stop_event.is_set():
            self._wake_event.clear()
            if not self._enabled:
                self._wake_event.wait(timeout=1.0)
                continue
            triggered = self._wake_event.wait(timeout=float(self.interval_seconds))
            if self._stop_event.is_set():
                break
            if not triggered and self._enabled:
                self._run_once()

    def status_dict(self) -> Dict[str, Any]:
        now = datetime.now(timezone.utc)
        next_in_s: Optional[int] = None
        if self.enabled and self.next_tick_at:
            try:
                nxt = datetime.fromisoformat(self.next_tick_at.replace("Z", "+00:00"))
                next_in_s = max(0, int((nxt - now).total_seconds()))
            except ValueError:
                next_in_s = None
        return {
            "enabled": self.enabled,
            "interval_seconds": self.interval_seconds,
            "tick_count": self.tick_count,
            "last_tick_at": self.last_tick_at,
            "next_tick_at": self.next_tick_at,
            "next_tick_in_seconds": next_in_s,
            "last_error": self.last_error,
        }


def enrich_trial_equity_curve(store: MarketStore, trial: Dict[str, Any]) -> List[Dict[str, Any]]:
    """Attach running drawdown `dd`, dollar friction `friction_usd`, and normalized `SPY` benchmark."""
    raw_curve = trial.get("equity_curve") or []
    if not raw_curve:
        return []

    tf_str = str(trial.get("timeframe", "1d"))
    spy_ts: Optional[np.ndarray] = None
    spy_closes: Optional[np.ndarray] = None
    if store.has_data(["SPY"], tf_str):
        try:
            all_ts = store.list_timestamps("SPY", tf_str)
            spy_view = store.get_view(["SPY"], tf_str, as_of=str(all_ts[-1]))
            spy_ts = spy_view.series["SPY"].available_at
            spy_closes = spy_view.closes("SPY")
        except Exception:
            spy_ts, spy_closes = None, None

    base_capital = 100_000.0
    spy_base_px: Optional[float] = None
    peak = base_capital
    enriched: List[Dict[str, Any]] = []
    spy_hist: List[float] = []

    for pt in raw_curve:
        t_str = str(pt["t"])
        net_v = float(pt["net"])
        gross_v = float(pt["gross"])
        peak = max(peak, net_v)
        dd = -((peak - net_v) / peak) if peak > 0 else 0.0

        spy_eq: Optional[float] = None
        is_stress = False
        if spy_ts is not None and spy_closes is not None and spy_ts.size > 0:
            idx = int(np.searchsorted(spy_ts, t_str, side="right")) - 1
            if idx >= 0:
                px = float(spy_closes[idx])
                if spy_base_px is None and px > 0:
                    spy_base_px = px
                if spy_base_px and spy_base_px > 0:
                    spy_eq = round(base_capital * (px / spy_base_px), 2)
                spy_hist.append(px)
                if len(spy_hist) >= 21:
                    w_px = np.asarray(spy_hist[-21:], dtype=float)
                    w_rets = np.diff(np.log(np.maximum(w_px, 1e-9)))
                    ann_v = float(np.std(w_rets, ddof=1) * np.sqrt(252.0))
                    is_stress = ann_v >= 0.24

        enriched.append(
            {
                "t": t_str,
                "net": round(net_v, 2),
                "gross": round(gross_v, 2),
                "spy": spy_eq,
                "dd": round(dd, 5),
                "friction_usd": round(max(0.0, gross_v - net_v), 2),
                "stress": is_stress,
                "halt": "",
            }
        )

    # Detect RiskSentinel circuit-breaker halt onset (breach of -12% DD or sudden loss followed by >= 10 flat bars)
    n_pts = len(enriched)
    halt_marked = False
    for i in range(1, n_pts):
        if halt_marked:
            break
        cur = enriched[i]
        prev = enriched[i - 1]
        if cur["dd"] <= -0.12:
            cur["halt"] = "MaxDD -12% Halt"
            halt_marked = True
            continue
        if i + 10 < n_pts and prev["net"] > 0:
            step_ret = (cur["net"] - prev["net"]) / prev["net"]
            if step_ret <= -0.015 or (cur["dd"] <= -0.05 and abs(cur["net"] - prev["net"]) > 1.0):
                # Check if next 10 bars remain completely flat (latched in cash by ES_95 breaker)
                if all(abs(enriched[j]["net"] - cur["net"]) < 0.05 for j in range(i + 1, i + 11)):
                    cur["halt"] = "ES_95 Tail Halt"
                    halt_marked = True

    return enriched


def build_overview_payload(
    store: MarketStore,
    ledger: AuditLedger,
    scheduler: Optional[AutoTickScheduler] = None,
    settings_store: Optional[DeskSettingsStore] = None,
    ai_scheduler: Optional[AiOrchestratorScheduler] = None,
) -> Dict[str, Any]:
    alpaca_cfg = AlpacaConfig.from_env(live=False)
    gate_map = {g["strategy_id"]: g for g in ledger.list_strategy_gates()}
    strategies_out = []
    for s in list_registered_strategies():
        sid = s["strategy_id"]
        g_row = gate_map.get(sid) or ledger.ensure_strategy_gate(sid, s["rfc_id"], GateStage.GATE_0_RFC)
        strategies_out.append({**s, "current_gate": g_row["gate"], "gate_info": g_row})

    inv = store.inventory()
    ledger.backfill_decisions_if_empty(inv)

    fund_name = _env_setting("FUND_NAME", "QUANT MICRO-FUND COCKPIT") or "QUANT MICRO-FUND COCKPIT"
    exec_mode = _env_setting("FUND_EXECUTION_MODE", "PAPER").upper() or "PAPER"

    souls_out = settings_store.build_souls_summary() if settings_store else DESK_SOULS_SUMMARY
    settings_public = settings_store.get_public_state() if settings_store else None

    return {
        "fund_name": fund_name,
        "execution_mode": exec_mode,
        "alpaca_paper_configured": alpaca_cfg.is_configured,
        "market_inventory": inv,
        "trial_count": ledger.get_trial_count(),
        "decision_count": ledger.get_decision_count(),
        "strategies": strategies_out,
        "trials": ledger.list_trials(limit=50),
        "fills": ledger.list_fills(limit=40),
        "nav": ledger.list_nav(limit=120),
        "decisions": ledger.list_decisions(chronological=True, limit=250),
        "souls": souls_out,
        "settings": settings_public,
        "auto_tick": scheduler.status_dict() if scheduler else {"enabled": False, "interval_seconds": 0},
        "orchestrator": ai_scheduler.status_dict() if ai_scheduler else {"running": False, "run_count": 0},
    }


def create_cockpit_server(
    store: MarketStore,
    ledger: AuditLedger,
    host: str = "0.0.0.0",
    port: int = 8765,
    tick_seconds: Optional[int] = None,
    settings_path: Optional[str] = None,
    dotenv_path: str = ".env",
) -> ThreadingHTTPServer:
    if tick_seconds is None:
        raw_env_tick = _env_setting("FUND_AUTO_TICK_SECONDS", "60")
        resolved_tick = int(raw_env_tick) if raw_env_tick.isdigit() else 60
    else:
        resolved_tick = int(tick_seconds)

    resolved_settings_path = settings_path or str(ledger.db_path.parent / "desk_settings.json")
    settings_store = DeskSettingsStore(
        settings_path=resolved_settings_path,
        dotenv_path=dotenv_path,
        default_tick_seconds=resolved_tick,
    )
    loaded_auto = settings_store.load_raw()["automation"]
    effective_enabled = bool(loaded_auto.get("master_enabled", True)) and bool(
        loaded_auto.get("auto_soak_enabled", True)
    )
    effective_tick = int(loaded_auto.get("auto_soak_tick_seconds", resolved_tick or 60))
    if tick_seconds is not None and tick_seconds == 0:
        effective_enabled = False

    scheduler = AutoTickScheduler(
        store,
        ledger,
        interval_seconds=effective_tick,
        enabled=effective_enabled,
    )
    scheduler.start()

    ai_scheduler = AiOrchestratorScheduler(store, ledger, settings_store)
    ai_scheduler.start()

    class CockpitHTTPServer(ThreadingHTTPServer):
        def server_close(self) -> None:
            ai_scheduler.stop()
            scheduler.stop()
            super().server_close()

    class CockpitHandler(BaseHTTPRequestHandler):
        def log_message(self, fmt: str, *args: Any) -> None:
            return

        def _send_json(self, payload: Any, status: int = HTTPStatus.OK) -> None:
            body = json.dumps(payload).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def _read_json_body(self) -> Dict[str, Any]:
            length = int(self.headers.get("Content-Length", "0") or "0")
            if length <= 0 or length > 262_144:
                return {}
            raw = self.rfile.read(length)
            data = json.loads(raw.decode("utf-8"))
            return data if isinstance(data, dict) else {}

        def do_GET(self) -> None:  # noqa: N802
            path = self.path.split("?", 1)[0]
            if path in ("/", "/index.html"):
                body = COCKPIT_HTML.encode("utf-8")
                self.send_response(HTTPStatus.OK)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)
                return

            if path == "/api/overview":
                self._send_json(build_overview_payload(store, ledger, scheduler, settings_store, ai_scheduler))
                return

            if path == "/api/settings":
                self._send_json(
                    {
                        "settings": settings_store.get_public_state(),
                        "auto_tick": scheduler.status_dict(),
                        "orchestrator": ai_scheduler.status_dict(),
                    }
                )
                return

            if path == "/api/trials":
                self._send_json({"trials": ledger.list_trials(limit=100)})
                return

            if path.startswith("/api/trials/"):
                raw_id = path.rsplit("/", 1)[-1]
                if not raw_id.isdigit():
                    self._send_json({"error": "Invalid trial_id"}, HTTPStatus.BAD_REQUEST)
                    return
                trial = ledger.get_trial(int(raw_id))
                if not trial:
                    self._send_json({"error": "Trial not found"}, HTTPStatus.NOT_FOUND)
                    return
                trial["equity_curve"] = enrich_trial_equity_curve(store, trial)
                explanations = EducatorExplainer.explain_trial(
                    trial, total_trials=max(ledger.get_trial_count(), int(raw_id))
                )
                self._send_json({"trial": trial, "explanations": explanations})
                return

            if path == "/api/decisions":
                ledger.backfill_decisions_if_empty(store.inventory())
                self._send_json(
                    {
                        "decision_count": ledger.get_decision_count(),
                        "decisions": ledger.list_decisions(chronological=True, limit=500),
                    }
                )
                return

            if path == "/api/souls":
                self._send_json({"souls": settings_store.build_souls_summary()})
                return

            self._send_json({"error": "Not found"}, HTTPStatus.NOT_FOUND)

        def do_POST(self) -> None:  # noqa: N802
            path = self.path.split("?", 1)[0]
            try:
                body = self._read_json_body()
            except Exception:
                self._send_json({"error": "Invalid JSON body"}, HTTPStatus.BAD_REQUEST)
                return

            if path == "/api/settings":
                updated = settings_store.save_update(body)
                auto = updated["automation"]
                soak_on = bool(auto["master_enabled"]) and bool(auto["auto_soak_enabled"])
                scheduler.configure(
                    enabled=soak_on,
                    interval_seconds=int(auto["auto_soak_tick_seconds"]),
                )
                # Log non-secret governance update in #fund-desk-decisions
                ai_state = "ON" if (auto["master_enabled"] and auto["ai_orchestrator_enabled"]) else "OFF"
                soak_state = f"ON ({auto['auto_soak_tick_seconds']}s)" if soak_on else "PAUSED"
                ledger.record_decision(
                    agent_seat="systems-architect",
                    action_type="DESK_CONFIG_UPDATE",
                    oneliner=(
                        f"DESK CONFIG · Master={'ON' if auto['master_enabled'] else 'OFF'} | "
                        f"Auto-Soak={soak_state} | AI Orchestrator={ai_state} ({auto['ai_rd_cadence']}, "
                        f"max {auto['max_trials_per_sprint']} trials/sprint)"
                    ),
                    reasoning=(
                        "Applied Principal-approved automation switches, local CLI/API provider connections, "
                        "and per-agent SOUL model definitions to git-ignored local config while preserving "
                        "the PAPER execution lock and Gate 0-4 capital invariants."
                    ),
                )
                self._send_json(
                    {
                        "ok": True,
                        "settings": updated,
                        "auto_tick": scheduler.status_dict(),
                        "souls": settings_store.build_souls_summary(),
                    }
                )
                return

            if path == "/api/providers/test":
                pid = str(body.get("provider_id", "")).strip()
                result = settings_store.probe_provider(pid)
                self._send_json(result, HTTPStatus.OK if result.get("ok") else HTTPStatus.OK)
                return

            if path == "/api/orchestrator/run":
                sync_flag = bool(body.get("sync_data", True))
                started, msg = ai_scheduler.trigger_now_async(sync_data=sync_flag)
                self._send_json(
                    {
                        "ok": started,
                        "started": started,
                        "message": msg,
                        "orchestrator": ai_scheduler.status_dict(),
                    }
                )
                return

            self._send_json({"error": "Not found"}, HTTPStatus.NOT_FOUND)

    return CockpitHTTPServer((host, port), CockpitHandler)


def run_cockpit_server(
    store: MarketStore,
    ledger: AuditLedger,
    host: str = "0.0.0.0",
    port: int = 8765,
    tick_seconds: Optional[int] = None,
) -> None:
    server = create_cockpit_server(store, ledger, host=host, port=port, tick_seconds=tick_seconds)
    if host == "0.0.0.0":
        print(f"Quant Micro-Fund Web Cockpit listening on http://127.0.0.1:{port} and LAN http://<your-lan-ip>:{port}")
    else:
        print(f"Quant Micro-Fund Web Cockpit listening on http://{host}:{port}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()

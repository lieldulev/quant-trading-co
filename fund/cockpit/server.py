"""Local Loopback HTTP Server for the Micro-Fund Web Cockpit (`fund.cockpit.server`).

Implements MF-RFC-0203, Sections 3-5:
- Binds strictly to `127.0.0.1` by default.
- Exposes read-only JSON telemetry endpoints plus a safe paper/fixture walk-forward
  and soak step trigger (`/api/run-demo-cycle`) that can NEVER emit live orders.
"""
from __future__ import annotations

from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from typing import Any, Dict, List

from ..adapters.alpaca import AlpacaConfig
from ..data import MarketStore
from ..ledger import AuditLedger
from ..research import EducatorExplainer, SoakRunner, WalkForwardRunner
from ..strategies import create_strategy, list_registered_strategies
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
        "summary": "Monitors Gate 3 soak drift, runs factor attribution, and drafts `docs/retros/` RFCs.",
    },
    {
        "seat": "quant-educator",
        "title": "Quant Educator & Principal Tutor",
        "model": "Gemini 4 Carbon",
        "effort": "Medium",
        "summary": "Bridges +10% long-term investing mastery to quant math; co-signs Gate 4 Principal Comprehension.",
    },
]


def build_overview_payload(store: MarketStore, ledger: AuditLedger) -> Dict[str, Any]:
    alpaca_cfg = AlpacaConfig.from_env(live=False)
    gate_map = {g["strategy_id"]: g for g in ledger.list_strategy_gates()}
    strategies_out = []
    for s in list_registered_strategies():
        sid = s["strategy_id"]
        g_row = gate_map.get(sid) or ledger.ensure_strategy_gate(sid, s["rfc_id"], GateStage.GATE_0_RFC)
        strategies_out.append({**s, "current_gate": g_row["gate"], "gate_info": g_row})

    return {
        "fund_name": os.environ.get("FUND_NAME", "Fund Name not configured"),
        "execution_mode": os.environ.get("FUND_EXECUTION_MODE", "PAPER").upper(),
        "alpaca_paper_configured": alpaca_cfg.is_configured,
        "market_inventory": store.inventory(),
        "trial_count": ledger.get_trial_count(),
        "strategies": strategies_out,
        "trials": ledger.list_trials(limit=50),
        "fills": ledger.list_fills(limit=40),
        "nav": ledger.list_nav(limit=120),
        "souls": DESK_SOULS_SUMMARY,
    }


def create_cockpit_server(
    store: MarketStore,
    ledger: AuditLedger,
    host: str = "127.0.0.1",
    port: int = 8765,
) -> ThreadingHTTPServer:
    class CockpitHandler(BaseHTTPRequestHandler):
        def log_message(self, fmt: str, *args: Any) -> None:
            return  # Keep CLI clean

        def _send_json(self, payload: Any, status: int = HTTPStatus.OK) -> None:
            body = json.dumps(payload).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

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
                self._send_json(build_overview_payload(store, ledger))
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
                explanations = EducatorExplainer.explain_trial(
                    trial, total_trials=max(ledger.get_trial_count(), int(raw_id))
                )
                self._send_json({"trial": trial, "explanations": explanations})
                return

            if path == "/api/souls":
                self._send_json({"souls": DESK_SOULS_SUMMARY})
                return

            self._send_json({"error": "Not found"}, HTTPStatus.NOT_FOUND)

        def do_POST(self) -> None:  # noqa: N802
            path = self.path.split("?", 1)[0]
            if path == "/api/run-demo-cycle":
                wf = WalkForwardRunner(store, ledger)
                soak = SoakRunner(store, ledger)
                results = []
                for item in list_registered_strategies():
                    strat = create_strategy(item["strategy_id"], timeframe=Timeframe.D1)
                    trial = wf.run(strat, notes="Triggered from Local Web Cockpit")
                    soak_snap = soak.step(item["strategy_id"], mode=ExecutionMode.PAPER_LIVE)
                    results.append({"trial_id": trial["trial_id"], "soak": soak_snap})
                self._send_json({"ok": True, "runs": results})
                return

            self._send_json({"error": "Not found"}, HTTPStatus.NOT_FOUND)

    return ThreadingHTTPServer((host, port), CockpitHandler)


def run_cockpit_server(
    store: MarketStore,
    ledger: AuditLedger,
    host: str = "127.0.0.1",
    port: int = 8765,
) -> None:
    server = create_cockpit_server(store, ledger, host=host, port=port)
    print(f"Quant Micro-Fund Web Cockpit listening on http://{host}:{port}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()

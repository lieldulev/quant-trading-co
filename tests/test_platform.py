"""End-to-end automated tests for the Micro-Fund Platform (`fund`).

Verifies every non-negotiable invariant in MF-RFC-0002, MF-RFC-0201, MF-RFC-0202,
MF-RFC-0203, and MF-RFC-0301:
1. Point-in-time causality (`LookAheadViolationError` when `as_of` omitted; zero future leak).
2. Immutable append-only `research_trials` SQLite triggers blocking UPDATE and DELETE.
3. Alpaca Live Air-Gap (`LiveAirGapError` unless `FUND_EXECUTION_MODE=LIVE` AND `GATE_4_LIVE`),
   stale-quote rejection (`StaleMarketDataError`), and mocked order/bar payloads.
4. `RiskSentinel` Anti-Martingale veto, Half-Kelly & vol scaling, and Max Drawdown circuit breaker.
5. Purged walk-forward backtests (`etf_regime_momentum` and `etf_pairs_reversion` across `1d` & `1h`),
   `RiskAuditor` Gate 2 verdicts, `SoakRunner` forward simulation, `EducatorExplainer`, CLI, and Web Cockpit API.
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
import json
import sqlite3
import threading
import urllib.request

import pytest

from fund.adapters.alpaca import AlpacaAdapter, AlpacaConfig
from fund.ai_config import DeskSettingsStore
from fund.cli import main as cli_main
from fund.cockpit.server import create_cockpit_server
from fund.data import MarketStore, seed_synthetic_etf_universe
from fund.ledger import AuditLedger
from fund.orchestrator import SprintOrchestrator
from fund.research import EducatorExplainer, SoakRunner, WalkForwardRunner
from fund.risk import RiskConfig, RiskSentinel
from fund.strategies import create_strategy
from fund.types import (
    ExecutionMode,
    GateStage,
    LiveAirGapError,
    LookAheadViolationError,
    RiskVetoError,
    SignalIntent,
    StaleMarketDataError,
    Timeframe,
)


def test_point_in_time_store_blocks_lookahead(tmp_path):
    store = MarketStore(tmp_path / "market")
    seed_synthetic_etf_universe(store, timeframe=Timeframe.D1, n_bars=120, seed=11)

    with pytest.raises(LookAheadViolationError):
        store.get_view(["SPY"], Timeframe.D1, as_of=None)

    with pytest.raises(LookAheadViolationError):
        store.get_view(["SPY"], Timeframe.D1, as_of="")

    ts = store.list_timestamps("SPY", "1d")
    cutoff = str(ts[49])
    view = store.get_view(["SPY", "QQQ"], Timeframe.D1, as_of=cutoff)
    assert view.closes("SPY").size == 50
    assert str(view.series["SPY"].available_at[-1]) == cutoff
    assert all(str(t) <= cutoff for t in view.series["QQQ"].available_at)


def test_ledger_trials_are_append_only(tmp_path):
    ledger = AuditLedger(tmp_path / "ledger.db")
    tid = ledger.record_trial(
        {
            "strategy_id": "etf_regime_momentum",
            "rfc_id": "MF-RFC-0301",
            "timeframe": "1d",
            "data_source": "synthetic_fixture",
            "params": {"lookback": 60},
            "n_obs": 252,
            "n_trades": 20,
            "total_return": 0.12,
            "cagr": 0.12,
            "annual_vol": 0.10,
            "sharpe_period": 0.075,
            "sharpe_annual": 1.19,
            "sharpe_t_stat": 1.19,
            "expected_max_sr": 0.50,
            "deflated_sharpe": 0.80,
            "alpha_annual": 0.04,
            "beta_mkt": 0.45,
            "beta_smb": 0.01,
            "beta_hml": -0.02,
            "vol_drag_growth": 0.115,
            "max_drawdown": 0.06,
            "var_95_usd": 1100.0,
            "es_95_usd": 1380.0,
            "total_shortfall_usd": 85.0,
            "gross_total_return": 0.125,
            "equity_curve": [],
        }
    )
    assert tid == 1
    assert ledger.get_trial_count() == 1

    with sqlite3.connect(tmp_path / "ledger.db") as conn:
        with pytest.raises(sqlite3.IntegrityError, match="append-only"):
            conn.execute("DELETE FROM research_trials WHERE trial_id = 1")
        with pytest.raises(sqlite3.IntegrityError, match="append-only"):
            conn.execute("UPDATE research_trials SET sharpe_annual = 9.9 WHERE trial_id = 1")

    did = ledger.record_decision(
        agent_seat="risk-sentinel",
        action_type="AUDIT_VETO",
        oneliner="VETO Trial #1 | t-Stat=1.19 (< 2.00)",
        reasoning="Blocked promotion due to insufficient out-of-sample t-statistic.",
        strategy_id="etf_regime_momentum",
        trial_id=1,
    )
    assert did == 1
    with sqlite3.connect(tmp_path / "ledger.db") as conn:
        with pytest.raises(sqlite3.IntegrityError, match="append-only"):
            conn.execute("DELETE FROM agent_decisions WHERE decision_id = 1")
        with pytest.raises(sqlite3.IntegrityError, match="append-only"):
            conn.execute("UPDATE agent_decisions SET oneliner = 'tampered' WHERE decision_id = 1")


def test_alpaca_live_air_gap_and_stale_quote_guard(monkeypatch, tmp_path):
    dotenv = tmp_path / ".env"
    dotenv.write_text(
        "FUND_EXECUTION_MODE=PAPER\n"
        "ALPACA_LIVE_API_KEY=live_k\n"
        "ALPACA_LIVE_SECRET_KEY=live_s\n"
        "ALPACA_PAPER_API_KEY=paper_k\n"
        "ALPACA_PAPER_SECRET_KEY=paper_s\n",
        encoding="utf-8",
    )
    monkeypatch.delenv("FUND_EXECUTION_MODE", raising=False)

    # 1. Blocked when FUND_EXECUTION_MODE != LIVE
    with pytest.raises(LiveAirGapError, match="FUND_EXECUTION_MODE"):
        AlpacaConfig.from_env(
            live=True,
            strategy_gate=GateStage.GATE_4_LIVE,
            dotenv_path=str(dotenv),
        )

    # 2. Blocked when strategy gate != GATE_4_LIVE even if env says LIVE
    monkeypatch.setenv("FUND_EXECUTION_MODE", "LIVE")
    with pytest.raises(LiveAirGapError, match="GATE_4_LIVE"):
        AlpacaConfig.from_env(
            live=True,
            strategy_gate=GateStage.GATE_3_SIM_SOAK,
            dotenv_path=str(dotenv),
        )

    # 3. Succeeds only when BOTH locks clear
    live_cfg = AlpacaConfig.from_env(
        live=True,
        strategy_gate=GateStage.GATE_4_LIVE,
        dotenv_path=str(dotenv),
    )
    assert live_cfg.is_live is True

    # 4. Stale quote rejection
    now = datetime(2026, 12, 10, 16, 0, 0, tzinfo=timezone.utc)
    stale_ts = (now - timedelta(minutes=25)).strftime("%Y-%m-%dT%H:%M:%SZ")

    def fake_transport(method, url, headers, body):
        return {"quotes": {"SPY": {"t": stale_ts, "bp": 500.0, "ap": 500.05, "bs": 10, "as": 10}}}

    paper_cfg = AlpacaConfig.from_env(live=False, dotenv_path=str(dotenv))
    adapter = AlpacaAdapter(paper_cfg, transport=fake_transport)
    with pytest.raises(StaleMarketDataError):
        adapter.fetch_latest_quotes(["SPY"], now_utc=now)


def test_risk_sentinel_anti_martingale_and_drawdown_breaker(tmp_path):
    store = MarketStore(tmp_path / "market")
    seed_synthetic_etf_universe(store, timeframe=Timeframe.D1, n_bars=90, seed=5)
    ts = store.list_timestamps("SPY", "1d")
    view = store.get_view(["SPY", "TLT"], Timeframe.D1, as_of=str(ts[-1]))

    sentinel = RiskSentinel(RiskConfig(max_drawdown_limit=0.10, strict_anti_martingale=True))

    # Establish baseline weight, then 3 losses, then try to double down -> VETO!
    first = sentinel.approve_and_size(
        SignalIntent("demo", str(ts[-1]), {"SPY": 0.30}),
        view,
        equity=100_000.0,
        equity_history=[100_000.0],
    )
    assert not first.halted
    for _ in range(3):
        sentinel.update_realized_return(-0.01)

    with pytest.raises(RiskVetoError, match="Anti-Martingale"):
        sentinel.approve_and_size(
            SignalIntent("demo", str(ts[-1]), {"SPY": 0.60}),
            view,
            equity=97_000.0,
            equity_history=[100_000.0, 99_000.0, 98_000.0],
        )

    # Max drawdown circuit breaker flattens approved weights to {}
    halted_target = sentinel.approve_and_size(
        SignalIntent("demo", str(ts[-1]), {"SPY": 0.30}),
        view,
        equity=88_000.0,
        equity_history=[100_000.0, 102_000.0, 90_000.0],
    )
    assert halted_target.halted is True
    assert halted_target.approved_weights == {}


def test_red_team_b1_to_b5_regressions(monkeypatch, tmp_path):
    """Regression suite verifying Risk Sentinel Red-Team findings B1 through B5."""
    store = MarketStore(tmp_path / "market")
    ledger = AuditLedger(tmp_path / "ledger.db")
    seed_synthetic_etf_universe(store, timeframe=Timeframe.D1, n_bars=250, seed=42)
    seed_synthetic_etf_universe(store, timeframe=Timeframe.M15, n_bars=120, seed=42)

    # B2: Timezone-offset `as_of` MUST normalize to UTC and NOT leak future UTC bars
    ts_d1 = store.list_timestamps("SPY", "1d")
    bar_10 = str(ts_d1[10])  # e.g. 2022-01-17T21:00:00Z
    date_part = bar_10[:10]
    # 21:30+02:00 == 19:30Z (90 minutes BEFORE 21:00Z close!) -> MUST NOT include bar_10!
    view_early = store.get_view(["SPY"], Timeframe.D1, as_of=f"{date_part}T21:30:00+02:00")
    assert view_early.closes("SPY").size == 10
    # Naive timestamp without timezone MUST fail closed
    with pytest.raises(LookAheadViolationError):
        store.get_view(["SPY"], Timeframe.D1, as_of=f"{date_part}T21:00:00")

    # B3: Intraday 15m GARCH annual vol scaling (~15-16%, NOT 70%) + Zero-floor Kelly + ES_95 breaker
    s_15m = RiskSentinel(RiskConfig(assumed_expected_excess=0.0))
    v_15m = store.get_view(["SPY"], Timeframe.M15, as_of=str(store.list_timestamps("SPY", "15m")[-1]))
    zero_kelly = s_15m.approve_and_size(
        SignalIntent("m15", v_15m.as_of, {"SPY": 0.50}),
        v_15m,
        equity=100_000.0,
        equity_history=[100_000.0],
        timeframe=Timeframe.M15,
    )
    assert zero_kelly.kelly_cap == 0.0
    assert zero_kelly.approved_weights == {}
    assert 0.08 < zero_kelly.garch_annual_vol < 0.25

    s_es = RiskSentinel(RiskConfig(es_circuit_breaker_multiple=1.5))
    sized = s_es.approve_and_size(
        SignalIntent("es_test", v_15m.as_of, {"SPY": 0.40}),
        v_15m,
        equity=100_000.0,
        equity_history=[100_000.0],
        timeframe=Timeframe.D1,
    )
    assert not sized.halted
    s_es.update_realized_return(-0.08, timeframe=Timeframe.D1)  # Massive -8% crash day > 1.5x ES_95
    after_crash = s_es.approve_and_size(
        SignalIntent("es_test", v_15m.as_of, {"SPY": 0.40}),
        v_15m,
        equity=92_000.0,
        equity_history=[100_000.0],
        timeframe=Timeframe.D1,
    )
    assert after_crash.halted is True and "ES_95" in after_crash.halt_reason

    # B1: SoakRunner MUST preserve exact share quantities and realize mark-to-market P&L on crashes
    soak = SoakRunner(store, ledger)
    step1 = soak.step("etf_regime_momentum", mode=ExecutionMode.PAPER_LIVE)
    held_syms = list(step1["shares"].keys())
    assert len(held_syms) >= 1
    # Crash all held quotes by -20%
    crashed_quotes = {}
    latest_v = store.get_view(
        create_strategy("etf_regime_momentum").symbols,
        Timeframe.D1,
        as_of=str(ts_d1[-1]),
    )
    for sym in create_strategy("etf_regime_momentum").symbols:
        q = latest_v.latest_quote(sym)
        mult = 0.80 if sym in held_syms else 1.0
        crashed_quotes[sym] = type(q)(
            symbol=sym,
            timestamp=q.timestamp,
            bid=q.bid * mult,
            ask=q.ask * mult,
            bid_size=q.bid_size,
            ask_size=q.ask_size,
        )
    step2 = soak.step(
        "etf_regime_momentum",
        mode=ExecutionMode.PAPER_LIVE,
        quotes_override=crashed_quotes,
    )
    assert step2["pre_trade_mtm_equity"] < step1["equity"] - 500.0

    # B3/H3: Constructor Air-Gap on AlpacaConfig
    monkeypatch.delenv("FUND_EXECUTION_MODE", raising=False)
    with pytest.raises(LiveAirGapError):
        AlpacaConfig(api_key="k", secret_key="s", is_live=True)


def test_end_to_end_walk_forward_soak_cli_and_cockpit(tmp_path):
    data_dir = str(tmp_path / "market")
    db_path = str(tmp_path / "ledger.db")

    # Sync both 1d and 1h fixtures via CLI
    assert cli_main(["--data-dir", data_dir, "--db", db_path, "data", "sync", "--timeframe", "1d", "--bars", "760"]) == 0
    assert cli_main(["--data-dir", data_dir, "--db", db_path, "data", "sync", "--timeframe", "1h", "--bars", "520"]) == 0

    # Backtest both Gate 0 strategies on 1d + intraday 1h check
    assert cli_main(["--data-dir", data_dir, "--db", db_path, "backtest", "all", "--timeframe", "1d"]) == 0
    assert cli_main(["--data-dir", data_dir, "--db", db_path, "backtest", "etf_pairs_reversion", "--timeframe", "1h"]) == 0

    # Run Gate 3 paper_live soak tick + explain + log + retro
    assert cli_main(["--data-dir", data_dir, "--db", db_path, "soak", "step", "--strategy", "all"]) == 0
    assert cli_main(["--data-dir", data_dir, "--db", db_path, "explain", "1"]) == 0
    assert cli_main(["--data-dir", data_dir, "--db", db_path, "log", "--limit", "10"]) == 0
    retro_file = tmp_path / "rfc-0401-test-retro.md"
    assert cli_main(["--data-dir", data_dir, "--db", db_path, "retro", "--output", str(retro_file)]) == 0
    assert retro_file.exists()

    # Probe Web Cockpit HTTP API on ephemeral loopback port
    store = MarketStore(data_dir)
    ledger = AuditLedger(db_path)
    assert ledger.get_trial_count() == 6

    t1 = ledger.get_trial(1)
    assert t1 is not None
    cards = EducatorExplainer.explain_trial(t1, total_trials=6)
    assert len(cards) == 3

    server = create_cockpit_server(
        store,
        ledger,
        host="127.0.0.1",
        port=0,
        tick_seconds=30,
        settings_path=str(tmp_path / "desk_settings.json"),
        dotenv_path=str(tmp_path / ".env"),
    )
    port = server.server_address[1]
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{port}/api/overview", timeout=5) as resp:
            ov = json.loads(resp.read().decode("utf-8"))
            assert ov["trial_count"] == 6
            assert ov["decision_count"] >= 15
            assert len(ov["decisions"]) >= 15
            seats_seen = {d["agent_seat"] for d in ov["decisions"]}
            assert {"systems-architect", "cio-orchestrator", "alpha-researcher", "risk-sentinel", "execution-trader", "performance-analyst", "quant-educator"}.issubset(seats_seen)
            assert len(ov["souls"]) == 7
            assert ov["auto_tick"]["enabled"] is True
            assert ov["auto_tick"]["interval_seconds"] == 30
            assert "orchestrator" in ov and ov["orchestrator"]["running"] is False
            assert "settings" in ov and "presets" in ov["settings"]
            sched = ov["settings"]["orchestrator_schedule"]
            assert sched["next_run_at"].endswith("Z") and sched["next_run_in_seconds"] >= 0
            assert {"antigravity_cli", "claude_code_cli", "gemini_api", "claude_api", "openai_api"}.issubset(
                set(ov["settings"]["providers"].keys())
            )
        # Toggle automation OFF, store masked OpenAI key, and switch Risk Sentinel to OpenAI o3
        post_payload = json.dumps(
            {
                "automation": {"master_enabled": False, "auto_soak_enabled": True, "auto_soak_tick_seconds": 45},
                "providers": {"openai_api": {"enabled": True, "api_key": "sk-test-secret-9876"}},
                "agents": {"risk-sentinel": {"provider": "openai_api", "model": "o3", "effort": "High"}},
            }
        ).encode("utf-8")
        req = urllib.request.Request(
            f"http://127.0.0.1:{port}/api/settings",
            data=post_payload,
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=5) as resp:
            upd = json.loads(resp.read().decode("utf-8"))
            assert upd["ok"] is True
            assert upd["auto_tick"]["enabled"] is False
            openai_p = upd["settings"]["providers"]["openai_api"]
            assert openai_p["api_key_configured"] is True
            assert openai_p["api_key_hint"] == "••••9876"
            assert "sk-test-secret-9876" not in json.dumps(upd)
            risk_soul = [s for s in upd["souls"] if s["seat"] == "risk-sentinel"][0]
            assert risk_soul["model"] == "o3" and risk_soul["provider"] == "openai_api"
        # Probe local CLI endpoint cleanly
        probe_req = urllib.request.Request(
            f"http://127.0.0.1:{port}/api/providers/test",
            data=json.dumps({"provider_id": "claude_code_cli"}).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(probe_req, timeout=5) as resp:
            probe = json.loads(resp.read().decode("utf-8"))
            assert probe["provider_id"] == "claude_code_cli" and "detail" in probe
        with urllib.request.urlopen(f"http://127.0.0.1:{port}/api/decisions", timeout=5) as resp:
            dec_payload = json.loads(resp.read().decode("utf-8"))
            assert dec_payload["decision_count"] >= 15
            assert dec_payload["decisions"][0]["decision_id"] < dec_payload["decisions"][-1]["decision_id"]
        with urllib.request.urlopen(f"http://127.0.0.1:{port}/api/trials/1", timeout=5) as resp:
            detail = json.loads(resp.read().decode("utf-8"))
            assert detail["trial"]["trial_id"] == 1
            assert len(detail["explanations"]) == 3
            curve = detail["trial"]["equity_curve"]
            assert len(curve) > 5
            assert "dd" in curve[0] and "spy" in curve[0] and "friction_usd" in curve[0]
            assert "stress" in curve[0] and "halt" in curve[0]
        with urllib.request.urlopen(f"http://127.0.0.1:{port}/", timeout=5) as resp:
            html = resp.read().decode("utf-8")
            assert "Desk" in html
            assert "Chat" in html
            assert "Learn" in html
            assert "Setup" in html
            assert "cfg-master-enabled" in html and "agent-routing-tbody" in html
            assert "cfg-ai-next-run" in html and "Timestamp (Local)" in html
            assert "btn-run-sprint-now" in html
            assert "range-preset-bar" in html and "ymode-bar" in html
            assert "fund-desk-decisions" in html
            assert "chat-avatar" in html and "chat-bubble" in html
            assert "Run Walk-Forward" not in html
            assert "HELP_TOPICS" in html and "GLOSSARY" in html
    finally:
        server.shutdown()
        server.server_close()

    # Verify Plane 2 SprintOrchestrator runs bounded novel trials and logs decisions cleanly
    s_store = DeskSettingsStore(
        settings_path=tmp_path / "sprint_settings.json",
        dotenv_path=tmp_path / ".env",
    )
    s_store.save_update({"automation": {"max_trials_per_sprint": 1}})
    sprint_res = SprintOrchestrator(store, ledger, s_store).run_sprint(trigger="test", sync_data=False)
    assert sprint_res["ok"] is True
    assert len(sprint_res["trials_run"]) == 1
    assert ledger.get_trial_count() == 7
    decs = ledger.list_decisions(chronological=False, limit=15)
    actions = {d["action_type"] for d in decs}
    assert "SPRINT_LAUNCH" in actions and "SPRINT_SUMMARY" in actions

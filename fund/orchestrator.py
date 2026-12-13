"""Plane 2 Autonomous AI Desk Orchestrator & R&D Sprint Runner (`fund.orchestrator`).

Implements MF-RFC-0203 v1.6:
- Executes scheduled post-close R&D sprints (`Mon–Fri 16:15 ET` for `daily`,
  `Fridays 16:30 ET` for `weekly`) and on-demand `Run Sprint Now` triggers.
- 4-stage governed pipeline (every decision logged to `agent_decisions` / `Chat`):
  1. `systems-architect`: Syncs latest completed `1d` bars from Alpaca (if configured).
  2. `cio-orchestrator` / `alpha-researcher`: Calls configured Tab 4 AI provider
     (`gemini_api`, `claude_api`, `openai_api`, `claude_code_cli`, or headless `agy`)
     to propose up to `max_trials_per_sprint` bounded, non-duplicate strategy hypotheses;
     falls back cleanly to a deterministic candidate planner if no headless CLI or API key
     is configured.
  3. `alpha-researcher` / `risk-sentinel` / `quant-educator`: Runs purged walk-forward
     backtests (`WalkForwardRunner`), increments `TRIALS N`, and runs 6-point Gate 2 audits.
  4. `performance-analyst`: Posts sprint wrap-up summary (and Friday retro status).
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
import re
import subprocess
import threading
from typing import Any, Dict, List, Optional, Tuple
import urllib.error
import urllib.request

from .adapters.alpaca import AlpacaAdapter, AlpacaConfig
from .ai_config import DeskSettingsStore, PROVIDER_CATALOG, _us_eastern_tz
from .data import DEFAULT_ETF_UNIVERSE, MarketStore
from .ledger import AuditLedger
from .research import WalkForwardRunner
from .strategies import create_strategy
from .types import Timeframe


def _utc_now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _extract_json_array(text: str) -> Optional[List[Dict[str, Any]]]:
    """Extract the first valid JSON list of candidate dicts from an LLM reply."""
    if not text:
        return None
    cleaned = text.strip()
    fence = re.search(r"```(?:json)?\s*(\[[\s\S]*?\])\s*```", cleaned)
    if fence:
        cleaned = fence.group(1)
    else:
        start = cleaned.find("[")
        end = cleaned.rfind("]")
        if start != -1 and end > start:
            cleaned = cleaned[start : end + 1]
    try:
        parsed = json.loads(cleaned)
        if isinstance(parsed, list):
            return [x for x in parsed if isinstance(x, dict)]
    except Exception:
        return None
    return None


def invoke_configured_llm(
    seat: str,
    prompt: str,
    settings_store: DeskSettingsStore,
    timeout_seconds: int = 25,
) -> Tuple[Optional[str], str]:
    """Call the configured AI provider for `seat`. Returns `(reply_text_or_None, status_note)`."""
    raw = settings_store.load_raw()
    env_map = settings_store._read_env_map()
    seat_cfg = raw["agents"].get(seat, {"provider": "antigravity_cli", "model": "Gemini 4 Carbon", "effort": "High"})
    pid = str(seat_cfg.get("provider", "antigravity_cli"))
    model = str(seat_cfg.get("model", ""))
    spec = PROVIDER_CATALOG.get(pid)
    if not spec:
        return None, f"Unknown provider '{pid}'; using deterministic R&D planner."

    if spec["kind"] == "local_cli":
        resolved = settings_store._resolve_cli_binary(pid, raw, env_map)
        if not resolved:
            return None, f"{spec['label']} binary not found on PATH; using deterministic R&D planner."
        if Path(resolved).name.lower() == "antigravity.exe":
            return (
                None,
                "Antigravity Desktop GUI detected (no headless `agy` CLI on PATH); using deterministic R&D planner.",
            )
        cmd = [resolved, "-p", prompt]
        if pid == "claude_code_cli":
            cmd.extend(["--output-format", "text"])
        try:
            proc = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                timeout=timeout_seconds,
                check=False,
            )
            if proc.returncode == 0 and proc.stdout.strip():
                return proc.stdout.strip(), f"Live {spec['label']} ({model})"
            err = (proc.stderr or proc.stdout or f"exit {proc.returncode}").strip()[:120]
            return None, f"{spec['label']} returned error ({err}); using deterministic R&D planner."
        except Exception as exc:
            return None, f"{spec['label']} invocation failed ({exc}); using deterministic R&D planner."

    # Cloud API invocation
    api_key = str(env_map.get(spec["env_key"], "") or "").strip()
    if not api_key:
        return None, f"{spec['env_key']} not configured in .env; using deterministic R&D planner."

    try:
        if pid == "gemini_api":
            api_model = model if model.startswith("gemini-") else "gemini-2.5-pro"
            url = f"https://generativelanguage.googleapis.com/v1beta/models/{api_model}:generateContent?key={api_key}"
            body = json.dumps({"contents": [{"parts": [{"text": prompt}]}]}).encode("utf-8")
            req = urllib.request.Request(url, data=body, headers={"Content-Type": "application/json"}, method="POST")
            with urllib.request.urlopen(req, timeout=timeout_seconds) as resp:
                data = json.loads(resp.read().decode("utf-8"))
                parts = data.get("candidates", [{}])[0].get("content", {}).get("parts", [])
                text = "".join(str(p.get("text", "")) for p in parts).strip()
                return (text or None), f"Live Google Gemini API ({api_model})"

        if pid == "claude_api":
            url = "https://api.anthropic.com/v1/messages"
            body = json.dumps(
                {
                    "model": model or "claude-sonnet-4-6",
                    "max_tokens": 700,
                    "messages": [{"role": "user", "content": prompt}],
                }
            ).encode("utf-8")
            req = urllib.request.Request(
                url,
                data=body,
                headers={
                    "Content-Type": "application/json",
                    "x-api-key": api_key,
                    "anthropic-version": "2023-06-01",
                },
                method="POST",
            )
            with urllib.request.urlopen(req, timeout=timeout_seconds) as resp:
                data = json.loads(resp.read().decode("utf-8"))
                blocks = data.get("content", [])
                text = "".join(str(b.get("text", "")) for b in blocks if b.get("type") == "text").strip()
                return (text or None), f"Live Anthropic Claude API ({model})"

        if pid == "openai_api":
            url = "https://api.openai.com/v1/chat/completions"
            body = json.dumps(
                {
                    "model": model or "gpt-5.4",
                    "messages": [{"role": "user", "content": prompt}],
                }
            ).encode("utf-8")
            req = urllib.request.Request(
                url,
                data=body,
                headers={
                    "Content-Type": "application/json",
                    "Authorization": f"Bearer {api_key}",
                },
                method="POST",
            )
            with urllib.request.urlopen(req, timeout=timeout_seconds) as resp:
                data = json.loads(resp.read().decode("utf-8"))
                text = str(data.get("choices", [{}])[0].get("message", {}).get("content", "")).strip()
                return (text or None), f"Live OpenAI API ({model})"
    except Exception as exc:
        return None, f"{spec['label']} call failed ({exc}); using deterministic R&D planner."

    return None, "No active LLM provider; using deterministic R&D planner."


def _sanitize_candidate(
    raw: Dict[str, Any],
    available_symbols: List[str],
) -> Optional[Tuple[str, Dict[str, Any], str]]:
    """Clamp and validate a proposed strategy candidate to safe parameter bounds."""
    sid = str(raw.get("strategy_id", "")).strip()
    params_in = raw.get("params") if isinstance(raw.get("params"), dict) else {}
    rationale = str(raw.get("rationale", "Bounded parameter hypothesis from R&D sprint.")).strip()[:280]
    avail_set = {s.upper() for s in available_symbols}

    if sid == "etf_regime_momentum":
        try:
            lookback = max(20, min(120, int(params_in.get("lookback", 60))))
            top_k = max(1, min(5, int(params_in.get("top_k", 3))))
            stress_th = round(max(0.40, min(0.85, float(params_in.get("stress_threshold", 0.60)))), 2)
        except (TypeError, ValueError):
            return None
        return (
            sid,
            {"lookback": lookback, "top_k": top_k, "stress_threshold": stress_th},
            rationale,
        )

    if sid == "etf_pairs_reversion":
        pair_a = str(params_in.get("pair_a", "XLK")).upper()
        pair_b = str(params_in.get("pair_b", "QQQ")).upper()
        if pair_a == pair_b or pair_a not in avail_set or pair_b not in avail_set:
            return None
        try:
            entry_z = round(max(1.20, min(2.50, float(params_in.get("entry_z", 1.75)))), 2)
            exit_z = round(max(0.10, min(0.75, float(params_in.get("exit_z", 0.35)))), 2)
            stop_z = round(max(2.75, min(4.50, float(params_in.get("stop_z", 3.50)))), 2)
            gross_t = round(max(0.40, min(0.90, float(params_in.get("gross_target", 0.80)))), 2)
        except (TypeError, ValueError):
            return None
        return (
            sid,
            {
                "pair_a": pair_a,
                "pair_b": pair_b,
                "entry_z": entry_z,
                "exit_z": exit_z,
                "stop_z": stop_z,
                "gross_target": gross_t,
            },
            rationale,
        )

    if sid == "pca_stat_arb":
        try:
            n_factors = max(1, min(3, int(params_in.get("n_factors", 2))))
            entry_z = round(max(1.10, min(2.40, float(params_in.get("entry_z", 1.50)))), 2)
            exit_z = round(max(0.10, min(0.70, float(params_in.get("exit_z", 0.35)))), 2)
            lookback = max(15, min(60, int(params_in.get("lookback", 30))))
        except (TypeError, ValueError):
            return None
        return (
            sid,
            {"n_factors": n_factors, "entry_z": entry_z, "exit_z": exit_z, "lookback": lookback},
            rationale,
        )

    if sid == "crisis_alpha_cta":
        try:
            fast_win = max(10, min(35, int(params_in.get("fast_win", 20))))
            med_win = max(fast_win + 5, min(80, int(params_in.get("med_win", 55))))
            slow_win = max(med_win + 10, min(180, int(params_in.get("slow_win", 120))))
            deadband = round(max(0.05, min(0.35, float(params_in.get("deadband", 0.15)))), 2)
        except (TypeError, ValueError):
            return None
        return (
            sid,
            {"fast_win": fast_win, "med_win": med_win, "slow_win": slow_win, "deadband": deadband},
            rationale,
        )

    if sid == "rebalance_flow_harvester":
        try:
            drift_th = round(max(0.015, min(0.060, float(params_in.get("drift_threshold", 0.025)))), 3)
            rebal_day = max(16, min(20, int(params_in.get("rebal_start_day", 18))))
            tom_days = max(1, min(5, int(params_in.get("tom_days", 3))))
        except (TypeError, ValueError):
            return None
        return (
            sid,
            {"drift_threshold": drift_th, "rebal_start_day": rebal_day, "tom_days": tom_days},
            rationale,
        )

    return None


# Curated fallback hypothesis backlog exploring distinct ETF pairs & regime horizons
_DETERMINISTIC_BACKLOG: List[Dict[str, Any]] = [
    {
        "strategy_id": "pca_stat_arb",
        "params": {"n_factors": 2, "entry_z": 1.50, "exit_z": 0.35, "lookback": 30},
        "rationale": "Baseline 2-factor PCA eigen-portfolio stat-arb across 10 US sector/style ETFs.",
    },
    {
        "strategy_id": "crisis_alpha_cta",
        "params": {"fast_win": 20, "med_win": 55, "slow_win": 120, "deadband": 0.15},
        "rationale": "Baseline 20/55/120d long/short cross-asset CTA across Equities, Bonds, Gold, Commodities, and USD.",
    },
    {
        "strategy_id": "rebalance_flow_harvester",
        "params": {"drift_threshold": 0.025, "rebal_start_day": 18, "tom_days": 3},
        "rationale": "Baseline month-end 60/40 pension drift + turn-of-month payroll inflow harvester.",
    },
    {
        "strategy_id": "etf_pairs_reversion",
        "params": {"pair_a": "IVE", "pair_b": "IVW", "entry_z": 1.60, "exit_z": 0.30, "stop_z": 3.50, "gross_target": 0.80},
        "rationale": "Test S&P 500 Value (IVE) vs Growth (IVW) mean reversion to replace non-cointegrated XLK/QQQ.",
    },
    {
        "strategy_id": "etf_regime_momentum",
        "params": {"lookback": 90, "top_k": 2, "stress_threshold": 0.55},
        "rationale": "Lengthen trend lookback to 90d with tighter HMM stress threshold (0.55) to reduce whipsaw turnover.",
    },
    {
        "strategy_id": "etf_pairs_reversion",
        "params": {"pair_a": "SPY", "pair_b": "IWM", "entry_z": 1.75, "exit_z": 0.35, "stop_z": 3.50, "gross_target": 0.80},
        "rationale": "Test Large-Cap (SPY) vs Small-Cap (IWM) cyclical spread for out-of-sample ADF stationarity.",
    },
    {
        "strategy_id": "etf_regime_momentum",
        "params": {"lookback": 40, "top_k": 3, "stress_threshold": 0.50},
        "rationale": "Test faster 40d momentum rotation with conservative 0.50 HMM stress exit to protect against equity/bond shocks.",
    },
    {
        "strategy_id": "etf_pairs_reversion",
        "params": {"pair_a": "XLK", "pair_b": "SPY", "entry_z": 1.75, "exit_z": 0.35, "stop_z": 3.50, "gross_target": 0.80},
        "rationale": "Test Tech Sector (XLK) vs Broad Market (SPY) relative-value spread under ADF & half-life gates.",
    },
    {
        "strategy_id": "etf_regime_momentum",
        "params": {"lookback": 120, "top_k": 2, "stress_threshold": 0.65},
        "rationale": "Test medium-term 120d cross-asset momentum concentrating on top 2 calm-regime ETF leaders.",
    },
]


class SprintOrchestrator:
    """Executes one governed 4-stage Plane 2 R&D Sprint."""

    def __init__(
        self,
        store: MarketStore,
        ledger: AuditLedger,
        settings_store: DeskSettingsStore,
    ) -> None:
        self.store = store
        self.ledger = ledger
        self.settings_store = settings_store

    def _sync_market_data_if_configured(self) -> str:
        alpaca_cfg = AlpacaConfig.from_env(live=False)
        if not alpaca_cfg.is_configured:
            return "Offline market store (Alpaca keys not set)"
        try:
            adapter = AlpacaAdapter(alpaca_cfg)
            series_map = adapter.fetch_historical_bars(
                symbols=list(DEFAULT_ETF_UNIVERSE),
                timeframe=Timeframe.D1,
                start_iso="2021-01-01T00:00:00Z",
            )
            for ser in series_map.values():
                self.store.write_series(ser)
            sample = next(iter(series_map.values()), None)
            bars_n = sample.size if sample else 0
            last_ts = str(sample.available_at[-1]) if (sample and sample.size) else ""
            self.ledger.record_decision(
                agent_seat="systems-architect",
                action_type="DATA_SYNC",
                oneliner=(
                    f"SPRINT DATA SYNC · alpaca_{alpaca_cfg.data_feed} (1d) | Refreshed {len(series_map)} US ETFs "
                    f"({bars_n} bars/symbol through {last_ts})"
                ),
                reasoning=(
                    "Synced the latest finalized US market close bars from Alpaca before launching the Plane 2 "
                    "R&D sprint so walk-forward folds reflect up-to-date settled market history."
                ),
            )
            return f"Synced {len(series_map)} ETFs ({bars_n} bars)"
        except Exception as exc:
            self.ledger.record_decision(
                agent_seat="systems-architect",
                action_type="DATA_SYNC_SKIP",
                oneliner=f"SPRINT DATA SYNC · Kept local store (Alpaca sync skipped: {str(exc)[:90]})",
                reasoning=(
                    "Proceeding with the verified local point-in-time market store because the live Alpaca "
                    "bar refresh was unavailable during this sprint."
                ),
            )
            return "Used cached local store (Alpaca sync skipped)"

    def _existing_signatures(self) -> set[Tuple[str, str]]:
        sigs: set[Tuple[str, str]] = set()
        for t in self.ledger.list_trials(limit=250):
            params_norm = json.dumps(t.get("params", {}), sort_keys=True)
            sigs.add((str(t.get("strategy_id", "")), params_norm))
        return sigs

    def _propose_candidates(
        self,
        max_trials: int,
        available_symbols: List[str],
    ) -> Tuple[List[Tuple[str, Dict[str, Any], str]], str]:
        existing = self._existing_signatures()
        recent_trials = self.ledger.list_trials(limit=6)
        recent_digest = [
            {
                "trial_id": t["trial_id"],
                "strategy_id": t["strategy_id"],
                "params": t["params"],
                "sharpe": round(float(t["sharpe_annual"]), 2),
                "t_stat": round(float(t["sharpe_t_stat"]), 2),
                "alpha": round(float(t["alpha_annual"]), 4),
                "max_dd": round(float(t["max_drawdown"]), 4),
                "verdict": t.get("audit_verdict", "VETO"),
            }
            for t in recent_trials
        ]

        prompt = (
            "You are alpha-researcher for a US ETF quant micro-fund. "
            f"Available 1d ETF symbols: {available_symbols}. "
            f"Recent trials: {json.dumps(recent_digest)}. "
            f"Propose up to {max_trials} NEW (untested) parameter combinations as a strict JSON array of objects: "
            '[{"strategy_id":"etf_regime_momentum"|"etf_pairs_reversion","params":{...},"rationale":"..."}]. '
            "Allowed params: etf_regime_momentum -> lookback (20..120), top_k (1..5), stress_threshold (0.40..0.85); "
            "etf_pairs_reversion -> pair_a, pair_b, entry_z (1.2..2.5), exit_z (0.1..0.75), stop_z (2.75..4.5), gross_target (0.4..0.9). "
            "Respond ONLY with the JSON array."
        )

        llm_reply, planner_note = invoke_configured_llm("alpha-researcher", prompt, self.settings_store)
        candidates: List[Tuple[str, Dict[str, Any], str]] = []

        if llm_reply:
            parsed = _extract_json_array(llm_reply)
            if parsed:
                for item in parsed:
                    san = _sanitize_candidate(item, available_symbols)
                    if not san:
                        continue
                    sid, prm, rat = san
                    sig = (sid, json.dumps(prm, sort_keys=True))
                    if sig not in existing:
                        existing.add(sig)
                        candidates.append((sid, prm, rat))
                    if len(candidates) >= max_trials:
                        break
                if candidates:
                    return candidates, planner_note

        # Deterministic bounded backlog fallback (guarantees zero wasted duplicate trials)
        for item in _DETERMINISTIC_BACKLOG:
            if len(candidates) >= max_trials:
                break
            san = _sanitize_candidate(item, available_symbols)
            if not san:
                continue
            sid, prm, rat = san
            sig = (sid, json.dumps(prm, sort_keys=True))
            if sig not in existing:
                existing.add(sig)
                candidates.append((sid, prm, rat))

        return candidates, planner_note

    def run_sprint(self, trigger: str = "scheduled", sync_data: bool = True) -> Dict[str, Any]:
        settings = self.settings_store.load_raw()
        auto = settings["automation"]
        max_trials = max(1, min(10, int(auto.get("max_trials_per_sprint", 3))))

        sync_note = self._sync_market_data_if_configured() if sync_data else "Skipped (local store)"
        avail_syms: List[str] = []
        for row in self.store.inventory():
            if isinstance(row, dict) and str(row.get("timeframe", "")) == "1d":
                avail_syms.extend(str(s).upper() for s in (row.get("symbols") or []))
        avail_syms = sorted(set(avail_syms))
        if not avail_syms:
            return {
                "ok": False,
                "trigger": trigger,
                "trials_run": [],
                "summary": "No 1d market data in store; run `fund data sync` first.",
                "planner_mode": "none",
            }

        candidates, planner_note = self._propose_candidates(max_trials=max_trials, available_symbols=avail_syms)

        self.ledger.record_decision(
            agent_seat="cio-orchestrator",
            action_type="SPRINT_LAUNCH",
            oneliner=(
                f"R&D SPRINT ({trigger.upper()}) · Budget={max_trials} trials | Selected={len(candidates)} novel "
                f"hypotheses | Planner={planner_note}"
            ),
            reasoning=(
                f"Initiated a bounded Plane 2 R&D sprint ({sync_note}) capped at {max_trials} novel hypotheses "
                "to protect the cumulative Trial Counter N and Deflated Sharpe hurdle against data-snooping inflation."
            ),
        )

        if not candidates:
            self.ledger.record_decision(
                agent_seat="performance-analyst",
                action_type="SPRINT_SUMMARY",
                oneliner="R&D SPRINT COMPLETE · 0 new trials (all bounded backlog candidates already evaluated in ledger)",
                reasoning=(
                    "Skipped duplicate walk-forward runs to preserve Deflated Sharpe statistical power. "
                    "Add new ETF pairs or connect a live AI API provider in Setup to generate fresh strategy hypotheses."
                ),
            )
            return {
                "ok": True,
                "trigger": trigger,
                "trials_run": [],
                "summary": "0 new trials (backlog exhausted; connect an AI API key for open-ended proposals).",
                "planner_mode": planner_note,
            }

        runner = WalkForwardRunner(self.store, self.ledger)
        executed: List[Dict[str, Any]] = []
        passed_n = 0
        for sid, params, rationale in candidates:
            strat = create_strategy(sid, timeframe=Timeframe.D1, **params)
            trial = runner.run(strat, initial_capital=100_000.0, notes=f"Plane 2 Sprint ({trigger}): {rationale}")
            verdict = (trial.get("latest_audit") or {}).get("verdict", "VETO")
            if verdict == "PASS":
                passed_n += 1
            executed.append(
                {
                    "trial_id": trial["trial_id"],
                    "strategy_id": sid,
                    "sharpe": round(float(trial["sharpe_annual"]), 2),
                    "alpha": round(float(trial["alpha_annual"]), 4),
                    "verdict": verdict,
                }
            )

        best = max(executed, key=lambda x: x["sharpe"])
        now_et = datetime.now(timezone.utc).astimezone(_us_eastern_tz(datetime.now(timezone.utc)))
        retro_note = (
            " | Friday Weekly Retro Ready"
            if (now_et.weekday() == 4 and auto.get("ai_weekly_retro_enabled", True))
            else ""
        )
        summary_line = (
            f"Ran {len(executed)} trials ({passed_n} PASS / {len(executed) - passed_n} VETO) · "
            f"Best: Trial #{best['trial_id']} ({best['strategy_id']}, SR={best['sharpe']:.2f}){retro_note}"
        )

        self.ledger.record_decision(
            agent_seat="performance-analyst",
            action_type="SPRINT_SUMMARY",
            oneliner=f"R&D SPRINT COMPLETE ({trigger.upper()}) · {summary_line}",
            reasoning=(
                "Completed purged walk-forward validation and independent Risk Sentinel Gate 2 audits across all "
                "sprint candidates. Every trial was permanently logged to TRIALS N with full friction and factor attribution."
            ),
            trial_id=best["trial_id"],
            strategy_id=best["strategy_id"],
        )

        return {
            "ok": True,
            "trigger": trigger,
            "trials_run": executed,
            "summary": summary_line,
            "planner_mode": planner_note,
        }


class AiOrchestratorScheduler:
    """Background daemon firing Plane 2 R&D sprints on the configured US Eastern post-close slot."""

    def __init__(
        self,
        store: MarketStore,
        ledger: AuditLedger,
        settings_store: DeskSettingsStore,
        poll_seconds: float = 15.0,
    ) -> None:
        self.store = store
        self.ledger = ledger
        self.settings_store = settings_store
        self.poll_seconds = max(1.0, float(poll_seconds))
        self._stop_event = threading.Event()
        self._lock = threading.Lock()
        self._thread: Optional[threading.Thread] = None

        self.running: bool = False
        self.run_count: int = 0
        self.last_run_at: str = ""
        self.last_trigger: str = ""
        self.last_summary: str = ""
        self.last_planner_mode: str = ""
        self.last_error: str = ""
        self._last_slot_key: str = ""

    def start(self) -> None:
        if self._thread is not None:
            return
        self._thread = threading.Thread(target=self._loop, name="mf-ai-orchestrator", daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self._stop_event.set()
        if self._thread is not None and self._thread.is_alive():
            self._thread.join(timeout=2.0)

    def _current_due_slot_key(self, now_utc: datetime) -> Optional[str]:
        """Return a unique slot key (e.g. `daily:2026-12-11`) if a scheduled slot is due now."""
        auto = self.settings_store.load_raw()["automation"]
        cadence = str(auto.get("ai_rd_cadence", "weekly")).strip().lower()
        if not (bool(auto.get("master_enabled", True)) and bool(auto.get("ai_orchestrator_enabled", False))):
            return None
        if cadence not in ("daily", "weekly"):
            return None

        et = now_utc.astimezone(_us_eastern_tz(now_utc))
        if et.weekday() >= 5:
            return None

        if cadence == "daily":
            slot_dt = et.replace(hour=16, minute=15, second=0, microsecond=0)
            # Fire inside a 20-minute window after 16:15 ET (so restarting at 6pm doesn't surprise-fire)
            if slot_dt <= et <= slot_dt + timedelta(minutes=20):
                return f"daily:{et.strftime('%Y-%m-%d')}"
        elif cadence == "weekly" and et.weekday() == 4:
            slot_dt = et.replace(hour=16, minute=30, second=0, microsecond=0)
            if slot_dt <= et <= slot_dt + timedelta(minutes=20):
                return f"weekly:{et.strftime('%Y-%m-%d')}"
        return None

    def _execute_sprint(self, trigger: str, sync_data: bool = True) -> Dict[str, Any]:
        with self._lock:
            if self.running:
                return {"ok": False, "summary": "Sprint already running."}
            self.running = True
            self.last_error = ""
        try:
            orch = SprintOrchestrator(self.store, self.ledger, self.settings_store)
            res = orch.run_sprint(trigger=trigger, sync_data=sync_data)
            with self._lock:
                self.run_count += 1
                self.last_run_at = _utc_now()
                self.last_trigger = trigger
                self.last_summary = str(res.get("summary", ""))
                self.last_planner_mode = str(res.get("planner_mode", ""))
                self.last_error = "" if res.get("ok") else str(res.get("summary", ""))
            return res
        except Exception as exc:
            with self._lock:
                self.last_run_at = _utc_now()
                self.last_trigger = trigger
                self.last_error = str(exc)
            return {"ok": False, "summary": str(exc)}
        finally:
            with self._lock:
                self.running = False

    def trigger_now_async(self, sync_data: bool = True) -> Tuple[bool, str]:
        """Launch an immediate bounded R&D sprint in a background thread (non-blocking HTTP)."""
        with self._lock:
            if self.running:
                return False, "An R&D sprint is already running."
        t = threading.Thread(
            target=self._execute_sprint,
            kwargs={"trigger": "manual", "sync_data": sync_data},
            name="mf-sprint-manual",
            daemon=True,
        )
        t.start()
        return True, "R&D sprint started in background — watch live decisions stream into Chat."

    def _loop(self) -> None:
        while not self._stop_event.wait(timeout=self.poll_seconds):
            now_utc = datetime.now(timezone.utc)
            slot_key = self._current_due_slot_key(now_utc)
            if slot_key and slot_key != self._last_slot_key:
                self._last_slot_key = slot_key
                self._execute_sprint(trigger="scheduled", sync_data=True)

    def status_dict(self) -> Dict[str, Any]:
        with self._lock:
            return {
                "running": self.running,
                "run_count": self.run_count,
                "last_run_at": self.last_run_at,
                "last_trigger": self.last_trigger,
                "last_summary": self.last_summary,
                "last_planner_mode": self.last_planner_mode,
                "last_error": self.last_error,
            }

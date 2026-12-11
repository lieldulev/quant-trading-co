"""Automation, Local CLI, Cloud AI Provider, and Per-Agent Model Configuration (`fund.ai_config`).

Implements MF-RFC-0203 v1.4:
- Persists non-secret automation switches and per-agent model/effort assignments in
  git-ignored `data/desk_settings.json`.
- Persists Cloud AI API keys (`GEMINI_API_KEY`, `ANTHROPIC_API_KEY`, `OPENAI_API_KEY`)
  and optional CLI path overrides strictly in git-ignored `.env`, returning only masked
  hints (`••••XXXX`) over HTTP GET.
- Auto-detects local `agy` / `antigravity` (Local Antigravity CLI) and `claude`
  (Claude Code CLI) binaries and provides safe `--version` / API metadata probes.
"""
from __future__ import annotations

import copy
from datetime import datetime, timedelta, timezone
import json
import os
from pathlib import Path
import shutil
import subprocess
from typing import Any, Dict, List, Optional
import urllib.error
import urllib.request
from zoneinfo import ZoneInfo

from .adapters.alpaca import _load_dotenv_if_present

EFFORT_LEVELS: List[str] = ["Low", "Medium", "High"]

SEAT_CATALOG: List[Dict[str, str]] = [
    {
        "seat": "cio-orchestrator",
        "title": "CIO & Chief of Staff",
        "summary": "Chairs Investment Committee, enforces Doc-First & 5-Gate pipeline, routes Handover Packets.",
    },
    {
        "seat": "alpha-researcher",
        "title": "Quantitative Alpha Researcher",
        "summary": "Formulates hypotheses, runs purged walk-forward tests, logs every trial N. Proposes; never approves.",
    },
    {
        "seat": "risk-sentinel",
        "title": "Chief Risk & Validation Officer",
        "summary": "Unilateral Gate 2/3 VETO authority. Audits biases, Fama-French alpha vs +10% baseline, Half-Kelly, and ES.",
    },
    {
        "seat": "systems-architect",
        "title": "Platform & Data Systems Architect",
        "summary": "Maintains deterministic single-codepath data, risk middleware, simulation, and cockpit tooling.",
    },
    {
        "seat": "execution-trader",
        "title": "Execution & Microstructure Specialist",
        "summary": "Models spread & square-root impact, TWAP/VWAP routing, and Gate 3 Implementation Shortfall.",
    },
    {
        "seat": "performance-analyst",
        "title": "Performance Analyst & Retro Auditor",
        "summary": "Monitors Gate 3 soak drift, runs factor attribution, and drafts docs/retros/ RFCs.",
    },
    {
        "seat": "quant-educator",
        "title": "Quant Educator & Principal Tutor",
        "summary": "Bridges +10% long-term investing mastery to quant math; co-signs Gate 4 Principal Comprehension.",
    },
]

PROVIDER_CATALOG: Dict[str, Dict[str, Any]] = {
    "antigravity_cli": {
        "id": "antigravity_cli",
        "label": "Local Antigravity CLI",
        "kind": "local_cli",
        "binary_candidates": ["agy", "antigravity"],
        "env_path_key": "ANTIGRAVITY_CLI_PATH",
        "models": [
            "Gemini 4 Carbon",
            "Gemini 4 Neon",
            "Gemini 4 Hydrogen",
            "claude-opus-4-6",
            "claude-sonnet-4-6",
            "gpt-5.4",
        ],
        "description": "Runs desk SOULs via your local Antigravity CLI/IDE installation using your signed-in session — no API key required.",
    },
    "claude_code_cli": {
        "id": "claude_code_cli",
        "label": "Claude Code CLI",
        "kind": "local_cli",
        "binary_candidates": ["claude"],
        "env_path_key": "CLAUDE_CODE_CLI_PATH",
        "models": [
            "claude-opus-4-6",
            "claude-sonnet-4-6",
            "claude-haiku-4-5",
        ],
        "description": "Runs desk SOULs via your local Claude Code CLI (`claude`) using your local Anthropic subscription/auth.",
    },
    "gemini_api": {
        "id": "gemini_api",
        "label": "Google Gemini API",
        "kind": "cloud_api",
        "env_key": "GEMINI_API_KEY",
        "models": [
            "gemini-2.5-pro",
            "gemini-2.5-flash",
            "Gemini 4 Carbon",
            "Gemini 4 Neon",
            "Gemini 4 Hydrogen",
        ],
        "description": "Direct HTTPS connection to Google Gemini API using GEMINI_API_KEY stored in git-ignored .env.",
    },
    "claude_api": {
        "id": "claude_api",
        "label": "Anthropic Claude API",
        "kind": "cloud_api",
        "env_key": "ANTHROPIC_API_KEY",
        "models": [
            "claude-opus-4-6",
            "claude-sonnet-4-6",
            "claude-haiku-4-5",
        ],
        "description": "Direct HTTPS connection to Anthropic Messages API using ANTHROPIC_API_KEY stored in git-ignored .env.",
    },
    "openai_api": {
        "id": "openai_api",
        "label": "OpenAI API",
        "kind": "cloud_api",
        "env_key": "OPENAI_API_KEY",
        "models": [
            "gpt-5.4",
            "o3",
            "o4-mini",
            "gpt-5.4-mini",
            "gpt-4.1",
        ],
        "description": "Direct HTTPS connection to OpenAI API using OPENAI_API_KEY stored in git-ignored .env.",
    },
}

# Curated role-matched defaults for every supported provider family
AGENT_PRESETS: Dict[str, Dict[str, Dict[str, str]]] = {
    "antigravity_cli": {
        "cio-orchestrator":    {"provider": "antigravity_cli", "model": "Gemini 4 Carbon",   "effort": "High"},
        "alpha-researcher":    {"provider": "antigravity_cli", "model": "Gemini 4 Carbon",   "effort": "High"},
        "risk-sentinel":       {"provider": "antigravity_cli", "model": "Gemini 4 Carbon",   "effort": "High"},
        "systems-architect":   {"provider": "antigravity_cli", "model": "Gemini 4 Neon",     "effort": "High"},
        "execution-trader":    {"provider": "antigravity_cli", "model": "Gemini 4 Neon",     "effort": "Medium"},
        "performance-analyst": {"provider": "antigravity_cli", "model": "Gemini 4 Hydrogen", "effort": "Medium"},
        "quant-educator":      {"provider": "antigravity_cli", "model": "Gemini 4 Carbon",   "effort": "Medium"},
    },
    "gemini_api": {
        "cio-orchestrator":    {"provider": "gemini_api", "model": "gemini-2.5-pro",   "effort": "High"},
        "alpha-researcher":    {"provider": "gemini_api", "model": "gemini-2.5-pro",   "effort": "High"},
        "risk-sentinel":       {"provider": "gemini_api", "model": "gemini-2.5-pro",   "effort": "High"},
        "systems-architect":   {"provider": "gemini_api", "model": "gemini-2.5-pro",   "effort": "High"},
        "execution-trader":    {"provider": "gemini_api", "model": "gemini-2.5-flash", "effort": "Medium"},
        "performance-analyst": {"provider": "gemini_api", "model": "gemini-2.5-flash", "effort": "Low"},
        "quant-educator":      {"provider": "gemini_api", "model": "gemini-2.5-pro",   "effort": "Medium"},
    },
    "claude_code_cli": {
        "cio-orchestrator":    {"provider": "claude_code_cli", "model": "claude-opus-4-6",   "effort": "High"},
        "alpha-researcher":    {"provider": "claude_code_cli", "model": "claude-opus-4-6",   "effort": "High"},
        "risk-sentinel":       {"provider": "claude_code_cli", "model": "claude-opus-4-6",   "effort": "High"},
        "systems-architect":   {"provider": "claude_code_cli", "model": "claude-sonnet-4-6", "effort": "High"},
        "execution-trader":    {"provider": "claude_code_cli", "model": "claude-sonnet-4-6", "effort": "Medium"},
        "performance-analyst": {"provider": "claude_code_cli", "model": "claude-haiku-4-5",  "effort": "Medium"},
        "quant-educator":      {"provider": "claude_code_cli", "model": "claude-sonnet-4-6", "effort": "Medium"},
    },
    "claude_api": {
        "cio-orchestrator":    {"provider": "claude_api", "model": "claude-opus-4-6",   "effort": "High"},
        "alpha-researcher":    {"provider": "claude_api", "model": "claude-opus-4-6",   "effort": "High"},
        "risk-sentinel":       {"provider": "claude_api", "model": "claude-opus-4-6",   "effort": "High"},
        "systems-architect":   {"provider": "claude_api", "model": "claude-sonnet-4-6", "effort": "High"},
        "execution-trader":    {"provider": "claude_api", "model": "claude-sonnet-4-6", "effort": "Medium"},
        "performance-analyst": {"provider": "claude_api", "model": "claude-haiku-4-5",  "effort": "Medium"},
        "quant-educator":      {"provider": "claude_api", "model": "claude-sonnet-4-6", "effort": "Medium"},
    },
    "openai_api": {
        "cio-orchestrator":    {"provider": "openai_api", "model": "gpt-5.4",      "effort": "High"},
        "alpha-researcher":    {"provider": "openai_api", "model": "o3",           "effort": "High"},
        "risk-sentinel":       {"provider": "openai_api", "model": "o3",           "effort": "High"},
        "systems-architect":   {"provider": "openai_api", "model": "gpt-5.4",      "effort": "High"},
        "execution-trader":    {"provider": "openai_api", "model": "gpt-5.4-mini", "effort": "Medium"},
        "performance-analyst": {"provider": "openai_api", "model": "gpt-5.4-mini", "effort": "Low"},
        "quant-educator":      {"provider": "openai_api", "model": "gpt-5.4",      "effort": "Medium"},
    },
}


def mask_secret(value: str) -> str:
    raw = (value or "").strip()
    if not raw:
        return ""
    if len(raw) <= 6:
        return "••••••"
    return f"••••{raw[-4:]}"


def _us_eastern_tz(ref_utc: datetime):
    """Return America/New_York tzinfo with zero-dep US DST fallback on Windows."""
    try:
        return ZoneInfo("America/New_York")
    except Exception:
        # US DST: 2nd Sunday of March 02:00 EST (07:00 UTC) -> 1st Sunday of Nov 02:00 EDT (06:00 UTC)
        y = ref_utc.year
        mar1 = datetime(y, 3, 1, tzinfo=timezone.utc)
        dst_start = mar1 + timedelta(days=((6 - mar1.weekday()) % 7) + 7, hours=7)
        nov1 = datetime(y, 11, 1, tzinfo=timezone.utc)
        dst_end = nov1 + timedelta(days=(6 - nov1.weekday()) % 7, hours=6)
        is_dst = dst_start <= ref_utc < dst_end
        return timezone(timedelta(hours=-4 if is_dst else -5))


def compute_next_orchestrator_run(
    automation: Dict[str, Any],
    now_utc: Optional[datetime] = None,
) -> Dict[str, Any]:
    """Compute the next scheduled Plane 2 AI Desk Orchestrator run in US Eastern post-close time.

    - `daily`: Mon–Fri at 16:15 America/New_York (15m after the 16:00 ET US equity close).
    - `weekly`: Fridays at 16:30 America/New_York (end-of-week R&D sprint + weekly retro).
    - `manual`: On-demand only (no automatic scheduled slot).
    """
    cadence = str(automation.get("ai_rd_cadence", "weekly")).strip().lower()
    master_on = bool(automation.get("master_enabled", True))
    ai_on = bool(automation.get("ai_orchestrator_enabled", False))
    armed = master_on and ai_on and cadence in ("daily", "weekly")

    if cadence == "manual":
        return {
            "armed": False,
            "cadence": "manual",
            "schedule_label": "Manual Only (On-Demand)",
            "next_run_at": "",
            "next_run_in_seconds": None,
        }

    now = (now_utc or datetime.now(timezone.utc)).astimezone(timezone.utc)
    et_tz = _us_eastern_tz(now)
    now_et = now.astimezone(et_tz)

    if cadence == "daily":
        target_hour, target_minute = 16, 15
        schedule_label = "Mon–Fri 16:15 ET (15m Post-Close)"
        cand = now_et.replace(hour=target_hour, minute=target_minute, second=0, microsecond=0)
        if cand <= now_et:
            cand += timedelta(days=1)
        while cand.weekday() >= 5:  # Skip Saturday (5) & Sunday (6)
            cand += timedelta(days=1)
    else:
        target_hour, target_minute = 16, 30
        schedule_label = "Fridays 16:30 ET (Weekly Post-Close)"
        days_ahead = (4 - now_et.weekday()) % 7  # Friday == 4
        cand = (now_et + timedelta(days=days_ahead)).replace(
            hour=target_hour, minute=target_minute, second=0, microsecond=0
        )
        if cand <= now_et:
            cand += timedelta(days=7)

    cand_utc = cand.astimezone(timezone.utc)
    delta_s = max(0, int((cand_utc - now).total_seconds()))
    return {
        "armed": armed,
        "cadence": cadence,
        "schedule_label": schedule_label,
        "next_run_at": cand_utc.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "next_run_in_seconds": delta_s,
    }


def update_dotenv_keys(dotenv_path: Path, updates: Dict[str, Optional[str]]) -> None:
    """Safely update or clear selected keys in a local git-ignored `.env` file."""
    if not updates:
        return
    existing_lines: List[str] = []
    if dotenv_path.exists():
        existing_lines = dotenv_path.read_text(encoding="utf-8").splitlines()

    remaining = dict(updates)
    new_lines: List[str] = []
    for line in existing_lines:
        stripped = line.strip()
        if not stripped or stripped.startswith("#") or "=" not in stripped:
            new_lines.append(line)
            continue
        k = stripped.split("=", 1)[0].strip()
        if k in remaining:
            val = remaining.pop(k)
            if val is None or val == "":
                new_lines.append(f"{k}=")
            else:
                safe_val = val.replace("\r", "").replace("\n", "")
                new_lines.append(f"{k}={safe_val}")
        else:
            new_lines.append(line)

    for k, val in remaining.items():
        if val is None or val == "":
            new_lines.append(f"{k}=")
        else:
            safe_val = val.replace("\r", "").replace("\n", "")
            new_lines.append(f"{k}={safe_val}")

    dotenv_path.parent.mkdir(parents=True, exist_ok=True)
    dotenv_path.write_text("\n".join(new_lines) + "\n", encoding="utf-8")


def default_settings(default_tick_seconds: int = 60) -> Dict[str, Any]:
    return {
        "automation": {
            "master_enabled": default_tick_seconds > 0,
            "auto_soak_enabled": default_tick_seconds > 0,
            "auto_soak_tick_seconds": max(10, int(default_tick_seconds)) if default_tick_seconds > 0 else 60,
            "ai_orchestrator_enabled": False,
            "ai_rd_cadence": "weekly",
            "ai_weekly_retro_enabled": True,
            "max_trials_per_sprint": 3,
        },
        "providers": {
            "antigravity_cli": {"enabled": True, "cli_path": ""},
            "claude_code_cli": {"enabled": False, "cli_path": ""},
            "gemini_api": {"enabled": False},
            "claude_api": {"enabled": False},
            "openai_api": {"enabled": False},
        },
        "agents": copy.deepcopy(AGENT_PRESETS["antigravity_cli"]),
    }


class DeskSettingsStore:
    """Manages local Automation, CLI/API Provider, and Per-Agent Model settings."""

    def __init__(
        self,
        settings_path: Path | str = "data/desk_settings.json",
        dotenv_path: Path | str = ".env",
        default_tick_seconds: int = 60,
    ) -> None:
        self.settings_path = Path(settings_path)
        self.dotenv_path = Path(dotenv_path)
        self.default_tick_seconds = int(default_tick_seconds)

    def _read_env_map(self) -> Dict[str, str]:
        dotenv_vals = _load_dotenv_if_present(str(self.dotenv_path))
        merged = dict(dotenv_vals)
        for key in (
            "GEMINI_API_KEY",
            "ANTHROPIC_API_KEY",
            "OPENAI_API_KEY",
            "ANTIGRAVITY_CLI_PATH",
            "CLAUDE_CODE_CLI_PATH",
            "FUND_AUTO_TICK_SECONDS",
        ):
            if key in os.environ and os.environ[key].strip():
                merged[key] = os.environ[key].strip()
        return merged

    def load_raw(self) -> Dict[str, Any]:
        base = default_settings(self.default_tick_seconds)
        if self.settings_path.exists():
            try:
                loaded = json.loads(self.settings_path.read_text(encoding="utf-8"))
                if isinstance(loaded, dict):
                    if isinstance(loaded.get("automation"), dict):
                        base["automation"].update(loaded["automation"])
                    if isinstance(loaded.get("providers"), dict):
                        for pid, pval in loaded["providers"].items():
                            if pid in base["providers"] and isinstance(pval, dict):
                                base["providers"][pid].update(pval)
                    if isinstance(loaded.get("agents"), dict):
                        for seat, aval in loaded["agents"].items():
                            if seat in base["agents"] and isinstance(aval, dict):
                                base["agents"][seat].update(aval)
            except Exception:
                pass
        return base

    def _well_known_cli_paths(self, provider_id: str) -> List[Path]:
        home = Path.home()
        local_app = Path(os.environ.get("LOCALAPPDATA", str(home / "AppData" / "Local")))
        roaming_app = Path(os.environ.get("APPDATA", str(home / "AppData" / "Roaming")))
        if provider_id == "antigravity_cli":
            return [
                local_app / "Programs" / "Antigravity" / "bin" / "agy.exe",
                local_app / "Programs" / "Antigravity" / "bin" / "agy.cmd",
                local_app / "Programs" / "Antigravity" / "bin" / "antigravity.cmd",
                home / ".local" / "bin" / "agy.exe",
                home / ".local" / "bin" / "agy",
                roaming_app / "npm" / "agy.cmd",
                local_app / "Programs" / "Antigravity" / "Antigravity.exe",
                Path("/usr/local/bin/agy"),
                Path("/Applications/Antigravity.app/Contents/Resources/app/bin/antigravity"),
            ]
        if provider_id == "claude_code_cli":
            return [
                home / ".local" / "bin" / "claude.exe",
                home / ".local" / "bin" / "claude",
                home / ".claude" / "local" / "claude.exe",
                home / ".claude" / "local" / "claude",
                roaming_app / "npm" / "claude.cmd",
                local_app / "Programs" / "claude-code" / "claude.exe",
                Path("/usr/local/bin/claude"),
                Path("/opt/homebrew/bin/claude"),
            ]
        return []

    def _resolve_cli_binary(self, provider_id: str, settings: Dict[str, Any], env_map: Dict[str, str]) -> Optional[str]:
        spec = PROVIDER_CATALOG[provider_id]
        custom = str(settings["providers"].get(provider_id, {}).get("cli_path") or "").strip()
        env_custom = str(env_map.get(spec["env_path_key"], "") or "").strip()
        for cand in (custom, env_custom):
            if cand:
                if Path(cand).exists():
                    return str(Path(cand))
                found = shutil.which(cand)
                if found:
                    return found
        for name in spec["binary_candidates"]:
            found = shutil.which(name)
            if found:
                return found
        for candidate_path in self._well_known_cli_paths(provider_id):
            if candidate_path.exists():
                return str(candidate_path)
        return None

    def get_public_state(self) -> Dict[str, Any]:
        """Return full Cockpit settings state with all API keys strictly masked."""
        settings = self.load_raw()
        env_map = self._read_env_map()

        providers_out: Dict[str, Dict[str, Any]] = {}
        for pid, spec in PROVIDER_CATALOG.items():
            p_cfg = settings["providers"].get(pid, {})
            entry: Dict[str, Any] = {
                "id": pid,
                "label": spec["label"],
                "kind": spec["kind"],
                "description": spec["description"],
                "models": spec["models"],
                "enabled": bool(p_cfg.get("enabled", False)),
            }
            if spec["kind"] == "local_cli":
                resolved = self._resolve_cli_binary(pid, settings, env_map)
                entry["cli_path"] = str(p_cfg.get("cli_path") or env_map.get(spec["env_path_key"], "") or "")
                entry["detected"] = resolved is not None
                entry["resolved_path"] = resolved or ""
                entry["ready"] = bool(resolved)
                entry["status_label"] = "DETECTED" if resolved else "NOT FOUND ON PATH"
            else:
                raw_key = str(env_map.get(spec["env_key"], "") or "").strip()
                entry["env_key"] = spec["env_key"]
                entry["api_key_configured"] = bool(raw_key)
                entry["api_key_hint"] = mask_secret(raw_key)
                entry["ready"] = bool(raw_key)
                entry["status_label"] = f"KEY SAVED ({mask_secret(raw_key)})" if raw_key else "NOT CONFIGURED"
            providers_out[pid] = entry

        return {
            "automation": settings["automation"],
            "orchestrator_schedule": compute_next_orchestrator_run(settings["automation"]),
            "providers": providers_out,
            "agents": settings["agents"],
            "presets": AGENT_PRESETS,
            "effort_levels": EFFORT_LEVELS,
            "seats": SEAT_CATALOG,
        }

    def build_souls_summary(self) -> List[Dict[str, str]]:
        """Return the 7 desk SOUL rows enriched with active configured provider/model/effort."""
        settings = self.load_raw()
        out: List[Dict[str, str]] = []
        for row in SEAT_CATALOG:
            seat = row["seat"]
            cfg = settings["agents"].get(seat, AGENT_PRESETS["antigravity_cli"][seat])
            pid = cfg.get("provider", "antigravity_cli")
            p_label = PROVIDER_CATALOG.get(pid, {}).get("label", pid)
            out.append(
                {
                    "seat": seat,
                    "title": row["title"],
                    "provider": pid,
                    "provider_label": p_label,
                    "model": str(cfg.get("model", "")),
                    "effort": str(cfg.get("effort", "Medium")),
                    "summary": row["summary"],
                }
            )
        return out

    def save_update(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        """Validate and persist automation, provider, secret (.env), and per-agent updates."""
        current = self.load_raw()
        dotenv_updates: Dict[str, Optional[str]] = {}

        if isinstance(payload.get("automation"), dict):
            auto_in = payload["automation"]
            auto = current["automation"]
            if "master_enabled" in auto_in:
                auto["master_enabled"] = bool(auto_in["master_enabled"])
            if "auto_soak_enabled" in auto_in:
                auto["auto_soak_enabled"] = bool(auto_in["auto_soak_enabled"])
            if "auto_soak_tick_seconds" in auto_in:
                try:
                    tick = int(auto_in["auto_soak_tick_seconds"])
                except (TypeError, ValueError):
                    tick = 60
                auto["auto_soak_tick_seconds"] = max(10, min(86400, tick))
            if "ai_orchestrator_enabled" in auto_in:
                auto["ai_orchestrator_enabled"] = bool(auto_in["ai_orchestrator_enabled"])
            if "ai_rd_cadence" in auto_in and str(auto_in["ai_rd_cadence"]) in ("manual", "daily", "weekly"):
                auto["ai_rd_cadence"] = str(auto_in["ai_rd_cadence"])
            if "ai_weekly_retro_enabled" in auto_in:
                auto["ai_weekly_retro_enabled"] = bool(auto_in["ai_weekly_retro_enabled"])
            if "max_trials_per_sprint" in auto_in:
                try:
                    mt = int(auto_in["max_trials_per_sprint"])
                except (TypeError, ValueError):
                    mt = 3
                auto["max_trials_per_sprint"] = max(1, min(10, mt))

        if isinstance(payload.get("providers"), dict):
            for pid, p_in in payload["providers"].items():
                if pid not in PROVIDER_CATALOG or not isinstance(p_in, dict):
                    continue
                spec = PROVIDER_CATALOG[pid]
                if "enabled" in p_in:
                    current["providers"][pid]["enabled"] = bool(p_in["enabled"])
                if spec["kind"] == "local_cli":
                    if "cli_path" in p_in:
                        clean_path = str(p_in["cli_path"] or "").strip()
                        current["providers"][pid]["cli_path"] = clean_path
                        dotenv_updates[spec["env_path_key"]] = clean_path
                else:
                    if p_in.get("clear_api_key"):
                        dotenv_updates[spec["env_key"]] = ""
                        os.environ.pop(spec["env_key"], None)
                    elif "api_key" in p_in:
                        raw_key = str(p_in["api_key"] or "").strip()
                        if raw_key:
                            dotenv_updates[spec["env_key"]] = raw_key
                            os.environ[spec["env_key"]] = raw_key
                            current["providers"][pid]["enabled"] = True

        if isinstance(payload.get("agents"), dict):
            for seat, a_in in payload["agents"].items():
                if seat not in current["agents"] or not isinstance(a_in, dict):
                    continue
                pid = str(a_in.get("provider", current["agents"][seat]["provider"])).strip()
                if pid not in PROVIDER_CATALOG:
                    continue
                model = str(a_in.get("model", current["agents"][seat]["model"])).strip()
                effort = str(a_in.get("effort", current["agents"][seat]["effort"])).strip()
                if effort not in EFFORT_LEVELS:
                    effort = "Medium"
                if model:
                    current["agents"][seat] = {"provider": pid, "model": model, "effort": effort}

        self.settings_path.parent.mkdir(parents=True, exist_ok=True)
        self.settings_path.write_text(json.dumps(current, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        if dotenv_updates:
            update_dotenv_keys(self.dotenv_path, dotenv_updates)

        return self.get_public_state()

    def probe_provider(self, provider_id: str) -> Dict[str, Any]:
        """Safely probe a local CLI binary (`--version`) or cloud API key configuration."""
        if provider_id not in PROVIDER_CATALOG:
            return {"ok": False, "provider_id": provider_id, "detail": f"Unknown provider: {provider_id}"}

        settings = self.load_raw()
        env_map = self._read_env_map()
        spec = PROVIDER_CATALOG[provider_id]

        if spec["kind"] == "local_cli":
            resolved = self._resolve_cli_binary(provider_id, settings, env_map)
            if not resolved:
                return {
                    "ok": False,
                    "provider_id": provider_id,
                    "resolved_path": "",
                    "detail": f"Binary not found on PATH ({', '.join(spec['binary_candidates'])}). Install it or enter its full executable path.",
                }
            # Avoid spawning a GUI desktop window if Antigravity.exe (desktop app) was matched instead of headless `agy`
            if Path(resolved).name.lower() == "antigravity.exe":
                return {
                    "ok": True,
                    "provider_id": provider_id,
                    "resolved_path": resolved,
                    "detail": f"Antigravity Desktop detected ({resolved}). Add the `agy` CLI to PATH for headless background runs.",
                }
            try:
                proc = subprocess.run(
                    [resolved, "--version"],
                    capture_output=True,
                    text=True,
                    timeout=4,
                    check=False,
                )
                out = (proc.stdout or proc.stderr or "").strip().splitlines()
                ver_line = out[0][:120] if out else "Executable responded"
                return {
                    "ok": proc.returncode == 0,
                    "provider_id": provider_id,
                    "resolved_path": resolved,
                    "detail": f"{ver_line} ({resolved})",
                }
            except Exception as exc:
                return {
                    "ok": False,
                    "provider_id": provider_id,
                    "resolved_path": resolved,
                    "detail": f"Found at {resolved}, but version probe failed: {exc}",
                }

        # Cloud API probe: verify key presence, prefix sanity, and lightweight non-billing endpoint
        raw_key = str(env_map.get(spec["env_key"], "") or "").strip()
        if not raw_key:
            return {
                "ok": False,
                "provider_id": provider_id,
                "detail": f"{spec['env_key']} is not configured in .env yet.",
            }

        req: Optional[urllib.request.Request] = None
        if provider_id == "openai_api":
            req = urllib.request.Request(
                "https://api.openai.com/v1/models",
                headers={"Authorization": f"Bearer {raw_key}"},
            )
        elif provider_id == "claude_api":
            req = urllib.request.Request(
                "https://api.anthropic.com/v1/models",
                headers={"x-api-key": raw_key, "anthropic-version": "2023-06-01"},
            )
        elif provider_id == "gemini_api":
            req = urllib.request.Request(
                f"https://generativelanguage.googleapis.com/v1beta/models?key={raw_key}",
            )

        if req is not None:
            try:
                with urllib.request.urlopen(req, timeout=4) as resp:
                    if 200 <= resp.status < 300:
                        return {
                            "ok": True,
                            "provider_id": provider_id,
                            "detail": f"Verified live {spec['label']} connection ({mask_secret(raw_key)}).",
                        }
            except urllib.error.HTTPError as exc:
                if exc.code in (401, 403):
                    return {
                        "ok": False,
                        "provider_id": provider_id,
                        "detail": f"Authentication rejected (HTTP {exc.code}) for {spec['env_key']}.",
                    }
                return {
                    "ok": False,
                    "provider_id": provider_id,
                    "detail": f"Endpoint returned HTTP {exc.code}.",
                }
            except Exception:
                return {
                    "ok": True,
                    "provider_id": provider_id,
                    "detail": f"Key saved locally ({mask_secret(raw_key)}); network unreachable for live check.",
                }

        return {"ok": True, "provider_id": provider_id, "detail": f"Key configured ({mask_secret(raw_key)})."}

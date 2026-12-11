# Quant Micro-Fund — Workspace Agent Rules (`AGENTS.md`)

These rules apply unconditionally to every AI agent and subagent operating in this repository:

1. **NEVER Commit or Push (`MUST NOT`)**:
   - Agents **MUST NEVER** execute `git commit`, `git push`, `git tag`, `git rebase`, or history-rewriting git commands.
   - Always leave modifications in the working tree and hand off a concise summary of changed files to the **Human Principal** for final review before the Principal commits and pushes.
2. **Public Repository Hygiene (`MUST`)**:
   - This is a **public GitHub repository**.
   - Never place API keys, tokens, brokerage account IDs, personal identifying details, or real private portfolio dollar balances into any tracked file (`docs/`, `souls/`, `fund/`, `tests/`).
   - Tracked retrospectives (`docs/retros/`) and examples MUST report performance in percentages, basis points, or normalized `\$100,000` index notional—never real personal account balances.
   - Secrets belong exclusively in git-ignored `.env` files; market stores and operational ledgers belong exclusively in git-ignored `data/`.
3. **Doc-First & Deterministic Math (`[MF-RFC-0001]`, `[MF-RFC-0002]`)**:
   - Consult [`docs/README.md`](./docs/README.md) and [`souls/README.md`](./souls/README.md) before starting work.
   - Create or update the governing `MF-RFC` in `docs/` before implementing a new feature, major enhancement, new concept, or retrospective analysis.
   - Never perform quantitative arithmetic in-head; execute deterministic `qtmath` functions.

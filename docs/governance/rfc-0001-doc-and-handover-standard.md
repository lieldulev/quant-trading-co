```text
Micro-Fund Working Group                                 CIO Orchestrator
Request for Comments: MF-RFC-0001                     Quant Micro-Fund
Category: Best Current Practice                            December 2026
Status: Active
```

# Documentation Style, Context Budgets, and Agent Handover Standard

## Abstract

This document specifies the editorial, structural, and operational rules governing all documentation in `docs/` for the personal quantitative trading micro-fund. It adapts the RFC Series Style Guide `[RFC7322]` to Markdown so every memo serves two readers simultaneously: the human Principal learning and governing the fund, and specialized AI agents executing delegated engineering, research, risk, and operational tasks.

## Status of This Memo

This memo specifies an internal Best Current Practice for the Quant Micro-Fund. All human contributors and AI agents operating in this repository MUST adhere to its rules. Distribution is restricted to workspace participants and invoked subagents.

## Copyright Notice

Copyright (c) 2026 Quant Micro-Fund Principal. All rights reserved for internal portfolio management and educational use.

## Table of Contents

1. [Introduction](#1-introduction)
   1.1. [Requirements Language](#11-requirements-language)
2. [Terminology](#2-terminology)
3. [RFC 7322 Profile for Markdown](#3-rfc-7322-profile-for-markdown)
4. [Size Budgets and Topic Decomposition](#4-size-budgets-and-topic-decomposition)
5. [Doc-First Lifecycle Triggers](#5-doc-first-lifecycle-triggers)
6. [AI Agent Handover Protocol](#6-ai-agent-handover-protocol)
7. [Security and Capital Risk Considerations](#7-security-and-capital-risk-considerations)
8. [References](#8-references)
   8.1. [Normative References](#81-normative-references)
   8.2. [Informative References](#82-informative-references)
9. [Author's Address](#9-authors-address)

---

## 1. Introduction

Quantitative trading systems fail silently when assumptions drift between research notebooks, backtesters, risk monitors, and live execution bots. In an AI-assisted micro-fund, unrecorded context across agent sessions compounds this drift.

To eliminate context loss while educating the Principal, documentation in `docs/` acts as the single source of truth. This specification adapts `[RFC7322]` into a lightweight, modular Markdown format that enforces clarity, minimalism, and small cross-references over repetition.

### 1.1. Requirements Language

The key words "MUST", "MUST NOT", "REQUIRED", "SHALL", "SHALL NOT", "SHOULD", "SHOULD NOT", "RECOMMENDED", "NOT RECOMMENDED", "MAY", and "OPTIONAL" in this document are to be interpreted as described in BCP 14 `[RFC2119]` `[RFC8174]` when, and only when, they appear in all capitals, as shown here.

---

## 2. Terminology

- **Principal**: The human portfolio owner, capital allocator, and final decision-maker.
- **Desk Agent**: Any specialized AI agent defined by a profile in `souls/`.
- **MF-RFC**: Micro-Fund Request for Comments; a numbered document stored under `docs/`.
- **Handover Packet**: A structured task brief passed between agents that cites exact `MF-RFC` sections rather than restating background context.

---

## 3. RFC 7322 Profile for Markdown

Every normative or educational document in `docs/` (excluding directory index `README.md` files) MUST include the following sections in order, mirroring `[RFC7322, Section 4]`:

1. **Preamble Header Block**: Fenced `text` block specifying working group, `MF-RFC` number, category (`Standards Track`, `Best Current Practice`, `Informational`, or `Experimental`), author role, date, and status (`Draft`, `Active`, `Superseded by MF-RFC-XXXX`).
2. **Title**: Concise, specific H1 heading (`#`).
3. **Abstract**: Standalone 3–6 sentence overview enabling a reader or agent to decide within seconds whether the memo is relevant to its current task.
4. **Status of This Memo**: Governance state, approval gate, and applicability scope.
5. **Copyright Notice**: Brief internal ownership notice.
6. **Table of Contents**: Required for any memo exceeding 80 lines.
7. **Numbered Body Sections**: Plain, objective, unambiguous technical prose using numbered headings (`## 1.`, `### 1.1.`). Marketing language, vague qualifiers, and unverified claims MUST NOT appear.
8. **Security and Capital Risk Considerations**: Mandatory adaptation of `[RFC7322, Section 4.8.5]`. Every memo MUST evaluate threat models, data leakage, overfitting vectors, credential exposure, or capital loss failure modes tied to its topic.
9. **References**: Split into **Normative References** (required to implement or verify the memo) and **Informative References** (background reading). Every bracketed citation `[TAG]` in the body MUST appear in References, and every listed reference MUST be cited at least once.
10. **Author's Address**: Owning micro-fund SOUL role and file link.

### 3.1. Mathematical and Currency Formatting

- Multi-term formulas MUST use LaTeX (`$...$` inline or `$$...$$` display blocks).
- Literal currency dollar signs in prose MUST be escaped as `\$` (e.g., `\$100,000`) or written as `USD 100,000` so Markdown parsers never misinterpret prose currency pairs as inline LaTeX math.
- Inline code identifiers, function names, file paths, and complexity bounds MUST use backticks (e.g., `qtmath.sharpe_t_stat`).

---

## 4. Size Budgets and Topic Decomposition

To optimize simultaneous human comprehension and AI context-window efficiency:

1. **Hard Ceiling**: No file in `docs/` SHALL exceed **2,000 lines** or **20,000 words**.
2. **Target Operating Range**: Individual memos SHOULD stay between **150 and 450 lines** (1,000 to 3,500 words).
3. **Subfolder Decomposition**: When a domain requires more than two memos, a dedicated subfolder under `docs/` MUST be created (e.g., `docs/governance/`, `docs/math/`, `docs/architecture/`, `docs/strategies/`, `docs/retros/`).
4. **Split Threshold**: If an active memo grows past **800 lines**, its owner MUST split sub-topics into child `MF-RFC` documents and replace the extracted prose with bracketed citations.
5. **DRY Principle (Don't Repeat Yourself)**: Agents MUST NOT copy-paste definitions, formulas, or lifecycle rules across memos. Instead, link directly: *"Apply Deflated Sharpe filtering as specified in `[MF-RFC-0101, Section 4.3]`."*

---

## 5. Doc-First Lifecycle Triggers

Code, configuration, or capital allocation changes MUST NOT begin until the corresponding documentation is created or updated in `docs/` for any of the following four trigger classes:

1. **New Feature**: A new module, data connector, CLI command, UI view, or execution adapter (requires an `architecture/` or subsystem `MF-RFC`).
2. **Major Enhancement**: Any modification altering data schemas, execution logic, risk formulas, or promotion gates (requires updating the governing `MF-RFC` or superseding it).
3. **New Concept**: Any new mathematical method, asset class mechanic, or trading strategy family introduced to the fund (requires a `math/` or `strategies/` `MF-RFC` written clearly enough to educate the Principal).
4. **Major Results, Retrospective, or Analysis Event**: Completion of a backtest campaign, multi-week simulation soak, live drawdown event, or periodic review (requires a `retros/` `MF-RFC` recording exact parameters, `qtmath` outputs, lessons learned, and action items).

---

## 6. AI Agent Handover Protocol

When the `cio-orchestrator` or Principal delegates a task to any subagent, the prompt MUST follow a compact Handover Packet structure:

1. **Role Binding**: Path to the receiving agent's SOUL file (`souls/<role>.md`).
2. **Objective & Definition of Done**: Explicit deliverable and verification criteria.
3. **Normative Context Pointers**: Exact list of `MF-RFC` file paths and section numbers required (typically 1–3 files; NEVER "read all of `docs/`").
4. **Output Contract**: Expected code, test artifacts, and any `MF-RFC` updates the agent must produce before returning completion.

### 6.1. Source Control Handover Invariant (No Agent Commit or Push)

1. **Principal-Only Git Commits**: No agent or subagent SHALL execute `git commit`, `git push`, or remote git mutations under any circumstance.
2. **Review Handover**: Upon completing a verified change set, the active agent MUST leave all edits uncommitted in the working tree and present a concise list of modified/added files and test results to the Principal for final human review, commit, and push.

---

## 7. Security and Capital Risk Considerations

1. **Public Repository & Financial Privacy Hygiene**: This repository is **public on GitHub**. Documentation, code, tests, and `docs/retros/` memos MUST NOT contain live or paper API keys, broker account numbers, personal identifiers, or real private portfolio dollar balances. Tracked retrospectives MUST express results in percentages, basis points, or normalized `\$100,000` index-100 notional.
2. **Stale Specification Risk**: Executing bots against outdated docs creates hidden operational risk. Pull reviews and agent completions MUST verify that code behavior matches the active `MF-RFC` specification.
3. **Hallucinated Math Prevention**: Prose explanations MUST pair every numerical example with the deterministic `qtmath` function call that reproduces it `[QTMATH]`.

---

## 8. References

### 8.1. Normative References

- **`[RFC2119]`** Bradner, S., "Key words for use in RFCs to Indicate Requirement Levels", BCP 14, RFC 2119, March 1997.
- **`[RFC7322]`** Flanagan, H. and S. Ginoza, "RFC Style Guide", RFC 7322, September 2014.
- **`[RFC8174]`** Leiba, B., "Ambiguity of Uppercase vs Lowercase in RFC 2119 Key Words", BCP 14, RFC 8174, May 2017.
- **`[QTMATH]`** 51bodila, "quant-trading-math: The math behind quant trading bots (10 levels, 50 formulas, `qtmath` package)", GitHub Repository, https://github.com/51bodila/quant-trading-math.

### 8.2. Informative References

- **`[MF-RFC-0002]`** CIO Orchestrator, "Micro-Fund Charter, Dual Mandate, and Capital Promotion Gates", [rfc-0002-micro-fund-charter-and-gates.md](./rfc-0002-micro-fund-charter-and-gates.md), December 2026.

---

## 9. Author's Address

**CIO & Chief of Staff (`cio-orchestrator`)**  
SOUL Specification: [`souls/cio-orchestrator.md`](../../souls/cio-orchestrator.md)

@AGENTS.md
# CLAUDE.md — AQ EduUAI

Read these before changing anything; link to them rather than duplicating their contents here:

- Binding rules: [AGENTS.md](AGENTS.md) (overrides defaults; scope, source rules, development loop).
- Project onboarding and evidence levels: [docs/PROJECT_CONTEXT.md](docs/PROJECT_CONTEXT.md).
- Canonical FRDs: `docs/frd/` (root-level `AQ-FRD-UAI-*.md` files are untracked duplicates; ignore them).
- Phase 3 MDL (implemented & technically verified, M1–M7):
  - FRD: [docs/frd/AQ-FRD-UAI-MDL-001.md](docs/frd/AQ-FRD-UAI-MDL-001.md) · Plan: [docs/phase3/MDL_IMPLEMENTATION_PLAN.md](docs/phase3/MDL_IMPLEMENTATION_PLAN.md) · Handoff: [docs/phase3/mdl-handoff.md](docs/phase3/mdl-handoff.md) · ADR: [docs/architecture/ADR-0003-mdl.md](docs/architecture/ADR-0003-mdl.md)
- **Phase 4 QTA: Q0–Q6 implemented & technically verified, reviewed (see [Q6 report §11](docs/phase4/reports/QTA_Q6_REPORT.md), [handoff](docs/phase4/qta-handoff.md)); formal acceptance 0/33.**
- **Current work: Phase 5 CRT — Stages C0 (`PD-C1..PD-C10` confirmed PO), C1 (`0009_crt_access_catalog`), C2 (`0010_crt_ledger`), C3 (`crt/balances.py` + QTA integration), C4 (`/api/v1/crt` 6-route API), and C5 (`#crt` Admin UI) implemented & technically verified, awaiting review; formal acceptance 0/33.** Plan: [docs/phase5/CRT_IMPLEMENTATION_PLAN.md](docs/phase5/CRT_IMPLEMENTATION_PLAN.md) · Architecture: [CRT_ARCHITECTURE_AND_DECISIONS.md](docs/phase5/CRT_ARCHITECTURE_AND_DECISIONS.md) · Open decisions: [CRT_OPEN_DECISIONS.md](docs/phase5/CRT_OPEN_DECISIONS.md) · Traceability: [CRT_REQUIREMENTS_TRACEABILITY.md](docs/phase5/CRT_REQUIREMENTS_TRACEABILITY.md) · ADR: [ADR-0005](docs/architecture/ADR-0005-crt.md) · Reports: [C0](docs/phase5/reports/CRT_C0_REPORT.md) · [C1](docs/phase5/reports/CRT_C1_REPORT.md) · [C2](docs/phase5/reports/CRT_C2_REPORT.md) · [C3](docs/phase5/reports/CRT_C3_REPORT.md) · [C4](docs/phase5/reports/CRT_C4_REPORT.md) · [C5](docs/phase5/reports/CRT_C5_REPORT.md) · PO runbook: [RUNBOOK.md](docs/phase5/RUNBOOK.md) (ready prompts in `docs/phase5/prompts/`) · Stage prompt template: [CRT_STAGE_PROMPT.md](docs/phase5/CRT_STAGE_PROMPT.md) · Agent log: [AGENT_LOG.md](docs/phase5/AGENT_LOG.md) · Agent rules: [ANTIGRAVITY_OPERATING_RULES.md](docs/agents/ANTIGRAVITY_OPERATING_RULES.md). Next: Stage C6 (verification, isolation, upgrade, backup/restore & handoff).
  - FRD: [docs/frd/AQ-FRD-UAI-QTA-001.md](docs/frd/AQ-FRD-UAI-QTA-001.md) · ADR: [docs/architecture/ADR-0004-qta.md](docs/architecture/ADR-0004-qta.md) · Handoff: [docs/phase4/qta-handoff.md](docs/phase4/qta-handoff.md)
  - Implementation plan: [docs/phase4/QTA_IMPLEMENTATION_PLAN.md](docs/phase4/QTA_IMPLEMENTATION_PLAN.md)
  - Open decisions & PO decisions (`PD-Q1..PD-Q6`): [docs/phase4/QTA_OPEN_DECISIONS.md](docs/phase4/QTA_OPEN_DECISIONS.md)
  - Architecture: [docs/phase4/QTA_ARCHITECTURE_AND_DECISIONS.md](docs/phase4/QTA_ARCHITECTURE_AND_DECISIONS.md)
  - Traceability: [docs/phase4/QTA_REQUIREMENTS_TRACEABILITY.md](docs/phase4/QTA_REQUIREMENTS_TRACEABILITY.md)
  - Review & reports: [Q1 review](docs/phase4/QTA_Q1_REVIEW.md) · [Q2 report](docs/phase4/reports/QTA_Q2_REPORT.md) · [Q3 report](docs/phase4/reports/QTA_Q3_REPORT.md) · [Q4 report](docs/phase4/reports/QTA_Q4_REPORT.md) · [Q5 report](docs/phase4/reports/QTA_Q5_REPORT.md) · [Q6 report](docs/phase4/reports/QTA_Q6_REPORT.md)

## Working rules

- **Plan first.** State the phase, FRD IDs, milestone, and exact files or areas in scope before implementation. Implement only the authorized milestone (M0 = documentation only; M1+ require explicit authorization).
- **Protect secrets.** Never read, print, expose, or commit `.env`. Never put secrets in logs, responses, tests, or documentation.
- **Protect project operations.** Do not commit, push, deploy, or change Git remotes unless explicitly asked. Do not edit `apps/web/` or alter its protected original files and hashes.
- **Reuse existing foundations.** Reuse shared authentication, authorization, audit, error-handling, and migration infrastructure. Never create parallel implementations without a documented and justified reason.
- **Preserve decision provenance.** Distinguish specified (FRD), recommended, provisional, and resolved-under-delegated-Project-Owner-authority decisions. When a task explicitly delegates decision-making authority, resolve decisions within that mandate and document the rationale, trade-offs, and provenance. Never claim approval from a separate PO or Tech Lead unless explicitly recorded.
- **Preserve evidence integrity.** Keep automated tests, Docker verification, hosted CI, developer-reported results, and formal acceptance separate. Never infer acceptance or sign-off; verify the current acceptance records.
- Do not invent legal criteria, usage prices, provider credentials, or token/credit conversion rules.

## Execution and efficiency

- Start with task-relevant files and targeted searches. Expand inspection whenever shared foundations, security, migrations, architectural dependencies, or regression risks require it.
- Follow `AGENTS.md` for the mandatory development loop, source precedence, and project-specific engineering rules.
- Do not duplicate existing documentation or refactor unrelated code.
- Prefer existing dependencies and abstractions. Introduce new ones only when technically justified.
- Do not use subagents for straightforward, self-contained tasks.
- Run focused tests first, then expand verification when changes affect shared foundations, security boundaries, migrations, or broader behavior.
- Never claim unexecuted tests or unverified behavior as successful.

## Completion report

Briefly report:

1. Changes made and modified files.
2. Tests and checks executed, with their results.
3. Blocked, unverified, or incomplete items.
4. Remaining decisions, risks, or required authorization.
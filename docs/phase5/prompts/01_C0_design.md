# Session 1 — C0: design documents and decisions (docs only)

**Paste into:** a NEW Antigravity session. Copy only the text inside the fence.

## Before pasting
- Your tree is clean: `git status --short` prints nothing (commit first if not).
- Expected test baseline (Neon checks it): API 583 passed, 1 skipped; browser 21 passed.

~~~text
# AQ EduUAI — Phase 5 CRT, stage(s) C0. Authorized by the Project Owner.
# Commit mode: do not commit.

You are the implementing agent. The Project Owner (PO) decides; the reviewer (Claude
Code) verifies later, possibly days from now. Everything you do must be reconstructible
from your evidence, report and log entry alone.

## 0. Read first (all of it, before any edit)
1. AGENTS.md and CLAUDE.md.
2. docs/agents/ANTIGRAVITY_OPERATING_RULES.md — binding. Follow R1–R10 exactly.
3. docs/phase5/CRT_IMPLEMENTATION_PLAN.md — the spec of each stage you are authorized
   for (scope, allowlist, tests, mutation proofs, exit), plus §2 decisions, §3
   architecture and §5 phase rules.
4. docs/phase5/CRT_OPEN_DECISIONS.md (from C0 on): the PD-C status. If a PD-C your
   stage depends on is not "PO", STOP (rules R8).
5. docs/phase5/AGENT_LOG.md: what happened before you, and any reviewer notes.
6. docs/frd/AQ-FRD-UAI-CRT-001.md (all), docs/phase4/qta-handoff.md §7–§8,
   docs/phase4/QTA_ARCHITECTURE_AND_DECISIONS.md (§2–§4), docs/PROJECT_CONTEXT.md.
7. The code the stage touches, and the closest existing pattern: qta/ for backend,
   qta.mjs for UI, tests/*/test_q*.py for tests. Reuse helpers; never copy them.

## 1. For EACH authorized stage, in order
a. Preflight evidence into docs/phase5/reports/<stage>/ (rules R4.1). Compare the
   baseline gate with the expected counts (plan §4, or the previous stage's final
   gate in AGENT_LOG.md). Mismatch → STOP.
b. Implement exactly the stage spec. Tests first where a business rule is involved.
c. Focused tests, then the full gate (rules R4.3). Mutation proofs (R4.5).
d. Postflight evidence (R4.2).
e. Report docs/phase5/reports/CRT_<STAGE>_REPORT.md with the EXACT sections of rules
   R5. Section 10 must answer every R7 checklist item, plus:
     X-1 What in the plan or this prompt was unclear, wrong or missing for this stage?
     X-2 What should the NEXT stage know (traps, decisions, numbers)?
     X-3 Any PROV decision you made that the PO should confirm?
f. Update the docs the stage lists (traceability, plan "<STAGE> completion" section,
   status lines). Formal acceptance stays unchanged.
g. Append the AGENT_LOG.md entry (rules R9). Review status: PENDING.
h. Commit only if the commit mode says so (rules R6.4); otherwise print the commands.
i. If anything failed or a STOP condition happened: write the report with BLOCKED,
   append the log entry with status BLOCKED, and stop the whole run (rules R6.2).

## 2. At the very end
Reply with a short summary of each stage: status, final gate counts, the report
path, open NEEDS-PO items, and what the PO should do next. Do not start any stage that
was not authorized above.

## 3. Focus for this session
- C0 is DOCUMENTATION ONLY. Do not create or edit any code, test, migration or asset.
- Create the C0 files listed in the plan (architecture with the numerical example,
  CRT_OPEN_DECISIONS.md, CRT_REQUIREMENTS_TRACEABILITY.md, ADR-0005-crt.md) and the
  report docs/phase5/reports/CRT_C0_REPORT.md (+ evidence folder c0/).
- In CRT_OPEN_DECISIONS.md list PD-C1..PD-C10 with status "REC (awaiting PO)".
- In report §10, critique each PD-C (agree / disagree + reason).
- A full gate run is not needed for docs only: run the static checks
  (python scripts/verify_frontend_assets.py) and say "docs only — full gate not run".
- END YOUR REPLY with a short table: PD-C id | recommendation in one line | your opinion,
  and the sentence "Waiting for the PO to confirm PD-C1..PD-C10." Then stop.
~~~

## After it finishes
1. Read Neon's final table and, if you want, `docs/phase5/CRT_OPEN_DECISIONS.md`.
2. In the **same** session, paste the confirmation from [02_C0_confirm_decisions.md](02_C0_confirm_decisions.md).

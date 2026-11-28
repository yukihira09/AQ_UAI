# Session 3 — C3: balance engine + QTA integration (alone)

**Paste into:** a NEW Antigravity session. Copy only the text inside the fence.

## Before pasting
- Your tree is clean: `git status --short` prints nothing (commit first if not).
- C1 and C2 are committed and pushed, and neither is BLOCKED in the agent log.

~~~text
# AQ EduUAI — Phase 5 CRT, stage(s) C3. Authorized by the Project Owner.
# Commit mode: commit after each stage.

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
- This is the ONLY stage allowed to edit qta/ code. It has the highest regression risk.
- Every QTA test that existed before must still pass. If an existing QTA test must change,
  it must be one the plan's C3 allowlist permits (pinned key set or recomputed number),
  listed in report §6 with file, line, before/after and why.
- Report §7 must contain a line exactly like:
  "QTA regression: <N> pre-existing QTA tests, 0 failed, 0 removed, <K> edited (listed in §6)".
  Count the tests in apps/api/tests/*/test_q*.py and tests/browser/test_qta*.py.
~~~

## After it finishes
1. Neon has made one commit per stage. Check: `git log --oneline -4` shows lines starting with `CRT C…`.
2. Check: `git status --short` prints nothing.
3. Open `docs/phase5/AGENT_LOG.md` and read the newest entries. Each must say `status: IMPLEMENTED-AWAITING-REVIEW`, not `BLOCKED`.
4. If all is fine: `git push origin main`.
5. If an entry says BLOCKED: do **not** start the next file. Read the "Blocked" part of that stage's report and decide, or wait for the reviewer.
6. **Extra C3 check (this is what "check the QTA test counts" means).** Open `docs/phase5/reports/CRT_C3_REPORT.md` §7 and find the line `QTA regression: … 0 failed, 0 removed …`. Also check that the final API number is **not smaller** than the baseline number in the same table. If either looks wrong, stop and wait for the reviewer.

Next: [05_C4_api.md](05_C4_api.md).

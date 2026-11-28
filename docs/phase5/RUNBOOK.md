# Phase 5 CRT — step-by-step runbook for the Project Owner

**What this is:** the exact order of Antigravity sessions for the last module, with what to paste and what to check after each. You do not need to edit any prompt. Each file in [prompts/](prompts/) is ready to paste.

**The idea in one paragraph.** The module is built in 7 stages (C0–C6), but you only run **5 Antigravity sessions**, because some small stages share a session. In each session the agent:
1. builds its stage(s);
2. runs all the tests;
3. writes a report;
4. adds a line to the log [AGENT_LOG.md](AGENT_LOG.md);
5. from session 2 on, makes **one local Git commit per stage**. You only check and `git push`. In session 1 you commit yourself.

If something goes wrong, the agent writes **BLOCKED** in the log and stops. Then you don't continue; you wait for the reviewer.

## The 5 sessions

| # | Paste this file (into a NEW session) | Stages | Who commits | Your check afterwards |
| --- | --- | --- | --- | --- |
| 1 | [01_C0_design.md](prompts/01_C0_design.md), then in the **same** session [02_C0_confirm_decisions.md](prompts/02_C0_confirm_decisions.md) | C0 (design docs + your decisions) | **You** (commands are in file 02) | Read the decision table and confirm (Option A = accept all) |
| 2 | [03_C1_C2_rbac_and_ledger.md](prompts/03_C1_C2_rbac_and_ledger.md) | C1 roles/permissions, then C2 ledger table | Agent (1 commit per stage) | Log says no BLOCKED; `git push` |
| 3 | [04_C3_balances_qta.md](prompts/04_C3_balances_qta.md) | C3 balance calculation + QTA link | Agent | Same, **plus** the QTA regression line (below) |
| 4 | [05_C4_api.md](prompts/05_C4_api.md) | C4 grant / revoke API | Agent | Log says no BLOCKED; `git push` |
| 5 | [06_C5_C6_ui_and_handoff.md](prompts/06_C5_C6_ui_and_handoff.md) | C5 admin screen, then C6 verification + handoff | Agent | Same; then wait for the reviewer |

Run them **in this order**. Start the next session only after the previous one is pushed and not BLOCKED.

## The standard check after sessions 2–5 (about 2 minutes)

```bash
cd /home/huydev/Project/Intern/aq_uai
git log --oneline -4        # newest lines start with "CRT C…" (one per stage of the session)
git status --short          # prints nothing
```

Then open `docs/phase5/AGENT_LOG.md` and scroll to the bottom. The newest entries must say `status: IMPLEMENTED-AWAITING-REVIEW`.
- **All good:** run `git push origin main`, then start the next session.
- **Any entry says `BLOCKED`:** stop. Open that stage's report (the path is in the log entry) and read section 9, "Blocked". Either answer the agent's question in the same session, or wait for the reviewer.

## The extra check after session 3 (C3 touches the finished QTA module)

Open `docs/phase5/reports/CRT_C3_REPORT.md`, section 7. Two things must be true:
1. There is a line like `QTA regression: 61 pre-existing QTA tests, 0 failed, 0 removed, 2 edited (listed in §6)`. The important parts are **0 failed** and **0 removed**.
2. In the results table, the final "API passed" number is **equal to or larger than** the baseline number. Tests may be added, never lost.

If either is not true: don't push. Wait for the reviewer.

## If the agent asks you something mid-session

The agent may only stop to ask. It must never guess a decision. Answer in plain words in the same session. If you're unsure, it is always safe to answer: *"Stop here, mark the stage BLOCKED with this question, and do not continue."*

## Things you never need to do

- Edit the prompt files.
- Run tests yourself. The agent runs them, and the reviewer re-runs them later.
- Touch Docker or your `aq-uai-dev` stack. The upgrade of your real stack to the CRT database version is done later, after review, following `crt-handoff.md`.

## When the reviewer is available again

Say **"catch up on Phase 5"**. The reviewer reads the log and the commits, reviews each stage in order, fixes problems, and runs the Docker rehearsal of your upgrade path.

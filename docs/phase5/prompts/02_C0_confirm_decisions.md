# Session 1 (continued) — confirm the decisions (PD-C1..PD-C10)

**Paste into:** the SAME session as C0, after it has finished.

## Option A — accept all recommendations (simplest)

~~~text
PO decision (2026-11-28): PD-C1, PD-C2, PD-C3, PD-C4, PD-C5, PD-C6, PD-C7, PD-C8, PD-C9 and
PD-C10 are approved as recommended in docs/phase5/CRT_IMPLEMENTATION_PLAN.md §2.
Record exactly this sentence in docs/phase5/CRT_OPEN_DECISIONS.md (status "PO",
date 2026-11-28, provenance "PO in chat") and append an AGENT_LOG.md entry
"C0 decisions confirmed". Change nothing else. Then stop.
~~~

## Option B — change some (edit the lines, keep the rest)

~~~text
PO decision (2026-11-28): PD-C1..PD-C10 are approved as recommended in
docs/phase5/CRT_IMPLEMENTATION_PLAN.md §2, EXCEPT:
- PD-C5: central admins only; no unit-head role in Phase 5.
- PD-C3: revocations may only take back granted amounts, never the group base.
Record these words exactly in docs/phase5/CRT_OPEN_DECISIONS.md (status "PO",
date 2026-11-28, provenance "PO in chat"), update the architecture doc where the
changed decisions are described, append an AGENT_LOG.md entry "C0 decisions confirmed",
and stop.
~~~

(The two EXCEPT lines are only examples. Delete the ones you don't want.)

## After it finishes — commit C0 yourself

```bash
cd /home/huydev/Project/Intern/aq_uai
git status --short          # should list only docs/ files
git add -A
git commit -m "CRT C0: design docs, PD-C1..10 confirmed"
git push origin main
```

Next: [03_C1_C2_rbac_and_ledger.md](03_C1_C2_rbac_and_ledger.md).

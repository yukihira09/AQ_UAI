# AQ EduUAI — AI management modules (prototype)

AQ EduUAI covers the **Quản lý AI & Chi phí** (AI & cost management) part of the AQ EduSmart product family. This repository implements its three menus as a working prototype:

| Menu (admin UI) | FRD | What it does |
| --- | --- | --- |
| **Cấu hình Nhà cung cấp & Mô hình AI** (`#mdl`) | [AQ-FRD-UAI-MDL-001](docs/frd/AQ-FRD-UAI-MDL-001.md) | Register AI providers and models, store connection secrets encrypted, run real connection tests, choose primary and fallback models, record data-protection agreements and risk levels |
| **Hạn mức AI theo Nhóm tài khoản** (`#qta`) | [AQ-FRD-UAI-QTA-001](docs/frd/AQ-FRD-UAI-QTA-001.md) | Set the school's monthly budget, set per-model monthly quotas for account groups (additive across groups), look up a person's entitlement, suspend and restore a person, monthly reset |
| **Cấp / Thu hồi Hạn mức** (`#crt`) | [AQ-FRD-UAI-CRT-001](docs/frd/AQ-FRD-UAI-CRT-001.md) | Grant extra quota to, or revoke quota from, one person for the current month, with a decision number, in an append-only ledger |

All quantities use one abstract unit, **"đơn vị hạn mức"**. No token or currency conversion is defined; the FRDs don't specify one.

## Current status

| Item | Status |
| --- | --- |
| Shared foundation (sign-in, accounts, units, groups, roles, audit log) | Done. Built in-project because the product framework was not yet available (see [handoff report](docs/handoff/AQ_EduUAI_REPORT.md) §1) |
| MDL, QTA, CRT | Implemented and technically verified; all `Must` requirements covered by automated tests and manual test runs |
| Automated gate | API **647 passed, 1 skipped**; browser (Chromium) **27 passed** |
| Database version | Alembic head `0010_crt_ledger` |
| Formal acceptance | **0/33**: acceptance belongs to Dev / Tech lead ([acceptance matrix](docs/acceptance-matrix.md)) |
| Handover deliverables | [AC checklist](docs/handoff/AC_CHECKLIST.md) · [Short report + reuse direction](docs/handoff/AQ_EduUAI_REPORT.md) · internal demo pending |

The one skipped test is an opt-in test against a paid external AI vendor. It is skipped by design.

Known limits (details in the [handoff report](docs/handoff/AQ_EduUAI_REPORT.md) §4):
- Real AI usage is not metered yet; "đã dùng" shows *Chưa tích hợp đo tiêu thụ thực tế*.
- Connection tests use a synthetic HTTPS demo provider, not a paid vendor.
- `FR-CRT-031` (auto-revoke when an account is locked) and the other CRT `Should` items are not implemented.

The original prototype pages under `apps/web/` (`#module1..3`) are the preserved **browser-only simulation** supplied at the start. The real, database-backed modules are in the **administration website**.

## Architecture in one picture

```text
Browser ── nginx (web) ──┬── /            original prototype pages (apps/web, unchanged)
                         ├── admin.localhost  administration website (apps/admin, plain JS modules)
                         └── /api/v1/...   FastAPI (apps/api) ── PostgreSQL 18
                                                │
                                                └── HTTPS ── AI providers (demo provider in development)
```

- **Backend:** Python 3.12, FastAPI, SQLAlchemy 2, Alembic migrations, PostgreSQL 18.
- **Single versioned API:** `/api/v1` (`auth`, `users`/`units`/`groups`/`roles`/`audit-events`, `mdl`, `qta`, `crt`). Interactive OpenAPI docs are at `http://localhost:8001/docs`.
- **Security model:** server-side sessions, CSRF tokens and an exact-Origin check on every write, role-based permissions (global or per unit), and an audit event in the same transaction as each change.
- **Database protection:**
  - The API connects with a restricted database role.
  - Ledgers and history tables are append-only at the database-permission level, not only in code.
  - Provider secrets are envelope-encrypted.

Design records: [Blueprint](docs/architecture/BLUEPRINT_v1.md) · ADRs [0002 foundation](docs/architecture/ADR-0002-phase2-shared-foundation.md), [0003 MDL](docs/architecture/ADR-0003-mdl.md), [0004 QTA](docs/architecture/ADR-0004-qta.md), [0005 CRT](docs/architecture/ADR-0005-crt.md).

## Run it locally

Requirements: Docker with Docker Compose, Python 3 (only to generate keys). Everything runs on `localhost` only.

### 1. Create `.env`

```bash
cp -n .env.example .env
```

Open `.env` and replace every `CHANGE_THIS_…` value:
- `POSTGRES_PASSWORD`, `AQ_UAI_MIGRATION_PASSWORD`, `AQ_UAI_RUNTIME_PASSWORD`: three **different** passwords.
- `AQ_UAI_AUTH_THROTTLE_KEY`: generate one with `python3 -c "import secrets; print(secrets.token_hex(32))"`.
- The MDL secret-encryption key. Generate the line below, put it in `.env`, and set `AQ_UAI_MDL_CREDENTIAL_ACTIVE_KEY_ID=k1`. **Keep a copy of this key**: without it, stored provider secrets cannot be decrypted.
  ```bash
  python3 -c "import base64,os; print('AQ_UAI_MDL_CREDENTIAL_KEYS=k1:' + base64.b64encode(os.urandom(32)).decode())"
  ```
- *(Optional, for demos)* the synthetic AI provider key:
  ```bash
  python3 -c "import secrets; print('AQ_DEMO_PROVIDER_API_KEY=demo-' + secrets.token_urlsafe(24))"
  ```

Never commit `.env`. It is ignored by Git.

### 2. Start

```bash
bash scripts/dev-up.sh --demo-provider   # with the synthetic AI provider (recommended for demos)
# or
bash scripts/dev-up.sh                   # without it
```

The script builds the images, applies database migrations and starts everything. Run it again after pulling new code. It keeps your data.

| Address | What |
| --- | --- |
| http://admin.localhost:8000 | **Administration website**: the three AI menus live here |
| http://localhost:8000/#module1 | Original prototype pages (simulation only) |
| http://localhost:8001/docs | Interactive API documentation |
| http://localhost:8000/api/v1/health | API health check |

### 3. Create the first administrator (empty database only)

```bash
docker compose --env-file .env -f infra/compose.yaml run --rm --no-deps migrate \
  python -m aq_uai_api.auth.operator bootstrap
```

The command asks for the institution, first unit, admin username and a temporary password (12–128 characters). Sign in at the admin website, change the password, then sign in again.

### 4. Give people access to the AI menus

The first administrator (`FOUNDATION_ADMIN`) manages accounts, units, groups and roles, but has **no access to the AI menus by design**. In **Tài khoản**, assign roles to users:

| Menu | Roles |
| --- | --- |
| MDL | `AI_MODEL_ADMIN` |
| QTA | `AI_QUOTA_ADMIN` (manage), `AI_QUOTA_VIEWER` (read, whole school or one unit) |
| CRT | `AI_ALLOCATION_ADMIN` (whole school), `AI_ALLOCATION_UNIT_ADMIN` (one unit), `AI_ALLOCATION_VIEWER` (read) |

A typical demo flow:
1. **MDL:** register the demo provider (type **Nội bộ**, address `https://demo-provider:8443/v1`, Bearer token = your `AQ_DEMO_PROVIDER_API_KEY`) and the models `demo-chat` / `demo-chat-mini`, then run a connection test.
2. **QTA:** record the school's monthly budget, sync groups, then set quotas per group and model.
3. **CRT:** grant extra quota to a person, or revoke it.

Step-by-step guides with expected results:
- [MDL handoff](docs/phase3/mdl-handoff.md)
- [QTA handoff](docs/phase4/qta-handoff.md), including the monthly-reset schedule
- [CRT handoff](docs/phase5/crt-handoff.md)

### Stop

```bash
bash scripts/dev-down.sh        # stops the stack and keeps the database
```

Before upgrading an existing installation, take a backup. Each handoff document starts with the exact backup and upgrade commands.

## Tests

The full gate runs static checks, all API tests against a throwaway PostgreSQL, and real-browser (Chromium) tests behind nginx. It never touches your running stack.

```bash
python3.12 -m venv .venv && source .venv/bin/activate
python -m pip install -e './apps/api[dev]' -r tests/browser/requirements.txt
python -m playwright install chromium
AQ_PHASE2_PYTHON=python AQ_PHASE2_PG_BIN=/usr/lib/postgresql/18/bin bash scripts/verify_phase2.sh
```

It needs Python 3.12, Node.js, nginx and PostgreSQL 18 binaries, and takes about 25 minutes. Quick checks:

```bash
python3 scripts/verify_frontend_assets.py
for f in apps/admin/assets/*.mjs; do node --check "$f"; done
python -m pytest -q apps/api/tests/unit
```

GitHub Actions runs the same gates on every push to `main` and on every pull request ([.github/workflows/ci.yml](.github/workflows/ci.yml)).

## Repository layout

```text
apps/api/          FastAPI application
  src/aq_uai_api/    auth, authorization, directory, mdl, qta, crt, db, api/v1
  migrations/        Alembic migrations 0001 … 0010 (the only source of schema changes)
  tests/             unit + PostgreSQL integration tests
apps/admin/        Administration website (Vietnamese, plain ES modules: mdl.mjs, qta.mjs, crt.mjs …)
apps/web/          Original prototype pages (preserved unchanged; SHA-256 manifests in docs/prototype/)
infra/             Docker Compose, nginx, synthetic demo AI provider
tests/browser/     Playwright browser, upgrade, restart and restore tests
scripts/           dev-up / dev-down, full gate, verification helpers
docs/
  frd/               The three FRDs (canonical copies)
  handoff/           Deliverables for the Tech lead (AC checklist, report)
  phase2 … phase5/   Plans, decisions, stage reports and handoffs per module
  architecture/      Blueprint and ADRs
  acceptance-matrix.md  Formal acceptance record
```

## Contributing (people and coding agents)

- Rules: [AGENTS.md](AGENTS.md). Coding agents must also follow [docs/agents/ANTIGRAVITY_OPERATING_RULES.md](docs/agents/ANTIGRAVITY_OPERATING_RULES.md).
- Onboarding and evidence levels: [docs/PROJECT_CONTEXT.md](docs/PROJECT_CONTEXT.md).
- Schema changes go through Alembic migrations only. Do not modify `apps/web/`. Never commit `.env` or real credentials.
- Automated tests, manual test runs and formal acceptance are recorded separately. Passing tests are not acceptance.

## Security note

This is a **development prototype**: ports bind to `localhost`, and the demo settings allow local HTTP sign-in. Do not expose it to the internet as-is. A production deployment (HTTPS domain, real secrets, no demo provider) needs a separate review.

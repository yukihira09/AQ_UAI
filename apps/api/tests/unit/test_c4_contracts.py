"""Stage C4 contracts without a database: CRT error codes, details, OpenAPI & strict inputs."""

from datetime import UTC, datetime
from uuid import uuid4

import pytest
import test_q2_contracts as q2
from fastapi.testclient import TestClient
from pydantic import ValidationError

from aq_uai_api.api.errors import DomainError, ErrorCode
from aq_uai_api.crt import schemas
from aq_uai_api.main import create_app

CRT_CODES = [
    "CRT_BUDGET_NOT_RECORDED",
    "CRT_EXCEEDS_REMAINING",
    "CRT_EXCEEDS_BALANCE",
    "CRT_TARGET_NOT_ELIGIBLE",
    "CRT_REQUEST_KEY_REUSED",
]


@pytest.fixture(scope="module")
def openapi():
    return create_app().openapi()


def test_crt_error_codes_are_appended_after_qta_codes_with_unique_values():
    names = [code.name for code in ErrorCode]
    qta_end = names.index("QTA_PERIOD_NOT_OPEN") + 1
    assert names[qta_end:] == CRT_CODES
    assert len({code.value for code in ErrorCode}) == len(names)
    assert ErrorCode.CRT_BUDGET_NOT_RECORDED.value[0] == 409
    assert ErrorCode.CRT_EXCEEDS_REMAINING.value[0] == 409
    assert ErrorCode.CRT_EXCEEDS_BALANCE.value[0] == 409
    assert ErrorCode.CRT_TARGET_NOT_ELIGIBLE.value[0] == 422
    assert ErrorCode.CRT_REQUEST_KEY_REUSED.value[0] == 409


def test_crt_numeric_error_details_accept_non_negative_ints_and_reject_invalid():
    assert DomainError(ErrorCode.CRT_EXCEEDS_REMAINING, {"remaining": 200}).details == {
        "remaining": 200
    }
    assert DomainError(ErrorCode.CRT_EXCEEDS_REMAINING, {"remaining": 0}).details == {
        "remaining": 0
    }
    assert DomainError(ErrorCode.CRT_EXCEEDS_BALANCE, {"revocable": 1300}).details == {
        "revocable": 1300
    }
    assert DomainError(ErrorCode.CRT_EXCEEDS_BALANCE, {"revocable": 0}).details == {"revocable": 0}
    for invalid in (
        {"remaining": -1},
        {"remaining": True},
        {"remaining": "200"},
        {"remaining": 1.5},
        {"revocable": -1},
        {"revocable": False},
        {"revocable": "1300"},
        {"note": "free text"},
    ):
        with pytest.raises(ValueError):
            DomainError(ErrorCode.CRT_EXCEEDS_REMAINING, invalid)


def test_crt_path_is_private_and_sets_no_store_cache_header():
    app = create_app()

    @app.get("/api/v1/crt/probe")
    def probe():
        raise DomainError(ErrorCode.CRT_EXCEEDS_REMAINING, {"remaining": 200})

    with TestClient(app) as browser:
        response = browser.get("/api/v1/crt/probe")
    assert response.status_code == 409
    assert response.headers["Cache-Control"] == "no-store"
    body = response.json()
    assert body["code"] == "CRT_EXCEEDS_REMAINING"
    assert body["details"] == {"remaining": 200}
    assert response.headers["X-Request-ID"] == body["request_id"]


def test_crt_openapi_routes_exact_and_no_mutation_verbs(openapi):
    paths = {path: set(ops) for path, ops in openapi["paths"].items() if "/crt" in path}
    assert paths == {
        "/api/v1/crt/budget": {"get"},
        "/api/v1/crt/users": {"get"},
        "/api/v1/crt/users/{user_id}/balances": {"get"},
        "/api/v1/crt/grants": {"post"},
        "/api/v1/crt/revocations": {"post"},
        "/api/v1/crt/ledger": {"get"},
    }
    # FR-CRT-030 / RULE-CRT-05: append-only ledger — zero PUT, PATCH, or DELETE anywhere under /crt.
    for path, methods in paths.items():
        assert not (methods & {"put", "patch", "delete"}), (path, methods)


def test_crt_openapi_has_no_forbidden_identifiers_and_enforces_strict_inputs(openapi):
    """C5-style identifier check on /api/v1/crt: zero forbidden words (except consumption output pair)."""
    all_schemas = openapi["components"]["schemas"]
    request_roots: set[str] = set()
    response_roots: set[str] = set()
    violations: list[tuple[str, str, str]] = []

    for path, path_item in openapi["paths"].items():
        if "/crt" not in path:
            continue
        for segment in path.split("/"):
            cleaned = segment.strip("{}")
            if cleaned and q2._is_forbidden_identifier(cleaned):
                violations.append((path, "path_segment", cleaned))
        path_params = path_item.get("parameters", [])
        for method, operation in path_item.items():
            if not isinstance(operation, dict) or method == "parameters":
                continue
            for param in [*path_params, *operation.get("parameters", [])]:
                param_name = param.get("name", "")
                if q2._is_forbidden_identifier(param_name):
                    violations.append((f"{method.upper()} {path}", "parameter", param_name))
                for enum_val in q2._collect_enum_values(param.get("schema", {})):
                    if q2._is_forbidden_identifier(enum_val):
                        violations.append((f"{method.upper()} {path}", "param_enum", enum_val))
                request_roots.update(q2._collect_refs(param))
            if "requestBody" in operation:
                request_roots.update(q2._collect_refs(operation["requestBody"]))
            if "responses" in operation:
                response_roots.update(q2._collect_refs(operation["responses"]))

    request_schemas = q2._expand_refs(request_roots, all_schemas)
    response_schemas = q2._expand_refs(response_roots, all_schemas)
    for name in all_schemas:
        if name in dir(schemas):
            model = getattr(schemas, name, None)
            if isinstance(model, type) and issubclass(model, schemas.Output):
                response_schemas.add(name)
            else:
                request_schemas.add(name)

    assert request_schemas and response_schemas
    for name in sorted(request_schemas):
        violations.extend(q2._schema_identifier_violations(name, all_schemas[name], is_response=False))
    for name in sorted(response_schemas - request_schemas):
        violations.extend(q2._schema_identifier_violations(name, all_schemas[name], is_response=True))
    assert not violations, violations

    # Strict input validation: PD-C2 forbids any month/period/cycle field in write payloads.
    valid_payload = {
        "user_id": str(uuid4()),
        "model_id": str(uuid4()),
        "amount": 500,
        "decision_number": "QD-2026-101",
        "request_key": str(uuid4()),
    }
    parsed = schemas.CrtTransactionCreate.model_validate(valid_payload)
    assert parsed.amount == 500 and parsed.decision_number == "QD-2026-101"

    for extra_key in (
        "month",
        "period",
        "period_month",
        "semester",
        "cycle",
        "kind",
        "actor_id",
        "price",
        "token",
        "credit",
        "consumption",
        "extra",
    ):
        with pytest.raises(ValidationError):
            schemas.CrtTransactionCreate.model_validate(valid_payload | {extra_key: "2026-11"})

    for invalid_patch in (
        {"amount": 0},
        {"amount": -10},
        {"amount": 1_000_000_001},
        {"amount": True},
        {"amount": "500"},
        {"decision_number": ""},
        {"decision_number": "   "},
        {"decision_number": "A" * 129},
        {"decision_number": "QD\x00-1"},
        {"decision_date": 20261115},
        {"decision_date": datetime(2026, 11, 15, tzinfo=UTC)},
        {"decision_date": "not-a-date"},
        {"approver": "   "},
        {"fund_source": ""},
        {"note": "   "},
        {"request_key": "not-a-uuid"},
    ):
        with pytest.raises(ValidationError):
            schemas.CrtTransactionCreate.model_validate(valid_payload | invalid_patch)

    # Query filter strictness.
    assert schemas.CrtUserFilters.model_validate({"q": "alice", "revocable_only": True})
    with pytest.raises(ValidationError):
        schemas.CrtUserFilters.model_validate({"semester": "HK1"})

    assert schemas.CrtLedgerFilters.model_validate({"month": "2026-11", "kind": "GRANT"})
    for bad_filter in ({"kind": "ADJUST"}, {"period": "2026-11"}, {"extra": "1"}):
        with pytest.raises(ValidationError):
            schemas.CrtLedgerFilters.model_validate(bad_filter)

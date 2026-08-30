"""
Integration tests against a real (test) Postgres database -- no mocking
of the DB or the retrieval/ingestion pipeline. The only thing mocked is
the LLM generation call itself (via the same provider-override hook the
app exposes for this purpose), because this environment has no way to
run a real Ollama instance. Embeddings, chunking, pgvector search,
versioning, and permission filtering are all exercised for real.

Run with:  DATABASE_URL=... python -m pytest tests/ -v
"""
import os
import tempfile

import pytest
from fastapi.testclient import TestClient

from app.database import Base, engine, SessionLocal
from app.llm.base import LLMProvider
from app.llm.factory import set_llm_provider_override, reset_llm_provider_cache
from app.main import app
from app.auth.security import hash_password
from app.models.org import User, Employee
from app.models.enums import UserRole


class EchoContextLLM(LLMProvider):
    """Deterministic stand-in for Ollama: returns the raw context it was
    given so tests can assert on retrieval content flowing all the way
    through to the final answer, without depending on real model
    generation quality."""

    def generate(self, *, system_prompt: str, user_prompt: str) -> str:
        return user_prompt

    def health_check(self) -> bool:
        return True


@pytest.fixture(scope="module", autouse=True)
def _setup_db():
    Base.metadata.create_all(bind=engine)
    # Clean slate: this suite may have left rows from earlier runs (e.g. a
    # crashed run) which would otherwise pollute retrieval-ranking
    # assertions. nexora_test is a disposable test database.
    db = SessionLocal()
    from sqlalchemy import text as _text
    db.execute(_text(
        "TRUNCATE users, employees, teams, projects, documents, document_versions, "
        "document_chunks, onboarding_templates, onboarding_tasks, employee_onboarding_tasks, "
        "tickets, access_requests, channels, channel_messages, audit_logs, conversations, "
        "messages, message_sources, feedback, document_conflicts, knowledge_gaps "
        "RESTART IDENTITY CASCADE"
    ))
    db.commit()
    db.close()

    set_llm_provider_override(EchoContextLLM())
    yield
    reset_llm_provider_cache()


@pytest.fixture()
def client():
    return TestClient(app)


@pytest.fixture()
def admin_and_employee():
    import uuid
    suffix = uuid.uuid4().hex[:8]
    db = SessionLocal()
    admin_email = f"test-admin-{suffix}@nexora.local"
    employee_email = f"test-employee-{suffix}@nexora.local"

    admin_user = User(email=admin_email, hashed_password=hash_password("pass1234"), role=UserRole.ADMIN)
    db.add(admin_user)
    db.flush()
    admin_emp = Employee(user_id=admin_user.id, full_name="Test Admin", department="Platform", job_title="Admin")
    db.add(admin_emp)

    emp_user = User(email=employee_email, hashed_password=hash_password("pass1234"), role=UserRole.EMPLOYEE)
    db.add(emp_user)
    db.flush()
    emp = Employee(user_id=emp_user.id, full_name="Test Employee", department="Engineering", job_title="Backend Developer")
    db.add(emp)
    db.commit()
    yield {"admin_email": admin_email, "employee_email": employee_email}
    db.close()


def _login(client, email):
    r = client.post("/api/auth/login", json={"email": email, "password": "pass1234"})
    assert r.status_code == 200, r.text
    return r.json()["access_token"]


def test_health_check(client):
    r = client.get("/api/health")
    assert r.status_code == 200
    assert r.json()["database"] is True


def test_login_wrong_password_rejected(client, admin_and_employee):
    r = client.post("/api/auth/login", json={"email": admin_and_employee["employee_email"], "password": "wrong"})
    assert r.status_code == 401


def test_employee_cannot_access_admin_only_endpoint(client, admin_and_employee):
    token = _login(client, admin_and_employee["employee_email"])
    r = client.get("/api/analytics", headers={"Authorization": f"Bearer {token}"})
    assert r.status_code == 403


def _upload_doc(client, admin_token, *, title, text, existing_document_id=None):
    with tempfile.NamedTemporaryFile(mode="w", suffix=".md", delete=False) as f:
        f.write(text)
        path = f.name
    try:
        with open(path, "rb") as fh:
            data = {"title": title, "category": "HR", "allowed_roles": ""}
            if existing_document_id:
                data["existing_document_id"] = existing_document_id
            r = client.post(
                "/api/documents/upload",
                headers={"Authorization": f"Bearer {admin_token}"},
                data=data,
                files={"file": ("policy.md", fh, "text/markdown")},
            )
        return r
    finally:
        os.unlink(path)


def test_dynamic_document_update_demo(client, admin_and_employee):
    """This is THE core demo scenario (spec Section 10 / 48 A-C):
    upload v1 -> ask -> get v1 answer -> upload v2 -> ask same question
    -> get v2 answer, entirely through ingestion + versioning + retrieval,
    with no conditional logic keyed to document content anywhere."""
    import uuid

    admin_token = _login(client, admin_and_employee["admin_email"])
    employee_token = _login(client, admin_and_employee["employee_email"])
    emp_headers = {"Authorization": f"Bearer {employee_token}"}

    # Unique per run so leftover documents from prior test runs (this
    # suite doesn't truncate between runs) never contaminate retrieval.
    doc_title = f"Test Leave Policy {uuid.uuid4().hex[:8]}"

    # --- Upload v1 ---
    v1_text = (
        f"# {doc_title}\n\n"
        "## Casual Leave\n\nEmployees are entitled to 12 casual leave days per year.\n"
    )
    r = _upload_doc(client, admin_token, title=doc_title, text=v1_text)
    assert r.status_code == 200, r.text
    doc = r.json()
    assert doc["current_version"]["is_current"] is True
    document_id = doc["id"]

    # --- Ask the question against v1 ---
    r = client.post("/api/chat", headers=emp_headers, json={"message": f"How many casual leave days does the {doc_title} give?"})
    assert r.status_code == 200, r.text
    answer_v1 = r.json()
    assert answer_v1["sources"], "Expected the v1 policy to be retrieved as a source"
    assert "12" in answer_v1["answer"]
    assert "15" not in answer_v1["answer"]

    # --- Upload v2 as a new version of the SAME document ---
    v2_text = (
        f"# {doc_title}\n\n"
        "## Casual Leave\n\nEmployees are entitled to 15 casual leave days per year.\n"
    )
    r = _upload_doc(client, admin_token, title=doc_title, text=v2_text, existing_document_id=document_id)
    assert r.status_code == 200, r.text
    doc_v2 = r.json()
    assert doc_v2["current_version"]["version_number"] == 2
    assert doc_v2["version_count"] == 2, "Old version must be preserved, not replaced"

    # --- Ask the exact same question again ---
    r = client.post("/api/chat", headers=emp_headers, json={"message": f"How many casual leave days does the {doc_title} give?"})
    assert r.status_code == 200, r.text
    answer_v2 = r.json()
    assert "15" in answer_v2["answer"], answer_v2["answer"]
    assert "12" not in answer_v2["answer"], "Old version must not leak into retrieval once superseded"


def test_low_confidence_returns_dont_know(client, admin_and_employee):
    employee_token = _login(client, admin_and_employee["employee_email"])
    r = client.post(
        "/api/chat",
        headers={"Authorization": f"Bearer {employee_token}"},
        json={"message": "What is the airspeed velocity of an unladen swallow on Jupiter?"},
    )
    assert r.status_code == 200
    body = r.json()
    assert "couldn't find enough information" in body["answer"]
    assert body["sources"] == []


def test_ticket_creation_via_agent(client, admin_and_employee):
    employee_token = _login(client, admin_and_employee["employee_email"])
    r = client.post(
        "/api/chat",
        headers={"Authorization": f"Bearer {employee_token}"},
        json={"message": "I need VPN access please"},
    )
    assert r.status_code == 200
    body = r.json()
    assert "ticket" in body["answer"].lower()
    assert body["tool_calls"][0]["tool"] == "create_ticket"

    # Verify it's actually visible via the tickets API too.
    r2 = client.get("/api/tickets", headers={"Authorization": f"Bearer {employee_token}"})
    assert r2.status_code == 200
    assert any(t["category"] == "VPN_ACCESS" for t in r2.json())

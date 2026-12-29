"""Comprehensive tests for the replicated Ultron Brain inside Nexora HRMS:
- Schema conversion (Gemini vs OpenAI/Groq/xAI Grok + tool budget)
- Multi-provider ladder prioritization + cooldown failover
- Multi-round cognitive loop executing real HR employee & manager actions in DB
- RBAC gating on elevated manager/HR actions and AI Brain config endpoints
- SSE streaming endpoint (/api/chat/stream) and fallback resilience
"""
import uuid
from datetime import date, timedelta

import pytest
from fastapi.testclient import TestClient

from app.auth.security import hash_password
from app.brain import ladder, schema as brain_schema
from app.brain.engine import run_ultron_brain
from app.brain.tools import ToolExecContext, declarations_for_role, execute_tool
from app.database import Base, SessionLocal, engine
from app.llm.factory import reset_llm_provider_cache
from app.main import app
from app.models.brain import BrainConfig
from app.models.enums import LeaveRequestStatus, OnboardingTaskStatus, UserRole
from app.models.hrms import AttendanceRecord, LeaveBalance, LeaveRequest, LeaveType
from app.models.onboarding import EmployeeOnboardingTask, OnboardingTask, OnboardingTemplate
from app.models.org import Employee, User


@pytest.fixture(scope="module", autouse=True)
def _ensure_tables():
    Base.metadata.create_all(bind=engine)
    reset_llm_provider_cache()
    ladder.reset_cooldowns()
    yield
    ladder.reset_cooldowns()


def _create_staff_pair(db):
    suf = uuid.uuid4().hex[:8]
    mgr_u = User(email=f"mgr-{suf}@nexora.local", hashed_password=hash_password("pass1234"), role=UserRole.MANAGER)
    db.add(mgr_u)
    db.flush()
    mgr_e = Employee(user_id=mgr_u.id, full_name=f"Manager {suf}", department="Engineering", job_title="Engineering Manager")
    db.add(mgr_e)
    db.flush()

    emp_u = User(email=f"emp-{suf}@nexora.local", hashed_password=hash_password("pass1234"), role=UserRole.EMPLOYEE)
    db.add(emp_u)
    db.flush()
    emp_e = Employee(
        user_id=emp_u.id,
        full_name=f"Employee {suf}",
        department="Engineering",
        job_title="Backend Developer",
        manager_id=mgr_e.id,
    )
    db.add(emp_e)
    db.flush()

    admin_u = User(email=f"adm-{suf}@nexora.local", hashed_password=hash_password("pass1234"), role=UserRole.ADMIN)
    db.add(admin_u)
    db.flush()
    admin_e = Employee(user_id=admin_u.id, full_name=f"Admin {suf}", department="Platform", job_title="Admin")
    db.add(admin_e)
    db.flush()

    # Ensure Casual Leave & Sick Leave types exist cleanly
    cl = db.query(LeaveType).filter(LeaveType.code == "CL").first()
    if not cl:
        cl = LeaveType(name="Casual Leave", code="CL", default_days=12)
        db.add(cl)
        db.flush()
    sl = db.query(LeaveType).filter(LeaveType.code == "SL").first()
    if not sl:
        sl = LeaveType(name="Sick Leave", code="SL", default_days=10)
        db.add(sl)
        db.flush()

    db.add(LeaveBalance(employee_id=emp_e.id, leave_type_id=cl.id, year=2026, allocated_days=12.0, used_days=1.0, pending_days=0.0))
    db.add(LeaveBalance(employee_id=emp_e.id, leave_type_id=sl.id, year=2026, allocated_days=10.0, used_days=0.0, pending_days=0.0))

    # Onboarding task for employee
    tpl = db.query(OnboardingTemplate).filter(OnboardingTemplate.role_name == f"Role-{suf}").first()
    if not tpl:
        tpl = OnboardingTemplate(role_name=f"Role-{suf}", description="Test")
        db.add(tpl)
        db.flush()
    db.add(EmployeeOnboardingTask(
        employee_id=emp_e.id,
        order_index=0,
        title=f"Configure VPN 2FA {suf}",
        description="Set up 2FA",
        estimated_minutes=10,
        status=OnboardingTaskStatus.PENDING,
    ))
    db.commit()
    return mgr_u, emp_u, admin_u, suf


def test_schema_dialect_conversion_and_budget():
    decls = declarations_for_role(UserRole.EMPLOYEE)
    assert any(d["name"] == "apply_for_leave" for d in decls)
    assert not any(d["name"] == "review_leave_request" for d in decls), "Employee must not receive manager approval tool"

    openai_tools = brain_schema.to_openai(decls)
    for t in openai_tools:
        assert t["type"] == "function"
        params = t["function"]["parameters"]
        assert params["type"] == "object"
        assert "properties" in params

    trimmed = brain_schema.budget(decls, max_tools=5, max_chars=10000)
    assert len(trimmed) == 5
    assert trimmed[0]["name"] == "apply_for_leave"


def test_ladder_failover_and_cooldown(monkeypatch):
    ladder.reset_cooldowns()
    cfg = ladder.RuntimeBrainSettings(
        primary_provider="auto",
        gemini_api_key="AIzaFakeKey1",
        gemini_model="gemini-3.1-flash-lite",
        groq_api_key="gsk_FakeKey1",
        groq_model="llama-3.3-70b-versatile",
        xai_api_key="xai-FakeKey1",
        xai_model="grok-3-mini",
    )

    calls_seen = []

    def fake_gemini_complete(self, **kwargs):
        calls_seen.append(f"gemini:{self.model}")
        if self.model == "gemini-3.1-flash-lite":
            raise RuntimeError("429 RESOURCE_EXHAUSTED quota")
        return "Answered by fallback Gemini", []

    monkeypatch.setattr(ladder.GeminiRestClient, "complete", fake_gemini_complete)

    res = ladder.ask_brain(
        system="sys",
        turns=[{"role": "user", "text": "hi"}],
        tool_decls=None,
        cfg=cfg,
    )
    assert res["text"] == "Answered by fallback Gemini"
    assert res["model"] == "gemini-flash-lite-latest"
    assert calls_seen == ["gemini:gemini-3.1-flash-lite", "gemini:gemini-flash-lite-latest"]

    # Second call must skip cooled-down gemini-3.1-flash-lite directly
    calls_seen.clear()
    ladder.ask_brain(system="sys", turns=[{"role": "user", "text": "hi"}], tool_decls=None, cfg=cfg)
    assert calls_seen == ["gemini:gemini-flash-lite-latest"]


def test_employee_and_manager_actions_end_to_end():
    db = SessionLocal()
    try:
        mgr_u, emp_u, _admin_u, suf = _create_staff_pair(db)
        emp_ctx = ToolExecContext(db=db, user=emp_u)

        # 1. Employee clocks in REMOTE
        res_in, kind = execute_tool(emp_ctx, "clock_in_attendance", {"work_mode": "REMOTE", "notes": "Working from home"})
        assert kind == "action"
        assert res_in["success"] is True
        assert res_in["work_mode"] == "REMOTE"

        # 2. Employee clocks out
        res_out, _ = execute_tool(emp_ctx, "clock_out_attendance", {})
        assert res_out["success"] is True

        # 3. Employee applies for 2 days of Casual Leave
        tomorrow = (date.today() + timedelta(days=1)).strftime("%Y-%m-%d")
        day_after = (date.today() + timedelta(days=2)).strftime("%Y-%m-%d")
        res_leave, _ = execute_tool(
            emp_ctx,
            "apply_for_leave",
            {"leave_type_code": "CL", "start_date": tomorrow, "end_date": day_after, "reason": "Family event"},
        )
        assert res_leave["success"] is True
        assert res_leave["days_count"] == 2.0
        assert res_leave["remaining_available"] == 9.0
        req_id = res_leave["request_id"]

        # 4. RBAC blocks employee from approving their own leave!
        denied_res, denied_kind = execute_tool(
            emp_ctx,
            "review_leave_request",
            {"request_id": req_id, "action": "APPROVE"},
        )
        assert denied_kind == "error"
        assert "Permission denied" in denied_res["error"]

        # 5. Manager approves the direct report's leave!
        mgr_ctx = ToolExecContext(db=db, user=mgr_u)
        pending_res, _ = execute_tool(mgr_ctx, "get_pending_leave_approvals", {})
        assert any(r["request_id"] == req_id for r in pending_res["pending_approvals"])

        rev_res, rev_kind = execute_tool(
            mgr_ctx,
            "review_leave_request",
            {"request_id": req_id, "action": "APPROVE", "manager_note": "Approved cleanly"},
        )
        assert rev_kind == "action"
        assert rev_res["new_status"] == LeaveRequestStatus.APPROVED.value

        # 6. Employee completes onboarding task & saves persistent memory preference
        ob_res, _ = execute_tool(emp_ctx, "complete_onboarding_task", {"task_id_or_title": suf, "status": "COMPLETED"})
        assert ob_res["success"] is True
        assert ob_res["percent_complete"] == 100.0

        mem_res, mem_kind = execute_tool(emp_ctx, "save_user_preference", {"key": "work_mode", "value": "REMOTE"})
        assert mem_kind == "memory"
        assert mem_res["success"] is True
        rec_res, _ = execute_tool(emp_ctx, "recall_user_preferences", {"query": "work_mode"})
        assert rec_res["memories"][0]["value"] == "REMOTE"
    finally:
        db.close()


def test_ultron_multi_round_cognitive_loop(monkeypatch):
    db = SessionLocal()
    try:
        _mgr_u, emp_u, _admin_u, suf = _create_staff_pair(db)
        reset_llm_provider_cache()

        step = {"count": 0}

        def fake_ask_brain(*, system, turns, tool_decls, cfg):
            step["count"] += 1
            if step["count"] == 1:
                return {
                    "text": "",
                    "calls": [
                        {"id": "c1", "name": "clock_in_attendance", "args": {"work_mode": "REMOTE"}, "sig": ""},
                        {"id": "c2", "name": "get_my_leave_balances", "args": {}, "sig": ""},
                    ],
                    "provider": "gemini",
                    "model": "gemini-2.5-flash",
                }
            # Second round receives real tool results in `turns` and responds concisely
            last_turn = turns[-1]
            assert last_turn["role"] == "tool"
            assert len(last_turn["results"]) == 2
            assert last_turn["results"][0]["result"]["success"] is True
            return {
                "text": "Clocked you in as REMOTE and verified you have 11.0 Casual Leave days available.",
                "calls": [],
                "provider": "gemini",
                "model": "gemini-2.5-flash",
            }

        monkeypatch.setattr("app.brain.engine.ask_brain", fake_ask_brain)

        result = run_ultron_brain(
            db,
            user=emp_u,
            message_text="Clock me in remote and check how many leaves I have left",
            conversation=None,
        )
        assert result.engine_mode == "ultron-llm"
        assert result.model_used == "gemini/gemini-2.5-flash"
        assert len(result.tool_calls) == 2
        assert result.tool_calls[0]["kind"] == "action"
        assert "11.0" in result.text
    finally:
        db.close()


def test_brain_settings_api_rbac_and_streaming():
    db = SessionLocal()
    try:
        _mgr_u, emp_u, admin_u, _suf = _create_staff_pair(db)
        emp_email = emp_u.email
        adm_email = admin_u.email
    finally:
        db.close()

    client = TestClient(app)
    emp_token = client.post("/api/auth/login", json={"email": emp_email, "password": "pass1234"}).json()["access_token"]
    adm_token = client.post("/api/auth/login", json={"email": adm_email, "password": "pass1234"}).json()["access_token"]

    # Employee cannot read or write /api/brain/status or /api/brain/config
    assert client.get("/api/brain/status", headers={"Authorization": f"Bearer {emp_token}"}).status_code == 403
    assert client.get("/api/brain/my-status", headers={"Authorization": f"Bearer {emp_token}"}).status_code == 200

    # Admin can inspect and save config (with keys masked cleanly in output)
    r_adm = client.put(
        "/api/brain/config",
        headers={"Authorization": f"Bearer {adm_token}"},
        json={"primary_provider": "gemini", "gemini_api_key": "AIzaSecretTestKey12345"},
    )
    assert r_adm.status_code == 200, r_adm.text
    body = r_adm.json()
    assert body["providers"]["gemini"]["configured"] is True
    assert "SecretTest" not in body["providers"]["gemini"]["masked_key"]
    assert "••••" in body["providers"]["gemini"]["masked_key"]

    # Clean up test key
    client.put(
        "/api/brain/config",
        headers={"Authorization": f"Bearer {adm_token}"},
        json={"primary_provider": "auto", "gemini_api_key": ""},
    )

    # Verify /api/chat/stream returns valid SSE frame cleanly even without external API keys
    r_stream = client.post(
        "/api/chat/stream",
        headers={"Authorization": f"Bearer {emp_token}"},
        json={"message": "Hi"},
    )
    assert r_stream.status_code == 200
    assert "event: status" in r_stream.text
    assert "event: token" in r_stream.text
    assert "event: done" in r_stream.text

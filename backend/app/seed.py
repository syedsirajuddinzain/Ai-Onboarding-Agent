"""
Seeds a full demo dataset for Nexora Technologies.

Run with:  python -m app.seed

Everything here goes through real application code paths -- documents are
ingested via app.rag.ingestion (so they're properly chunked/embedded, not
just inserted as rows), onboarding tasks are assigned via
app.services.onboarding, etc. Demo accounts and their obvious passwords
are printed at the end and documented in the README.
"""
import logging
import os

from sqlalchemy import select

from app.auth.security import hash_password
from app.database import Base, SessionLocal, engine
from app.models.documents import Document
from app.models.enums import DocumentCategory, UserRole, TicketCategory, TicketStatus
from app.models.messaging import Channel, ChannelMessage
from app.models.onboarding import OnboardingTemplate, OnboardingTask
from app.models.org import Team, Project, User, Employee
from app.models.tickets import Ticket
from app.rag.ingestion import ingest_document_version
from app.services.onboarding import assign_onboarding_from_template

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("seed")

def _find_data_docs_dir():
    candidates = [
        os.path.normpath(os.path.join(os.path.dirname(__file__), "..", "..", "data", "documents")),
        os.path.normpath(os.path.join(os.path.dirname(__file__), "..", "data", "documents")),
        os.path.normpath(os.path.join(os.getcwd(), "data", "documents")),
        os.path.normpath(os.path.join(os.getcwd(), "backend", "data", "documents")),
        "/app/data/documents",
        "/data/documents",
        "data/documents",
    ]
    for c in candidates:
        if os.path.isdir(c) and os.path.exists(os.path.join(c, "hr", "leave_policy_v1.md")):
            return c
    for c in candidates:
        if os.path.isdir(c):
            return c
    return candidates[0]

DATA_DOCS_DIR = _find_data_docs_dir()

DEMO_PASSWORD = "Nexora@Demo123"


def _ingest(db, *, title, category, path, allowed_roles="", owner=None):
    existing = db.scalar(select(Document).where(Document.title == title))
    if existing:
        logger.info("Document already present: %s", title)
        return existing

    if not os.path.exists(path):
        logger.warning("Document file does not exist on disk, skipping: %s", path)
        return None

    try:
        document = Document(title=title, category=category, allowed_roles=allowed_roles, owner_id=owner.id if owner else None)
        db.add(document)
        db.flush()
        ingest_document_version(
            db,
            document=document,
            file_path=path,
            file_type=os.path.splitext(path)[1].lstrip("."),
            filename=os.path.basename(path),
            uploaded_by_id=None,
        )
        logger.info("Ingested document: %s", title)
        return document
    except Exception as e:
        logger.error("Failed to ingest document '%s' from %s: %s", title, path, e)
        return None


def seed():
    Base.metadata.create_all(bind=engine)  # safety net; Alembic is the source of truth
    db = SessionLocal()

    try:
        # ---- Teams & Projects ----
        team_names = ["Payments", "Auth & Identity", "Notifications", "Platform", "People Operations"]
        teams = {}
        for name in team_names:
            t = db.scalar(select(Team).where(Team.name == name))
            if not t:
                t = Team(name=name, description=f"{name} squad")
                db.add(t)
                db.flush()
            teams[name] = t

        project_defs = [
            ("Nexora Payments Core", "Core payment processing platform.", "nexora-backend"),
            ("Nexora Identity Platform", "Authentication and user identity services.", "nexora-backend"),
        ]
        projects = {}
        for pname, pdesc, prepo in project_defs:
            p = db.scalar(select(Project).where(Project.name == pname))
            if not p:
                p = Project(name=pname, description=pdesc, repository_name=prepo)
                db.add(p)
                db.flush()
            projects[pname] = p

        # ---- Demo users / employees ----
        def get_or_create_user_employee(email, role, full_name, job_title, department, team=None, project=None, manager=None, experience="Mid"):
            user = db.scalar(select(User).where(User.email == email))
            if not user:
                user = User(email=email, hashed_password=hash_password(DEMO_PASSWORD), role=role)
                db.add(user)
                db.flush()
                emp = Employee(
                    user_id=user.id, full_name=full_name, department=department, job_title=job_title,
                    experience_level=experience, team_id=team.id if team else None,
                    project_id=project.id if project else None, manager_id=manager.id if manager else None,
                )
                db.add(emp)
                db.flush()
            else:
                emp = db.scalar(select(Employee).where(Employee.user_id == user.id))
                if not emp:
                    emp = Employee(
                        user_id=user.id, full_name=full_name, department=department, job_title=job_title,
                        experience_level=experience, team_id=team.id if team else None,
                        project_id=project.id if project else None, manager_id=manager.id if manager else None,
                    )
                    db.add(emp)
                    db.flush()
            return user, emp

        admin_user, admin_emp = get_or_create_user_employee(
            "admin@nexora.local", UserRole.ADMIN, "Ava Martinez", "Platform Administrator", "Platform",
            team=teams["Platform"], experience="Senior",
        )
        hr_user, hr_emp = get_or_create_user_employee(
            "hr@nexora.local", UserRole.HR, "Priya Nair", "People Operations Lead", "People Operations",
            team=teams["People Operations"], experience="Senior",
        )
        manager_user, manager_emp = get_or_create_user_employee(
            "manager@nexora.local", UserRole.MANAGER, "Daniel Osei", "Engineering Manager", "Engineering",
            team=teams["Payments"], project=projects["Nexora Payments Core"], experience="Senior",
        )
        employee_user, employee_emp = get_or_create_user_employee(
            "employee@nexora.local", UserRole.EMPLOYEE, "Zain Ahmed", "Backend Developer", "Engineering",
            team=teams["Payments"], project=projects["Nexora Payments Core"], manager=manager_emp, experience="Junior",
        )
        frontend_user, frontend_emp = get_or_create_user_employee(
            "frontend@nexora.local", UserRole.EMPLOYEE, "Maya Chen", "Frontend Developer", "Engineering",
            team=teams["Platform"], project=projects["Nexora Identity Platform"], manager=manager_emp, experience="Junior",
        )
        db.commit()

        # ---- Documents (Section 7) ----
        hr_docs = [
            ("Leave Policy", os.path.join(DATA_DOCS_DIR, "hr", "leave_policy_v1.md")),
            ("Employee Handbook", os.path.join(DATA_DOCS_DIR, "hr", "employee_handbook.md")),
            ("Work From Home Policy", os.path.join(DATA_DOCS_DIR, "hr", "work_from_home_policy.md")),
            ("Code of Conduct", os.path.join(DATA_DOCS_DIR, "hr", "code_of_conduct.md")),
            ("Attendance Policy", os.path.join(DATA_DOCS_DIR, "hr", "attendance_policy.md")),
            ("Holiday Policy", os.path.join(DATA_DOCS_DIR, "hr", "holiday_policy.md")),
            ("Benefits Overview", os.path.join(DATA_DOCS_DIR, "hr", "benefits_overview.md")),
        ]
        leave_policy_doc = None
        for title, path in hr_docs:
            doc = _ingest(db, title=title, category=DocumentCategory.HR, path=path, owner=hr_emp)
            if title == "Leave Policy":
                leave_policy_doc = doc

        eng_docs = [
            "engineering_handbook.md", "git_workflow.md", "pull_request_guidelines.md",
            "code_review_process.md", "coding_standards.md", "development_environment_setup.md",
            "testing_guidelines.md", "ci_cd_process.md", "deployment_guide.md", "incident_response_process.md",
        ]
        eng_doc_objs = {}
        for fname in eng_docs:
            title = fname.replace(".md", "").replace("_", " ").title()
            path = os.path.join(DATA_DOCS_DIR, "engineering", fname)
            eng_doc_objs[fname] = _ingest(db, title=title, category=DocumentCategory.ENGINEERING, path=path, owner=manager_emp)

        it_docs = ["laptop_setup.md", "vpn_setup.md", "github_access_guide.md", "email_setup.md", "security_policy.md", "password_policy.md"]
        for fname in it_docs:
            title = fname.replace(".md", "").replace("_", " ").title()
            path = os.path.join(DATA_DOCS_DIR, "it", fname)
            _ingest(db, title=title, category=DocumentCategory.IT, path=path, owner=admin_emp)

        arch_docs = ["authentication_service.md", "payment_service.md", "notification_service.md", "user_service.md", "api_gateway.md"]
        arch_doc_objs = {}
        for fname in arch_docs:
            title = "Architecture: " + fname.replace(".md", "").replace("_", " ").title()
            path = os.path.join(DATA_DOCS_DIR, "architecture", fname)
            arch_doc_objs[fname] = _ingest(db, title=title, category=DocumentCategory.ARCHITECTURE, path=path, owner=manager_emp)

        db.commit()

        # ---- Onboarding templates (Section 19) — genuinely different per role ----
        backend_template = db.scalar(select(OnboardingTemplate).where(OnboardingTemplate.role_name == "Backend Developer"))
        if not backend_template:
            backend_template = OnboardingTemplate(role_name="Backend Developer", description="Onboarding path for new backend engineers.")
            db.add(backend_template)
            db.flush()
            eng_hb = eng_doc_objs.get("engineering_handbook.md")
            dev_env = eng_doc_objs.get("development_environment_setup.md")
            api_gw = arch_doc_objs.get("api_gateway.md")
            pay_svc = arch_doc_objs.get("payment_service.md")
            backend_tasks = [
                ("Complete HR profile", "Fill in your emergency contact and banking details in the HR portal.", 10, None),
                ("Read Engineering Handbook", "Understand team structure, tech stack, and engineering principles.", 20, eng_hb.id if eng_hb else None),
                ("Set up GitHub access", "Request GitHub access and enable 2FA.", 10, None),
                ("Set up development environment", "Follow the Development Environment Setup guide end-to-end.", 45, dev_env.id if dev_env else None),
                ("Read API Gateway architecture", "Understand how external traffic reaches internal services.", 15, api_gw.id if api_gw else None),
                ("Read Payment Service architecture", "Understand payment intents, webhooks, and settlement.", 20, pay_svc.id if pay_svc else None),
                ("Run the backend locally", "Get nexora-backend running against your local docker-compose stack.", 30, None),
                ("Create your first pull request", "Make a small change and open a PR following the PR Guidelines.", 30, None),
            ]
            for idx, (title, desc, minutes, doc_id) in enumerate(backend_tasks):
                db.add(OnboardingTask(template_id=backend_template.id, order_index=idx, title=title, description=desc, estimated_minutes=minutes, related_document_id=doc_id))
            db.commit()

        frontend_template = db.scalar(select(OnboardingTemplate).where(OnboardingTemplate.role_name == "Frontend Developer"))
        if not frontend_template:
            frontend_template = OnboardingTemplate(role_name="Frontend Developer", description="Onboarding path for new frontend engineers.")
            db.add(frontend_template)
            db.flush()
            eng_hb = eng_doc_objs.get("engineering_handbook.md")
            dev_env = eng_doc_objs.get("development_environment_setup.md")
            auth_svc = arch_doc_objs.get("authentication_service.md")
            frontend_tasks = [
                ("Complete HR profile", "Fill in your emergency contact and banking details in the HR portal.", 10, None),
                ("Read Engineering Handbook", "Understand team structure, tech stack, and engineering principles.", 20, eng_hb.id if eng_hb else None),
                ("Set up GitHub access", "Request GitHub access and enable 2FA.", 10, None),
                ("Set up development environment", "Install Node.js and run `npm install` in nexora-frontend.", 30, dev_env.id if dev_env else None),
                ("Read Authentication Service architecture", "Understand how login/session flows work end-to-end.", 15, auth_svc.id if auth_svc else None),
                ("Run the frontend locally", "Get nexora-frontend running and pointed at your local backend.", 20, None),
                ("Review the design system", "Familiarize yourself with the shared component library.", 20, None),
                ("Create your first pull request", "Make a small UI change and open a PR following the PR Guidelines.", 30, None),
            ]
            for idx, (title, desc, minutes, doc_id) in enumerate(frontend_tasks):
                db.add(OnboardingTask(template_id=frontend_template.id, order_index=idx, title=title, description=desc, estimated_minutes=minutes, related_document_id=doc_id))
            db.commit()

        devops_template = db.scalar(select(OnboardingTemplate).where(OnboardingTemplate.role_name == "DevOps Engineer"))
        if not devops_template:
            devops_template = OnboardingTemplate(role_name="DevOps Engineer", description="Onboarding path for new DevOps engineers.")
            db.add(devops_template)
            db.flush()
            for idx, (title, desc, minutes) in enumerate([
                ("Complete HR profile", "Fill in your emergency contact and banking details.", 10),
                ("Read CI/CD Process", "Understand the deploy pipeline and approval gates.", 20),
                ("Read Deployment Guide", "Understand the Helm-based Kubernetes deploy flow.", 20),
                ("Get on-call access", "Request PagerDuty/on-call tooling access.", 10),
                ("Read Incident Response Process", "Understand severity levels and escalation.", 15),
                ("Shadow a production deploy", "Pair with a senior engineer on a live deploy.", 45),
            ]):
                db.add(OnboardingTask(template_id=devops_template.id, order_index=idx, title=title, description=desc, estimated_minutes=minutes))
            db.commit()

        qa_template = db.scalar(select(OnboardingTemplate).where(OnboardingTemplate.role_name == "QA Engineer"))
        if not qa_template:
            qa_template = OnboardingTemplate(role_name="QA Engineer", description="Onboarding path for new QA engineers.")
            db.add(qa_template)
            db.flush()
            for idx, (title, desc, minutes) in enumerate([
                ("Complete HR profile", "Fill in your emergency contact and banking details.", 10),
                ("Read Testing Guidelines", "Understand coverage expectations and fixture conventions.", 20),
                ("Set up test environment", "Get the test suite running locally against a seeded DB.", 30),
                ("Review open test gaps", "Look at current low-coverage areas flagged by the team.", 20),
                ("Pair on writing your first test", "Write an integration test with a senior QA engineer.", 40),
            ]):
                db.add(OnboardingTask(template_id=qa_template.id, order_index=idx, title=title, description=desc, estimated_minutes=minutes))
            db.commit()

        # Assign onboarding to demo employees if not already assigned
        from app.models.onboarding import EmployeeOnboardingTask
        from app.models.enums import OnboardingTaskStatus
        from datetime import datetime

        if not db.scalar(select(EmployeeOnboardingTask).where(EmployeeOnboardingTask.employee_id == employee_emp.id)):
            assign_onboarding_from_template(db, employee=employee_emp, template=backend_template)
            zain_tasks = db.scalars(
                select(EmployeeOnboardingTask).where(EmployeeOnboardingTask.employee_id == employee_emp.id).order_by(EmployeeOnboardingTask.order_index)
            ).all()
            for t in zain_tasks[:3]:
                t.status = OnboardingTaskStatus.COMPLETED
                t.completed_at = datetime.utcnow()
            db.commit()

        if not db.scalar(select(EmployeeOnboardingTask).where(EmployeeOnboardingTask.employee_id == frontend_emp.id)):
            assign_onboarding_from_template(db, employee=frontend_emp, template=frontend_template)
            db.commit()

        # ---- Internal messaging (Section 17) ----
        channel_names = ["general", "engineering", "devops", "hr", "payments"]
        channels = {}
        for name in channel_names:
            c = db.scalar(select(Channel).where(Channel.name == name))
            if not c:
                c = Channel(name=name, description=f"#{name} channel")
                db.add(c)
                db.flush()
            channels[name] = c

        if not db.scalar(select(ChannelMessage).limit(1)):
            seed_messages = [
                ("general", "Priya Nair", "Welcome to Nexora! Don't forget to complete your HR profile in your first week."),
                ("engineering", "Daniel Osei", "Reminder: 2 approvals are required for any PR touching payments/ or auth/."),
                ("devops", "Ava Martinez", "Deployed a fix to the staging environment for the webhook retry backoff — staging Redis was bumped to a larger instance to handle the extra queue depth."),
                ("devops", "Daniel Osei", "Heads up, staging DB migrations now run automatically on merge to main as of this week."),
                ("hr", "Priya Nair", "The updated Leave Policy (v2) is being rolled out this quarter — casual leave allowance is increasing."),
                ("payments", "Daniel Osei", "PAY-231 (webhook retry exhaustion) is in code review — could use a second reviewer."),
                ("general", "Ava Martinez", "New GitHub org 2FA enforcement goes live next Monday — make sure yours is set up."),
            ]
            for channel_name, author, content in seed_messages:
                db.add(ChannelMessage(channel_id=channels[channel_name].id, author_display_name=author, content=content))
            db.commit()

        # ---- Sample tickets ----
        if not db.scalar(select(Ticket).where(Ticket.code == "VPN-1001")):
            db.add(Ticket(code="VPN-1001", employee_id=employee_emp.id, category=TicketCategory.VPN_ACCESS, subject="VPN Access", description="Requesting VPN access for onboarding.", status=TicketStatus.RESOLVED))
        if not db.scalar(select(Ticket).where(Ticket.code == "GITH-1002")):
            db.add(Ticket(code="GITH-1002", employee_id=frontend_emp.id, category=TicketCategory.GITHUB_ACCESS, subject="GitHub Access", description="Requesting GitHub org access.", status=TicketStatus.IN_PROGRESS))
        db.commit()

        logger.info("=" * 70)
        logger.info("Seed complete. Demo accounts (password for all: %s):", DEMO_PASSWORD)
        logger.info("  admin@nexora.local    (ADMIN)")
        logger.info("  hr@nexora.local       (HR)")
        logger.info("  manager@nexora.local  (MANAGER)")
        logger.info("  employee@nexora.local (EMPLOYEE - Backend Developer, Zain Ahmed)")
        logger.info("  frontend@nexora.local (EMPLOYEE - Frontend Developer, Maya Chen)")
        logger.info("=" * 70)

        logger.info("Leave Policy v2 (data/documents/hr/leave_policy_v2.md) is NOT yet uploaded.")
        logger.info("Upload it via the Documents page (as a new version of 'Leave Policy') to run the")
        logger.info("dynamic knowledge-update demo described in the README.")

    finally:
        db.close()


if __name__ == "__main__":
    seed()

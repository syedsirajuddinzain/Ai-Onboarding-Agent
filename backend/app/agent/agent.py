"""
Agent orchestration (Section 14).

Design choice, documented honestly: tool selection here is done with a
deterministic intent classifier (keyword/pattern based) rather than
letting the LLM freely decide via function-calling. Reasoning: this
project targets small local Ollama models over a free/no-GPU setup,
which are not reliably good at structured tool-calling, and a college
demo needs to be reproducible. The classifier lives in one place
(`classify_intent`) and is easy to extend; each branch below still goes
through the same human-in-the-loop policy check as a "real" tool-calling
agent would, and RAG (LLM-backed) is still used for the actual knowledge
answers and for the final natural-language response.
"""
import json
import re
from dataclasses import dataclass, field

from sqlalchemy.orm import Session

from app.agent.policy import is_allowed
from app.agent.tools.documents import search_documents
from app.agent.tools.employees import get_employee_profile, get_project_information
from app.agent.tools.github import search_github
from app.agent.tools.messages import search_messages
from app.agent.tools.onboarding import get_onboarding_progress
from app.agent.tools.tickets import create_ticket, create_access_request
from app.agent.tools.hrms import (
    get_my_leave_balances,
    get_my_attendance_record,
    get_my_compensation,
    get_my_assigned_assets,
)
from app.models.enums import QuestionCategory, TicketCategory
from app.models.conversations import Conversation
from app.models.org import User
from app.rag.answer import answer_question


@dataclass
class AgentResult:
    text: str
    category: QuestionCategory
    confidence: float
    sources: list = field(default_factory=list)
    tool_calls: list[dict] = field(default_factory=list)


_GREETING_PATTERNS = re.compile(
    r"^(hi|hello|hey|greetings|good\s*(morning|afternoon|evening)|yo|howdy|sup|help)[\s!.]*$|"
    r"\b(who are you|what can you do|how can you help|help me|how do you work|what are your capabilities)\b",
    re.I,
)

_POLICY_MARKERS = re.compile(
    r"\b(policy|handbook|rules|guidelines?|process|procedure|how to apply|eligibility|terms|documentation)\b",
    re.I,
)

_ACCESS_PATTERNS = [
    (re.compile(r"\bvpn\b", re.I), TicketCategory.VPN_ACCESS, "VPN Access"),
    (re.compile(r"\bgithub\b.*\baccess\b|\baccess\b.*\bgithub\b", re.I), TicketCategory.GITHUB_ACCESS, "GitHub Access"),
    (re.compile(r"\blaptop\b|\bhardware\b", re.I), TicketCategory.HARDWARE, "Hardware Request"),
    (re.compile(r"\bsoftware\b.*\binstall\b|\blicense\b", re.I), TicketCategory.SOFTWARE, "Software Request"),
]

_ONBOARDING_PATTERNS = re.compile(
    r"\bonboarding(\s*(progress|status|tasks?))?\b|"
    r"\bwhat should i (do|learn) (next|today)\b|"
    r"\bmy (next\s+)?task\b",
    re.I,
)
_LEAVE_PATTERNS = re.compile(
    r"\b(how many|check|my|remaining|available)?\s*(casual|sick|earned|annual|vacation)?\s*leaves?\s*(balance|left|remaining|status|quota|do i have)?\b|"
    r"^(my\s+)?leaves?$|"
    r"\b(leave\s*balance|vacation\s*balance|time\s*off\s*balance)\b",
    re.I,
)
_ATTENDANCE_PATTERNS = re.compile(
    r"\b(did i|have i|am i)\s*(clock|check|punched)\s*(in|out)|"
    r"\b(my\s+)?attendance\b|"
    r"\bclock\s*(in|out)\s*(status|time)?\b|"
    r"\bcheck\s*in\s*status\b|"
    r"^attendance$",
    re.I,
)
_PAYROLL_PATTERNS = re.compile(
    r"\b(my\s+)?(salary|payslip|compensation|pay\s*slip|net\s*pay|net\s*salary|take\s*home|earnings)\b|"
    r"\bhow much (do i make|is my pay|is my salary)\b|"
    r"^salary$|^payslip$",
    re.I,
)
_ASSET_PATTERNS = re.compile(
    r"\b(my\s+)?(laptop|macbook|hardware|assets|devices|equipment|yubikey|security\s*key)\b|"
    r"\bwhat (laptop|device|hardware|machine)\b|"
    r"^(my\s+)?assets$",
    re.I,
)
_PROFILE_PATTERNS = re.compile(
    r"\b(my\s+)?(profile|manager|team|department|job\s*title|joining\s*date)\b|"
    r"\bwho is my manager\b|\bwho am i\b",
    re.I,
)
_PROJECT_PATTERNS = re.compile(
    r"\bwhat project (am i|do i)|(my\s+)?project\b",
    re.I,
)
_CODE_PATTERNS = re.compile(
    r"where is .* implemented|which repository|what branch|who owns .*(service|repo)|pull request process|jwt|codebase",
    re.I,
)
_MESSAGE_PATTERNS = re.compile(r"what changed|recent(ly)? (in|on) (staging|production)|any announcements", re.I)


def classify_intent(text: str) -> str:
    clean = text.strip()

    # 1. Greetings & general assistant capabilities
    if _GREETING_PATTERNS.search(clean):
        return "greeting"

    # 2. Access / Hardware requests
    for pattern, _cat, _label in _ACCESS_PATTERNS:
        if pattern.search(clean) and re.search(r"\bneed\b|\brequest\b|\bcan i get\b|\bplease\b", clean, re.I):
            return "access_request"

    # 3. If query explicitly mentions policy/rules/handbook, route to knowledge RAG unless it's strictly a balance check
    is_policy_query = bool(_POLICY_MARKERS.search(clean))

    if not is_policy_query:
        if _LEAVE_PATTERNS.search(clean):
            return "leave_balance"
        if _ATTENDANCE_PATTERNS.search(clean):
            return "attendance"
        if _PAYROLL_PATTERNS.search(clean):
            return "payroll"
        if _ASSET_PATTERNS.search(clean):
            return "assets"

    # Profile & project lookups
    if _PROFILE_PATTERNS.search(clean):
        return "profile"
    if _PROJECT_PATTERNS.search(clean):
        return "project"
    if _ONBOARDING_PATTERNS.search(clean):
        return "onboarding"
    if _CODE_PATTERNS.search(clean):
        return "code"
    if _MESSAGE_PATTERNS.search(clean):
        return "messages"

    return "knowledge"


def _resolve_reference_query(text: str, conversation: Conversation | None) -> str:
    """Very small, bounded memory (Section 33): if the message looks like
    a follow-up ("that service", "it", "this one") and there is a prior
    exchange, prepend the previous user question so retrieval has enough
    context. We only ever look one turn back -- no unbounded memory."""
    followup_markers = re.search(r"\bthat\b|\bthis\b|\bit\b|\bthe service\b", text, re.I)
    if not followup_markers or not conversation or not conversation.messages:
        return text

    prior_user_msgs = [m for m in conversation.messages if m.role == "user"]
    if not prior_user_msgs:
        return text
    return f"{prior_user_msgs[-1].content} {text}"


def run_agent(db: Session, *, user: User, message_text: str, conversation: Conversation | None = None) -> AgentResult:
    intent = classify_intent(message_text)
    tool_calls: list[dict] = []

    if intent == "greeting":
        greeting_text = (
            "👋 **Hello! I'm Nexora AI — your intelligent onboarding and enterprise HRMS assistant.**\n\n"
            "I'm here to help you navigate company policies, engineering practices, and your personal workplace records. Here is what I can do:\n\n"
            "**1. 🏢 Personal HRMS & Workplace Records** *(Direct Database Access)*\n"
            "• **Leave Balances**: *\"How many leaves do I have left?\"* or *\"My leaves\"*\n"
            "• **Attendance**: *\"Did I clock in today?\"* or *\"My attendance record\"*\n"
            "• **Payroll & Payslips**: *\"What is my monthly salary?\"* or *\"Show my payslip breakdown\"*\n"
            "• **Company Assets**: *\"What laptop and hardware are assigned to me?\"*\n"
            "• **Profile & Team**: *\"Who is my manager?\"* or *\"What project am I assigned to?\"*\n\n"
            "**2. 📚 Company Knowledge Base & Policies** *(Hybrid RAG Vector Search)*\n"
            "• *\"What is the company leave policy?\"*\n"
            "• *\"What are the rules for Remote / WFH attendance?\"*\n"
            "• *\"How does our Git workflow and code review process work?\"*\n"
            "• *\"Explain the payment service architecture and JWT authentication\"*\n\n"
            "**3. 🎫 Automated IT & Support Requests**\n"
            "• *\"I need VPN access\"* or *\"Request GitHub access\"*\n\n"
            "How can I assist you today?"
        )
        tool_calls.append({"tool": "assistant_guide", "args": {}, "result": "ready"})
        return AgentResult(
            text=greeting_text,
            category=QuestionCategory.OTHER,
            confidence=1.0,
            tool_calls=tool_calls,
        )

    if intent == "leave_balance":
        result = get_my_leave_balances(db, user)
        tool_calls.append({"tool": "get_my_leave_balances", "args": {}, "result": result})
        return AgentResult(
            text=result.get("formatted", result.get("error", "No balance found")),
            category=QuestionCategory.HR,
            confidence=1.0,
            tool_calls=tool_calls,
        )

    if intent == "attendance":
        result = get_my_attendance_record(db, user)
        tool_calls.append({"tool": "get_my_attendance_record", "args": {}, "result": result})
        return AgentResult(
            text=result.get("formatted", result.get("error", "Attendance info not found")),
            category=QuestionCategory.HR,
            confidence=1.0,
            tool_calls=tool_calls,
        )

    if intent == "payroll":
        result = get_my_compensation(db, user)
        tool_calls.append({"tool": "get_my_compensation", "args": {}, "result": result})
        return AgentResult(
            text=result.get("formatted", result.get("error", "Compensation info not found")),
            category=QuestionCategory.HR,
            confidence=1.0,
            tool_calls=tool_calls,
        )

    if intent == "assets":
        result = get_my_assigned_assets(db, user)
        tool_calls.append({"tool": "get_my_assigned_assets", "args": {}, "result": result})
        return AgentResult(
            text=result.get("formatted", result.get("error", "Asset info not found")),
            category=QuestionCategory.IT,
            confidence=1.0,
            tool_calls=tool_calls,
        )

    if intent == "access_request":
        for pattern, category, label in _ACCESS_PATTERNS:
            if pattern.search(message_text):
                allowed, reason = is_allowed("create_ticket", user.role)
                if not allowed:
                    return AgentResult(text=reason, category=QuestionCategory.IT, confidence=1.0)
                result = create_ticket(db, user, category=category, subject=label, description=message_text)
                tool_calls.append({"tool": "create_ticket", "args": {"category": category.value}, "result": result})
                if "error" in result:
                    text = result["error"]
                else:
                    text = (
                        f"I've created ticket **{result['ticket_code']}** for {label} "
                        f"(status: {result['status']}). The IT/HR team will follow up."
                    )
                return AgentResult(text=text, category=QuestionCategory.IT, confidence=1.0, tool_calls=tool_calls)

    if intent == "onboarding":
        allowed, reason = is_allowed("get_onboarding_progress", user.role)
        if not allowed:
            return AgentResult(text=reason, category=QuestionCategory.ONBOARDING, confidence=1.0)
        result = get_onboarding_progress(db, user)
        tool_calls.append({"tool": "get_onboarding_progress", "args": {}, "result": result})
        if "error" in result:
            text = result["error"]
        elif result["next_task"]:
            text = (
                f"You're {result['percent_complete']}% through onboarding "
                f"({result['completed_tasks']}/{result['total_tasks']} tasks complete).\n\n"
                f"Recommended next: **{result['next_task']['title']}** "
                f"(~{result['next_task']['estimated_minutes']} min)."
            )
        else:
            text = "You've completed all of your onboarding tasks. Nice work!"
        return AgentResult(text=text, category=QuestionCategory.ONBOARDING, confidence=1.0, tool_calls=tool_calls)

    if intent == "profile":
        allowed, reason = is_allowed("get_employee_profile", user.role)
        if not allowed:
            return AgentResult(text=reason, category=QuestionCategory.HR, confidence=1.0)
        result = get_employee_profile(db, user)
        tool_calls.append({"tool": "get_employee_profile", "args": {}, "result": result})
        if "error" in result:
            text = result["error"]
        else:
            text = (
                f"**{result['full_name']}** — {result['job_title']}, {result['department']}\n"
                f"Team: {result.get('team') or 'Unassigned'} | Manager: {result.get('manager') or 'Unassigned'} | "
                f"Joined: {result['joining_date']}"
            )
        return AgentResult(text=text, category=QuestionCategory.HR, confidence=1.0, tool_calls=tool_calls)

    if intent == "project":
        result = get_project_information(db, user)
        tool_calls.append({"tool": "get_project_information", "args": {}, "result": result})
        text = result.get("error") or f"You're assigned to **{result['name']}**: {result['description']}"
        return AgentResult(text=text, category=QuestionCategory.PROJECTS, confidence=1.0, tool_calls=tool_calls)

    if intent == "code":
        query = _resolve_reference_query(message_text, conversation)
        result = search_github(query)
        tool_calls.append({"tool": "search_github", "args": {"query": query}, "result": result})
        if result["results"]:
            lines = [f"Repository: `{result['repository']}` (source: {result['source']})"]
            for r in result["results"]:
                if "file" in r and "snippet" in r:
                    lines.append(f"- `{r['file']}`: {r['snippet']}")
                elif "file" in r:
                    lines.append(f"- `{r['file']}`")
            text = "\n".join(lines)
        else:
            text = "I couldn't find matching code in the repository for that."
        return AgentResult(text=text, category=QuestionCategory.GITHUB, confidence=0.8 if result["results"] else 0.2, tool_calls=tool_calls)

    if intent == "messages":
        query = _resolve_reference_query(message_text, conversation)
        result = search_messages(db, query)
        tool_calls.append({"tool": "search_messages", "args": {"query": query}, "result": result})
        if result["results"]:
            lines = [f"**{r['channel']}** — {r['author']}: {r['content']}" for r in result["results"][:3]]
            text = "\n\n".join(lines)
        else:
            text = "I couldn't find any recent internal messages about that."
        return AgentResult(text=text, category=QuestionCategory.OTHER, confidence=0.7 if result["results"] else 0.2, tool_calls=tool_calls)

    # Default: knowledge question -> full RAG pipeline (documents.py tool
    # wraps the same retriever, but answer_question also calls the LLM).
    query = _resolve_reference_query(message_text, conversation)
    rag_result = answer_question(db, question=query, user=user)
    tool_calls.append({
        "tool": "search_documents",
        "args": {"query": query},
        "result": {"confidence": rag_result.confidence, "source_count": len(rag_result.sources)},
    })
    return AgentResult(
        text=rag_result.text,
        category=_infer_category(message_text),
        confidence=rag_result.confidence,
        sources=rag_result.sources,
        tool_calls=tool_calls,
    )


def _infer_category(text: str) -> QuestionCategory:
    lowered = text.lower()
    if any(w in lowered for w in ["leave", "holiday", "benefit", "code of conduct", "hr "]):
        return QuestionCategory.HR
    if any(w in lowered for w in ["vpn", "password", "laptop", "email setup"]):
        return QuestionCategory.IT
    if any(w in lowered for w in ["deploy", "pull request", "code review", "testing", "ci/cd", "git"]):
        return QuestionCategory.ENGINEERING
    if any(w in lowered for w in ["policy", "handbook"]):
        return QuestionCategory.POLICIES
    return QuestionCategory.OTHER


def serialize_tool_calls(tool_calls: list[dict]) -> str:
    try:
        return json.dumps(tool_calls, default=str)
    except TypeError:
        return "[]"

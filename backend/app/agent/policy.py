"""
Human-in-the-loop policy (Section 24).

SAFE        -> read-only, executes automatically for any authenticated user
CONTROLLED  -> executes only if the acting user has permission for it
SENSITIVE   -> not auto-executed at all; the agent must respond with a
               message telling the user it requires admin/human approval

This mapping is the single source of truth the agent consults before
calling any tool -- tools themselves never decide their own sensitivity.
"""
from app.models.enums import ActionSensitivity, UserRole

TOOL_SENSITIVITY: dict[str, ActionSensitivity] = {
    # SAFE: read-only tools available to any authenticated user
    "search_documents": ActionSensitivity.SAFE,
    "search_knowledge_base": ActionSensitivity.SAFE,
    "search_github": ActionSensitivity.SAFE,
    "search_codebase": ActionSensitivity.SAFE,
    "search_messages": ActionSensitivity.SAFE,
    "search_channel_messages": ActionSensitivity.SAFE,
    "get_project_information": ActionSensitivity.SAFE,
    "lookup_org_directory": ActionSensitivity.SAFE,
    "recall_user_preferences": ActionSensitivity.SAFE,
    "assistant_guide": ActionSensitivity.SAFE,
    # CONTROLLED: personal data / self-service / role-scoped actions
    "get_onboarding_progress": ActionSensitivity.CONTROLLED,
    "get_my_onboarding": ActionSensitivity.CONTROLLED,
    "get_employee_profile": ActionSensitivity.CONTROLLED,
    "get_my_profile": ActionSensitivity.CONTROLLED,
    "get_my_leave_balances": ActionSensitivity.CONTROLLED,
    "get_my_leave_requests": ActionSensitivity.CONTROLLED,
    "get_my_attendance": ActionSensitivity.CONTROLLED,
    "get_my_payroll": ActionSensitivity.CONTROLLED,
    "get_my_assets": ActionSensitivity.CONTROLLED,
    "get_my_reviews": ActionSensitivity.CONTROLLED,
    "get_my_tickets": ActionSensitivity.CONTROLLED,
    "apply_for_leave": ActionSensitivity.CONTROLLED,
    "cancel_my_leave_request": ActionSensitivity.CONTROLLED,
    "clock_in_attendance": ActionSensitivity.CONTROLLED,
    "clock_out_attendance": ActionSensitivity.CONTROLLED,
    "complete_onboarding_task": ActionSensitivity.CONTROLLED,
    "create_ticket": ActionSensitivity.CONTROLLED,
    "create_it_ticket": ActionSensitivity.CONTROLLED,
    "create_access_request": ActionSensitivity.CONTROLLED,
    "save_user_preference": ActionSensitivity.CONTROLLED,
    # Elevated role-gated operations (validated per role in is_allowed + tool handler)
    "get_pending_leave_approvals": ActionSensitivity.CONTROLLED,
    "review_leave_request": ActionSensitivity.CONTROLLED,
    "update_ticket_status": ActionSensitivity.CONTROLLED,
    "post_channel_announcement": ActionSensitivity.CONTROLLED,
}

ROLE_RESTRICTIONS: dict[str, set[UserRole]] = {
    "get_pending_leave_approvals": {UserRole.ADMIN, UserRole.HR, UserRole.MANAGER},
    "review_leave_request": {UserRole.ADMIN, UserRole.HR, UserRole.MANAGER},
    "update_ticket_status": {UserRole.ADMIN, UserRole.HR, UserRole.MANAGER},
    "post_channel_announcement": {UserRole.ADMIN, UserRole.HR},
}


def is_allowed(tool_name: str, user_role: UserRole) -> tuple[bool, str]:
    allowed_roles = ROLE_RESTRICTIONS.get(tool_name)
    if allowed_roles is not None and user_role not in allowed_roles:
        return False, (
            f"Permission denied: role '{user_role.value}' is not authorized to run '{tool_name}'."
        )

    sensitivity = TOOL_SENSITIVITY.get(tool_name, ActionSensitivity.SENSITIVE)

    if sensitivity == ActionSensitivity.SAFE:
        return True, ""
    if sensitivity == ActionSensitivity.CONTROLLED:
        return True, ""
    return False, (
        f"'{tool_name}' is classified as a sensitive action and requires "
        "admin/human approval. I can't perform it automatically."
    )

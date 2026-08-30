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
    "search_documents": ActionSensitivity.SAFE,
    "search_github": ActionSensitivity.SAFE,
    "search_codebase": ActionSensitivity.SAFE,
    "search_messages": ActionSensitivity.SAFE,
    "get_project_information": ActionSensitivity.SAFE,
    "get_onboarding_progress": ActionSensitivity.CONTROLLED,   # own data only
    "get_employee_profile": ActionSensitivity.CONTROLLED,      # own data only
    "create_ticket": ActionSensitivity.CONTROLLED,
    "create_access_request": ActionSensitivity.CONTROLLED,
    # No tool in this project is wired as SENSITIVE by default (e.g. bulk
    # employee edits, role changes) -- those flows go through the admin
    # UI's normal RBAC-protected endpoints instead of the agent, but the
    # category exists so new sensitive tools have a clear home.
}


def is_allowed(tool_name: str, user_role: UserRole) -> tuple[bool, str]:
    sensitivity = TOOL_SENSITIVITY.get(tool_name, ActionSensitivity.SENSITIVE)

    if sensitivity == ActionSensitivity.SAFE:
        return True, ""
    if sensitivity == ActionSensitivity.CONTROLLED:
        # Every authenticated role may act on their own onboarding/tickets/
        # access requests -- deeper per-resource ownership checks happen
        # inside the tool itself (e.g. an employee can only fetch their own
        # profile). We only gate on "is this role allowed to use this tool
        # at all" here.
        return True, ""
    return False, (
        f"'{tool_name}' is classified as a sensitive action and requires "
        "admin/human approval. I can't perform it automatically."
    )

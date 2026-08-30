import enum


class UserRole(str, enum.Enum):
    ADMIN = "ADMIN"
    HR = "HR"
    MANAGER = "MANAGER"
    EMPLOYEE = "EMPLOYEE"


class DocumentStatus(str, enum.Enum):
    PROCESSING = "PROCESSING"
    INDEXED = "INDEXED"
    FAILED = "FAILED"
    ARCHIVED = "ARCHIVED"


class DocumentCategory(str, enum.Enum):
    HR = "HR"
    ENGINEERING = "ENGINEERING"
    IT = "IT"
    ARCHITECTURE = "ARCHITECTURE"
    ONBOARDING = "ONBOARDING"
    GENERAL = "GENERAL"


class TicketStatus(str, enum.Enum):
    OPEN = "OPEN"
    IN_PROGRESS = "IN_PROGRESS"
    RESOLVED = "RESOLVED"
    REJECTED = "REJECTED"


class TicketCategory(str, enum.Enum):
    VPN_ACCESS = "VPN_ACCESS"
    GITHUB_ACCESS = "GITHUB_ACCESS"
    HARDWARE = "HARDWARE"
    SOFTWARE = "SOFTWARE"
    HR_QUERY = "HR_QUERY"
    OTHER = "OTHER"


class AccessRequestStatus(str, enum.Enum):
    PENDING = "PENDING"
    APPROVED = "APPROVED"
    DENIED = "DENIED"


class ActionSensitivity(str, enum.Enum):
    """Used by the agent's human-in-the-loop policy (see app/agent/policy.py)."""
    SAFE = "SAFE"            # executes automatically (read-only)
    CONTROLLED = "CONTROLLED"  # executes if the user has permission
    SENSITIVE = "SENSITIVE"    # requires admin/human approval


class OnboardingTaskStatus(str, enum.Enum):
    PENDING = "PENDING"
    IN_PROGRESS = "IN_PROGRESS"
    COMPLETED = "COMPLETED"


class QuestionCategory(str, enum.Enum):
    HR = "HR"
    IT = "IT"
    ENGINEERING = "ENGINEERING"
    ONBOARDING = "ONBOARDING"
    GITHUB = "GITHUB"
    PROJECTS = "PROJECTS"
    POLICIES = "POLICIES"
    OTHER = "OTHER"


class FeedbackRating(str, enum.Enum):
    UP = "UP"
    DOWN = "DOWN"


class FeedbackReason(str, enum.Enum):
    INCORRECT = "INCORRECT"
    OUTDATED = "OUTDATED"
    MISSING_INFO = "MISSING_INFO"
    DID_NOT_ANSWER = "DID_NOT_ANSWER"

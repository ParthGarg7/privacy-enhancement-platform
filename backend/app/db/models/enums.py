"""
Shared enumerations used across models and services.

Stored as VARCHAR (native_enum=False at the column level) so the same values work on both
SQLite and PostgreSQL without creating backend-specific enum types. Keeping them as Python
Enums gives us type-safety and a single place to change allowed values.
"""
from __future__ import annotations

from enum import Enum


class DomainType(str, Enum):
    """Which demo domain an organization belongs to."""
    HOSPITAL = "hospital"
    UNIVERSITY = "university"
    BANKING = "banking"


class RiskLevel(str, Enum):
    """Sensitivity label assigned to a detected field. Order matters for comparisons."""
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    RESTRICTED = "restricted"


# Numeric ordering so the policy engine can ask "is this field's risk above the role's ceiling?"
RISK_ORDER = {
    RiskLevel.LOW: 0,
    RiskLevel.MEDIUM: 1,
    RiskLevel.HIGH: 2,
    RiskLevel.RESTRICTED: 3,
}


class FieldAction(str, Enum):
    """What to do with a field when returning it to a user."""
    SHOW = "show"
    MASK = "mask"
    RESTRICT = "restrict"
    DENY = "deny"


class PolicyDecisionEnum(str, Enum):
    """
    Outcome the policy engine records per field for an access request.
    Mirrors FieldAction but uses 'allow' (vs 'show') to read naturally in the audit trail
    ("the policy ALLOWed this field"). The API maps allow->show when rendering.
    """
    ALLOW = "allow"
    MASK = "mask"
    RESTRICT = "restrict"
    DENY = "deny"


class MatchType(str, Enum):
    """How a risk rule matches a detected field."""
    FIELD_NAME = "field_name"       # exact field-name match (most specific)
    ENTITY_TYPE = "entity_type"     # match on detected NER/regex entity type
    REGEX_PATTERN = "regex_pattern" # fallback pattern scan on the value


class SourceType(str, Enum):
    """How a dataset entered the system."""
    UPLOAD = "upload"
    MANUAL_ENTRY = "manual_entry"


class JobType(str, Enum):
    """Kind of transformation job (Mode 2 / Mode 3)."""
    MASKING = "masking"
    PSEUDONYMISATION = "pseudonymisation"
    SYNTHETIC_GENERATION = "synthetic_generation"
    DP_AGGREGATE = "dp_aggregate"


class JobStatus(str, Enum):
    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


class ValidationStatus(str, Enum):
    PASSED = "passed"
    WARNING = "warning"
    FAILED = "failed"


class EventOutcome(str, Enum):
    SUCCESS = "success"
    DENIED = "denied"
    ERROR = "error"

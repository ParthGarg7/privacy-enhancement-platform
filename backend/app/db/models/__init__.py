"""
Import every model here so that `Base.metadata` is fully populated whenever this package is
imported. Alembic autogenerate and the seed scripts rely on importing this single module.
"""
from app.db.models.access import AccessRequest, PolicyDecisionRecord
from app.db.models.audit import ConsentRecord, RetentionPolicy, SecurityEvent
from app.db.models.dataset import Dataset, DatasetRecord
from app.db.models.detection import Detection, RiskLabel, RiskRule
from app.db.models.organization import Organization
from app.db.models.permissions import RoleFieldPermission, RolePolicy
from app.db.models.transformation import TransformationJob, TransformationResult
from app.db.models.user import Role, User, UserRole

__all__ = [
    "Organization",
    "User",
    "Role",
    "UserRole",
    "RoleFieldPermission",
    "RolePolicy",
    "Dataset",
    "DatasetRecord",
    "Detection",
    "RiskRule",
    "RiskLabel",
    "AccessRequest",
    "PolicyDecisionRecord",
    "TransformationJob",
    "TransformationResult",
    "SecurityEvent",
    "ConsentRecord",
    "RetentionPolicy",
]

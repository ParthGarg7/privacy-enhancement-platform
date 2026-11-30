"""
Policy engine: decides, per field, whether a user may SEE / MASK / RESTRICT / DENY it.

Resolution order for each field:
  A. Explicit permission  — if any of the user's roles has a RoleFieldPermission for this
     (dataset_type, field_name) whose purpose_scope matches (or is unscoped), use it. When a
     user holds multiple roles, the MOST PERMISSIVE explicit action wins (access is the union
     of the roles they hold).
  B. Risk-ceiling fallback — otherwise compare the field's risk level to the role's ceiling
     (RolePolicy.max_risk_level) for this purpose:
         risk <= ceiling            -> allow (show)
         risk == restricted         -> restrict
         otherwise (above ceiling)  -> mask
     If NO role policy covers this purpose, the request is DENIED (DPDP purpose limitation:
     an undeclared purpose gets nothing).

A field with no risk assessment is treated as LOW (non-sensitive).

This module is pure/testable: it operates on plain extracted structures, not the ORM session.
"""
from __future__ import annotations

from dataclasses import dataclass

from app.db.models.enums import (
    FieldAction,
    PolicyDecisionEnum,
    RISK_ORDER,
    RiskLevel,
)

# How permissive each action is (higher = more access). Used to merge multi-role permissions.
_PERMISSIVENESS = {
    FieldAction.SHOW: 3,
    FieldAction.MASK: 2,
    FieldAction.RESTRICT: 1,
    FieldAction.DENY: 0,
}

# Map a raw FieldAction to the policy decision recorded/returned.
_ACTION_TO_DECISION = {
    FieldAction.SHOW: PolicyDecisionEnum.ALLOW,
    FieldAction.MASK: PolicyDecisionEnum.MASK,
    FieldAction.RESTRICT: PolicyDecisionEnum.RESTRICT,
    FieldAction.DENY: PolicyDecisionEnum.DENY,
}


@dataclass
class FieldDecision:
    field_name: str
    decision: PolicyDecisionEnum
    reason: str
    risk_level: RiskLevel


def merge_explicit_permissions(
    explicit_by_role: list[dict[str, FieldAction]],
) -> dict[str, FieldAction]:
    """
    Given each role's {field_name: action} map, merge into one map taking the MOST permissive
    action per field (a user with several roles gets the union of their access).
    """
    merged: dict[str, FieldAction] = {}
    for role_map in explicit_by_role:
        for field_name, action in role_map.items():
            if field_name not in merged or _PERMISSIVENESS[action] > _PERMISSIVENESS[merged[field_name]]:
                merged[field_name] = action
    return merged


def resolve_ceiling(role_ceilings: list[RiskLevel]) -> RiskLevel | None:
    """Return the highest (most permissive) risk ceiling among the user's roles, or None."""
    if not role_ceilings:
        return None
    return max(role_ceilings, key=lambda lvl: RISK_ORDER[lvl])


def decide_field(
    field_name: str,
    risk_level: RiskLevel | None,
    explicit_action: FieldAction | None,
    ceiling: RiskLevel | None,
) -> FieldDecision:
    """Resolve the decision for one field (see module docstring for the rules)."""
    risk = risk_level or RiskLevel.LOW

    # A. Explicit permission wins.
    if explicit_action is not None:
        return FieldDecision(
            field_name=field_name,
            decision=_ACTION_TO_DECISION[explicit_action],
            reason=f"explicit role permission ({explicit_action.value})",
            risk_level=risk,
        )

    # B. Risk-ceiling fallback.
    if ceiling is None:
        # No policy for this purpose -> deny by default (purpose limitation / least privilege).
        return FieldDecision(field_name, PolicyDecisionEnum.DENY,
                             "no policy for this role/purpose (deny by default)", risk)

    if RISK_ORDER[risk] <= RISK_ORDER[ceiling]:
        return FieldDecision(field_name, PolicyDecisionEnum.ALLOW,
                             f"risk {risk.value} within ceiling {ceiling.value}", risk)
    if risk == RiskLevel.RESTRICTED:
        return FieldDecision(field_name, PolicyDecisionEnum.RESTRICT,
                             "restricted field above ceiling", risk)
    return FieldDecision(field_name, PolicyDecisionEnum.MASK,
                         f"risk {risk.value} above ceiling {ceiling.value}", risk)


def decide_record(
    field_names: list[str],
    risk_by_field: dict[str, RiskLevel],
    explicit_perms: dict[str, FieldAction],
    ceiling: RiskLevel | None,
) -> list[FieldDecision]:
    """Resolve decisions for every field of a record."""
    decisions: list[FieldDecision] = []
    for field_name in field_names:
        decisions.append(
            decide_field(
                field_name=field_name,
                risk_level=risk_by_field.get(field_name),
                explicit_action=explicit_perms.get(field_name),
                ceiling=ceiling,
            )
        )
    return decisions

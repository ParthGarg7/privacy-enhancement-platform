# Risk Rules Engine — Design & Starter Config

## Design

Rules are **data, not code**. They live in the `risk_rules` table (see schema doc) and get
seeded from the JSON files below at startup/migration. The engine itself is a small, generic
function:

```
for each detected field:
    find all active risk_rules matching this org's domain_type
    where match_type/match_value matches the field's entity_type OR field_name OR regex pattern
    → pick the highest-priority match (most specific wins: field_name match > entity_type match > regex)
    → assign risk_level + default_action
```

Because rules are rows, not `if/else` chains:
- Admin can edit/add/disable rules later through the admin panel (writes to `risk_rules`, validated, logged)
- New fields in a new domain just need new rule rows — no code change
- You (and I) can review/adjust the starter set below before any of it gets implemented

This is the **basic version** — it covers exact field-name matches and known entity types. It
does not yet do fuzzy/context-aware scoring (e.g. "a 10-digit number near the word 'contact' is
probably a phone"). That's a reasonable v2 enhancement, and the schema already leaves room for it
(`match_type: regex_pattern` entries can get more sophisticated later without a schema change).

## Priority order when multiple rules match
1. `field_name` exact match (most specific — e.g. a rule just for `diagnosis`)
2. `entity_type` match (from NER/regex detection — e.g. anything tagged `PERSON`)
3. `regex_pattern` match (fallback pattern scan)

## Starter Rule Set — Hospital

```json
[
  {"domain_type": "hospital", "match_type": "field_name", "match_value": "aadhaar_number", "risk_level": "restricted", "default_action": "restrict"},
  {"domain_type": "hospital", "match_type": "field_name", "match_value": "diagnosis", "risk_level": "restricted", "default_action": "restrict"},
  {"domain_type": "hospital", "match_type": "field_name", "match_value": "prescribed_medication", "risk_level": "high", "default_action": "mask"},
  {"domain_type": "hospital", "match_type": "field_name", "match_value": "insurance_policy_no", "risk_level": "high", "default_action": "mask"},
  {"domain_type": "hospital", "match_type": "field_name", "match_value": "allergies", "risk_level": "medium", "default_action": "mask"},
  {"domain_type": "hospital", "match_type": "field_name", "match_value": "billing_amount", "risk_level": "medium", "default_action": "mask"},
  {"domain_type": "hospital", "match_type": "field_name", "match_value": "insurance_provider", "risk_level": "medium", "default_action": "mask"},
  {"domain_type": "hospital", "match_type": "field_name", "match_value": "date_of_birth", "risk_level": "medium", "default_action": "mask"},
  {"domain_type": "hospital", "match_type": "field_name", "match_value": "blood_group", "risk_level": "low", "default_action": "show"},
  {"domain_type": "hospital", "match_type": "field_name", "match_value": "room_ward", "risk_level": "low", "default_action": "show"},
  {"domain_type": "hospital", "match_type": "field_name", "match_value": "admission_date", "risk_level": "low", "default_action": "show"},
  {"domain_type": "hospital", "match_type": "entity_type", "match_value": "PERSON", "risk_level": "high", "default_action": "mask"},
  {"domain_type": "hospital", "match_type": "entity_type", "match_value": "EMAIL", "risk_level": "high", "default_action": "mask"},
  {"domain_type": "hospital", "match_type": "entity_type", "match_value": "PHONE", "risk_level": "high", "default_action": "mask"},
  {"domain_type": "hospital", "match_type": "regex_pattern", "match_value": "\\d{4}-\\d{4}-\\d{4}", "risk_level": "restricted", "default_action": "restrict", "description": "Aadhaar-shaped number, fallback if field name differs"}
]
```

## Starter Rule Set — University

```json
[
  {"domain_type": "university", "match_type": "field_name", "match_value": "aadhaar_number", "risk_level": "restricted", "default_action": "restrict"},
  {"domain_type": "university", "match_type": "field_name", "match_value": "parent_name", "risk_level": "high", "default_action": "mask"},
  {"domain_type": "university", "match_type": "field_name", "match_value": "parent_phone", "risk_level": "high", "default_action": "mask"},
  {"domain_type": "university", "match_type": "field_name", "match_value": "student_id", "risk_level": "high", "default_action": "mask"},
  {"domain_type": "university", "match_type": "field_name", "match_value": "scholarship", "risk_level": "medium", "default_action": "mask"},
  {"domain_type": "university", "match_type": "field_name", "match_value": "cgpa", "risk_level": "medium", "default_action": "show"},
  {"domain_type": "university", "match_type": "field_name", "match_value": "attendance_percent", "risk_level": "medium", "default_action": "show"},
  {"domain_type": "university", "match_type": "field_name", "match_value": "backlogs", "risk_level": "medium", "default_action": "show"},
  {"domain_type": "university", "match_type": "field_name", "match_value": "hostel_room", "risk_level": "low", "default_action": "show"},
  {"domain_type": "university", "match_type": "field_name", "match_value": "department", "risk_level": "low", "default_action": "show"},
  {"domain_type": "university", "match_type": "field_name", "match_value": "semester", "risk_level": "low", "default_action": "show"},
  {"domain_type": "university", "match_type": "entity_type", "match_value": "PERSON", "risk_level": "high", "default_action": "mask"},
  {"domain_type": "university", "match_type": "entity_type", "match_value": "EMAIL", "risk_level": "high", "default_action": "mask"},
  {"domain_type": "university", "match_type": "entity_type", "match_value": "PHONE", "risk_level": "high", "default_action": "mask"}
]
```

## Starter Rule Set — Banking

```json
[
  {"domain_type": "banking", "match_type": "field_name", "match_value": "account_number", "risk_level": "restricted", "default_action": "restrict"},
  {"domain_type": "banking", "match_type": "field_name", "match_value": "recipient_account", "risk_level": "restricted", "default_action": "restrict"},
  {"domain_type": "banking", "match_type": "field_name", "match_value": "pan", "risk_level": "restricted", "default_action": "restrict"},
  {"domain_type": "banking", "match_type": "field_name", "match_value": "balance_after", "risk_level": "medium", "default_action": "mask"},
  {"domain_type": "banking", "match_type": "field_name", "match_value": "amount", "risk_level": "medium", "default_action": "show"},
  {"domain_type": "banking", "match_type": "field_name", "match_value": "transaction_type", "risk_level": "low", "default_action": "show"},
  {"domain_type": "banking", "match_type": "field_name", "match_value": "merchant_category", "risk_level": "low", "default_action": "show"},
  {"domain_type": "banking", "match_type": "field_name", "match_value": "branch", "risk_level": "low", "default_action": "show"},
  {"domain_type": "banking", "match_type": "entity_type", "match_value": "PERSON", "risk_level": "high", "default_action": "mask"},
  {"domain_type": "banking", "match_type": "entity_type", "match_value": "EMAIL", "risk_level": "high", "default_action": "mask"},
  {"domain_type": "banking", "match_type": "entity_type", "match_value": "PHONE", "risk_level": "high", "default_action": "mask"},
  {"domain_type": "banking", "match_type": "regex_pattern", "match_value": "[A-Z]{5}\\d{4}[A-Z]{1}", "risk_level": "restricted", "default_action": "restrict", "description": "PAN-shaped string, fallback"},
  {"domain_type": "banking", "match_type": "regex_pattern", "match_value": "\\d{16}", "risk_level": "restricted", "default_action": "restrict", "description": "16-digit account/card-shaped number, fallback"}
]
```

## Role Policy Defaults (role_policies table — the "what's the ceiling" fallback)

These set a default max-risk-level per role+purpose. `role_field_permissions` (exact overrides
from the scenarios doc) takes priority when present; this is the fallback for anything not
explicitly listed.

| Domain | Role | Purpose | Max Risk Level Shown |
|---|---|---|---|
| Hospital | Receptionist | scheduling | low |
| Hospital | Nurse | treatment_prep | medium |
| Hospital | Doctor | treatment | high |
| Hospital | Billing Admin | billing | medium |
| Hospital | Hospital Admin | administration | high (restricted needs explicit request) |
| University | Registrar | data_preparation | high |
| University | Placement Officer | campus_placement | medium |
| University | External Recruiter | campus_placement | low |
| Banking | Bank Data Officer | data_preparation | high |
| Banking | Data Scientist | fraud_model_training | low (synthetic/DP only — never sees "high"+ real data) |
| Banking | Compliance Officer | oversight | medium |

## Status

**This is a starter set for you to review.** Nothing here is final — tell me which rows to
change, add, or remove per scenario, and I'll update this file before we write the engine code
against it. Once approved, this JSON becomes the DB seed data (`seed_risk_rules.py` /
`seed_role_policies.py`), so changing your mind later is just editing rows through the admin
panel — not touching code.

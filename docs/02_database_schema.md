# Database Schema

One schema serves all three domains (Hospital / University / Banking). Domain differences are
**data**, not structure - an `organizations.domain_type` column plus domain-specific `risk_rules`
and `role_policies` rows. This is what lets the same engine run all three modes.

Engine: SQLAlchemy models, works unchanged against SQLite (dev) or PostgreSQL (prod/heavy load) -
only the connection string in `.env` changes. Redis is separate (see bottom of this doc) and holds
no permanent relational data.

## Entity-Relationship Overview

```
organizations ──< users ──< user_roles >── roles ──< role_field_permissions
      │                                       │
      │                                       └──< role_policies (purpose → max risk level)
      │
      ├──< datasets ──< dataset_records ──< detections
      │        │                               │
      │        │                               └── risk_labels (via risk_rules match)
      │        │
      │        └──< transformation_jobs ──< transformation_results
      │
      ├──< risk_rules          (admin-editable, per domain_type)
      ├──< access_requests ──< policy_decisions
      ├──< security_events     (audit log, every mode)
      ├──< consent_records
      └──< retention_policies
```

## Tables

### organizations
| Column | Type | Notes |
|---|---|---|
| id | UUID PK | |
| name | string | e.g. "City General Hospital" |
| domain_type | enum | `hospital` \| `university` \| `banking` |
| created_at | timestamp | |

### users
| Column | Type | Notes |
|---|---|---|
| id | UUID PK | |
| org_id | FK → organizations | |
| username | string, unique | |
| email | string, unique | |
| password_hash | string | Argon2id/bcrypt - never store plaintext |
| full_name | string | |
| is_active | bool | |
| created_at | timestamp | |

### roles
| Column | Type | Notes |
|---|---|---|
| id | UUID PK | |
| org_id | FK → organizations | scoped per org so "Doctor" in Hospital ≠ "Doctor" elsewhere |
| name | string | e.g. Receptionist, Registrar, Data Scientist |
| description | text | |

### user_roles
| Column | Type | Notes |
|---|---|---|
| user_id | FK → users | |
| role_id | FK → roles | many-to-many: a user could hold >1 role |

### role_field_permissions
The core of the policy engine - per role, per field, what action applies.

| Column | Type | Notes |
|---|---|---|
| id | UUID PK | |
| role_id | FK → roles | |
| dataset_type | string | e.g. `patient_record`, `student_record`, `transaction_record` |
| field_name | string | e.g. `diagnosis`, `aadhaar_number` |
| action | enum | `show` \| `mask` \| `restrict` \| `deny` |
| purpose_scope | string, nullable | e.g. only applies when purpose = `billing` |

### role_policies
Simpler fallback/default when no explicit field permission exists - "what's the max risk level
this role can see by default for this purpose."

| Column | Type | Notes |
|---|---|---|
| id | UUID PK | |
| role_id | FK → roles | |
| purpose | string | e.g. `treatment`, `scheduling`, `campus_placement` |
| max_risk_level | enum | `low` \| `medium` \| `high` \| `restricted` |

### datasets
| Column | Type | Notes |
|---|---|---|
| id | UUID PK | |
| org_id | FK → organizations | |
| name | string | |
| dataset_type | string | `patient_record` \| `student_record` \| `transaction_record` |
| source_type | enum | `upload` \| `manual_entry` |
| uploaded_by | FK → users | |
| created_at | timestamp | |
| retention_expires_at | timestamp, nullable | DPDP storage-limitation enforcement |

### dataset_records
Stores actual rows. Using a JSON blob per record (rather than dynamic columns) keeps one schema
working across all three very different record shapes.

| Column | Type | Notes |
|---|---|---|
| id | UUID PK | |
| dataset_id | FK → datasets | |
| raw_data | JSON | `{"full_name": "...", "aadhaar_number": "...", ...}` |
| created_at | timestamp | |

### detections
Output of the PII detection service (regex + NER) run against a record's fields. Does **not**
store the raw matched text - only type/location/confidence - so the detection log itself can't
leak PII.

| Column | Type | Notes |
|---|---|---|
| id | UUID PK | |
| record_id | FK → dataset_records | |
| field_name | string | |
| entity_type | string | `PERSON`, `EMAIL`, `PHONE`, `AADHAAR`, `PAN`, `ACCOUNT_NUMBER`, etc. |
| confidence | float, nullable | NER confidence score; null for deterministic regex matches |
| detected_at | timestamp | |

### risk_rules
The configurable rule engine. Admin-editable. See `03_risk_rules_engine.md` for the full set.

| Column | Type | Notes |
|---|---|---|
| id | UUID PK | |
| org_id | FK → organizations, nullable | null = global default rule |
| domain_type | string | `hospital` \| `university` \| `banking` |
| match_type | enum | `entity_type` \| `field_name` \| `regex_pattern` |
| match_value | string | e.g. `AADHAAR`, `diagnosis`, `\d{12}` |
| risk_level | enum | `low` \| `medium` \| `high` \| `restricted` |
| default_action | enum | `show` \| `mask` \| `restrict` \| `deny` |
| is_active | bool | admin can disable a rule without deleting it |
| description | text | |

### risk_labels
The result of applying `risk_rules` to a specific `detections` row - cached so we don't
re-evaluate rules every read.

| Column | Type | Notes |
|---|---|---|
| id | UUID PK | |
| detection_id | FK → detections | |
| rule_id | FK → risk_rules | which rule fired |
| risk_level | enum | |

### access_requests
Logged every time a user asks to view/share/transform a record - this is what the policy engine
evaluates against.

| Column | Type | Notes |
|---|---|---|
| id | UUID PK | |
| user_id | FK → users | |
| record_id | FK → dataset_records, nullable | null for dataset-level requests (e.g. Mode 2/3) |
| dataset_id | FK → datasets, nullable | |
| purpose | string | e.g. `treatment`, `campus_placement`, `fraud_model_training` |
| requested_at | timestamp | |

### policy_decisions
Per-field outcome of one access request.

| Column | Type | Notes |
|---|---|---|
| id | UUID PK | |
| access_request_id | FK → access_requests | |
| field_name | string | |
| decision | enum | `allow` \| `mask` \| `restrict` \| `deny` |
| reason | string | which rule/policy produced this, for audit explainability |

### transformation_jobs
Mode 2 (sharing) and Mode 3 (synthetic/DP) both produce a job.

| Column | Type | Notes |
|---|---|---|
| id | UUID PK | |
| org_id | FK → organizations | |
| dataset_id | FK → datasets | |
| job_type | enum | `masking` \| `pseudonymisation` \| `synthetic_generation` \| `dp_aggregate` |
| status | enum | `pending` \| `running` \| `completed` \| `failed` \| `cancelled` |
| requested_by | FK → users | |
| purpose | string | |
| created_at | timestamp | |
| completed_at | timestamp, nullable | |

### transformation_results
| Column | Type | Notes |
|---|---|---|
| id | UUID PK | |
| job_id | FK → transformation_jobs | |
| output_location | string | path/blob reference to the output file |
| metadata | JSON | transformations applied, retention date, DP epsilon/delta if applicable |
| validation_status | enum | `passed` \| `warning` \| `failed` |
| validation_notes | text | e.g. "pseudonym consistency checked; no direct identifiers remain" |

### security_events
The audit trail - applies to every mode, every access, every transformation.

| Column | Type | Notes |
|---|---|---|
| id | UUID PK | |
| user_id | FK → users | |
| action | string | e.g. `view_record`, `export_release`, `generate_synthetic`, `run_dp_query` |
| resource_type | string | |
| resource_id | UUID, nullable | |
| outcome | enum | `success` \| `denied` \| `error` |
| timestamp | timestamp | |
| ip_address | string, nullable | |

**Rule: no raw PII values ever go into this table - only metadata.**

### consent_records (demo)
| Column | Type | Notes |
|---|---|---|
| id | UUID PK | |
| org_id | FK → organizations | |
| data_subject_ref | string | reference to the patient/student/customer (not identifying by itself) |
| purpose | string | |
| granted_at | timestamp | |

### retention_policies
| Column | Type | Notes |
|---|---|---|
| id | UUID PK | |
| org_id | FK → organizations | |
| dataset_type | string | |
| retention_days | integer | |

---

## Which database engine, concretely

| Data | Engine | Reasoning |
|---|---|---|
| All tables above | SQLite (dev) → PostgreSQL (prod) | Relational, needs integrity/FKs, same models both ways |
| JWT refresh-token blacklist | Redis | Needs TTL expiry, fast lookup, no need to persist forever |
| Session/rate-limit counters | Redis | Ephemeral, high read/write frequency |
| Cached detection results (hash of input text → cached entities) | Redis | Avoid re-running NER on identical input |
| Live event pub/sub (feeds WebSocket broadcasts to Admin dashboard) | Redis pub/sub | Decouples the backend process that does the work from the one pushing to browsers |
| Transformation job *live* progress (while running, before it's `completed`) | Redis (then synced to Postgres/SQLite on completion) | Fast read for progress bars, permanent record once done |

Migrations: use **Alembic** (SQLAlchemy's migration tool) from day one, even on SQLite - this
makes the eventual SQLite→PostgreSQL move and any schema changes trivial and trackable in git.

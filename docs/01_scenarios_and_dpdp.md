# Scenarios & DPDP Mapping

This document is the single source of truth for the three operating modes: who the roles are,
what fields exist, what risk level each field gets, what each role is allowed to see, and how
each mode ties back to India's Digital Personal Data Protection Act, 2023 (DPDP).

Nothing here is legally binding — the project demonstrates engineering practices *aligned with*
DPDP principles, not legal certification (see SRS §1.1, §2.6).

---

## MODE 1 — Internal Privacy Protection — Domain: HOSPITAL

### Story
City General Hospital has one patient-record system. Different staff need different levels of
access to do their jobs. The platform sits between the database and the user, showing only what
their role + stated purpose allows.

### Roles

| Role | Who they are | Purpose for accessing data |
|---|---|---|
| Receptionist | Front desk staff | Scheduling, identity verification |
| Nurse | Ward/floor nurse | Treatment prep, allergy/vitals check |
| Doctor | Treating physician | Diagnosis, treatment, full medical history |
| Billing Admin | Finance department | Insurance claims, invoicing |
| Hospital Admin | System administrator | Manage roles, audit access, configure rules |

### Sample Patient Record & Risk Classification

| Field | Example Value | PII Type | Risk Level |
|---|---|---|---|
| Patient ID | PAT-20241087 | Identifier | High |
| Full Name | Ananya Sharma | Person Name (NER) | High |
| Date of Birth | 1992-03-15 | DOB (regex) | Medium |
| Gender | Female | Demographic | Low |
| Phone | +91-98765-43210 | Phone (regex) | High |
| Email | ananya.sharma@email.com | Email (regex) | High |
| Aadhaar Number | 1234-5678-9012 | Govt ID (regex) | Restricted |
| Blood Group | B+ | Medical | Low |
| Allergies | Penicillin, Sulfa drugs | Medical | Medium |
| Diagnosis | Type 2 Diabetes Mellitus | Sensitive Medical | Restricted |
| Prescribed Medication | Metformin 500mg, 2x daily | Medical Treatment | High |
| Treating Doctor | Dr. Rajesh Patel | Person Name | Medium |
| Room / Ward | Ward 3B, Bed 12 | Location | Low |
| Admission Date | 2024-10-20 | Date | Low |
| Insurance Provider | Star Health Insurance | Financial | Medium |
| Insurance Policy No. | SHI-9988776655 | Financial ID | High |
| Billing Amount | ₹45,000 | Financial | Medium |
| Emergency Contact | Vikram Sharma, +91-91234-56789 | Person + Phone | High |

### What Each Role Sees

**Receptionist** (purpose: scheduling/identity verification)
- Shown: Patient ID, Full Name, Gender, Room/Ward, Admission Date
- Masked: DOB (`****-**-15`), Phone (`+91-*****-*3210`), Email (`a*****@email.com`)
- Restricted: Aadhaar, Diagnosis, Medication, Insurance fields, Billing Amount

**Nurse** (purpose: treatment prep)
- Shown: Patient ID, Full Name, DOB, Blood Group, Allergies, Room/Ward
- Masked: Phone, Emergency Contact phone
- Restricted: Aadhaar, Insurance fields, Billing Amount

**Doctor** (purpose: treatment)
- Shown: Patient ID, Full Name, DOB, Blood Group, Allergies, Diagnosis, Medication, Treating Doctor
- Masked: Phone, Emergency Contact phone
- Restricted: Aadhaar, Insurance Policy No., Billing Amount

**Billing Admin** (purpose: billing/insurance)
- Shown: Patient ID, Full Name, Insurance Provider, Insurance Policy No., Billing Amount
- Restricted: Aadhaar, Diagnosis, Medication, Allergies

**Hospital Admin** — sees everything by default, but Aadhaar stays masked even for Admin unless
explicitly requested with a logged reason. Admin also sees the audit log and configures rules.

### Mode 1 Flow
1. User logs in → dashboard shows their role
2. User selects/searches a patient record + selects a purpose
3. System runs detection (regex + NER) on the record
4. Risk engine labels each field
5. Policy engine checks role + purpose → per-field decision (show/mask/restrict)
6. Screen renders record with appropriate masking + a summary panel
   ("12 fields detected, 5 shown, 3 masked, 4 restricted")
7. Security event logged: `{role, user_id, record_id, fields_shown, timestamp}` — no raw PII in the log

---

## MODE 2 — Privacy-Preserving Data Sharing — Domain: UNIVERSITY

### Story
A university's placement cell needs to share a student dataset with an external recruiter for
campus placement. The recruiter needs academic performance and skills — not Aadhaar, parent
details, phone numbers, or hostel assignment.

### Roles

| Role | Who they are | Purpose for accessing data |
|---|---|---|
| Registrar | Owns student records | Prepares dataset for sharing |
| Placement Officer | University staff | Selects sharing purpose, reviews transformations |
| External Recruiter | Outside company (e.g. a hiring company) | Receives only the approved release candidate |

### Sample Student Record & Risk Classification

| Field | Example | PII Type | Risk Level |
|---|---|---|---|
| Student ID | STU-2024-0456 | Identifier | High |
| Full Name | Kavya Nair | Person Name | High |
| Email | kavya.nair@university.edu | Email | High |
| Phone | +91-99887-76655 | Phone | High |
| Date of Birth | 2003-07-22 | DOB | Medium |
| Aadhaar Number | 2345-6789-0123 | Govt ID | Restricted |
| Department | Computer Science | Category | Low |
| Semester | 5th | Category | Low |
| CGPA | 8.4 | Academic | Medium |
| Attendance % | 78% | Academic | Medium |
| Backlogs | 0 | Academic | Medium |
| Scholarship | Merit — ₹50,000/yr | Financial | Medium |
| Hostel Room | Block A, Room 312 | Location | Low |
| Parent Name | Suresh Nair | Person Name | High |
| Parent Phone | +91-88776-65544 | Phone | High |

### The Sharing Workflow
1. Registrar uploads the dataset (CSV)
2. Platform detects PII, classifies risk → PII review screen
3. Placement Officer selects purpose: **"Campus Placement Sharing"**
4. Platform recommends transformations per field:
   - Full Name, Student ID → **Pseudonymise** (`Student_001`)
   - Aadhaar, Parent Name, Parent Phone, Phone, Email, Hostel Room → **Remove**
   - CGPA, Department, Semester, Backlogs → **Keep**
   - Attendance → **Generalize** into bands (e.g. `75-85%`)
5. Officer reviews/adjusts, confirms
6. Platform generates the release candidate + runs a **validation step**
   (consistent pseudonyms? any direct identifiers leaked? re-identification risk warning shown)
7. Officer approves → dataset released with a metadata stamp:
   `purpose: campus_placement, generated: <date>, retention: 30_days, transformations: [pseudonymisation, field_removal, generalization]`
8. External Recruiter can only download the **approved release**, never the original

### Example Transformation

| Original | → Transformed |
|---|---|
| Kavya Nair | Student_001 |
| STU-2024-0456 | STU_HASH_7F3A |
| 2345-6789-0123 (Aadhaar) | *(removed)* |
| CGPA 8.4 | 8.4 |
| Attendance 78% | 75–85% |
| Suresh Nair, +91-88776-65544 | *(removed)* |

Platform displays a standing warning: *"Pseudonymisation does not guarantee anonymisation.
Re-identification may be possible with external data."*

---

## MODE 3 — Privacy-Preserving AI/Analytics — Domain: BANKING

### Story
A bank's data science team needs to train a fraud-detection model but cannot use real customer
transaction data for development. The platform generates synthetic transactions preserving
statistical patterns, or answers aggregate questions with differential privacy.

### Roles

| Role | Who they are | Purpose for accessing data |
|---|---|---|
| Bank Data Officer | Privacy/compliance team | Prepares data for synthetic generation |
| Data Scientist | ML/fraud-detection team | Trains models on synthetic data, runs DP queries |
| Compliance Officer / Dean-equivalent | Oversight | Reviews aggregate analytics, monitors DP budget |

### Sample Transaction Record & Risk Classification

| Field | Example | PII Type | Risk Level |
|---|---|---|---|
| Account Holder | Rahul Mehra | Person Name | High |
| Account Number | 1234567890123456 | Financial ID | Restricted |
| PAN | ABCDE1234F | Govt ID (regex) | Restricted |
| Phone | +91-87654-32100 | Phone | High |
| Email | rahul.mehra@mail.com | Email | High |
| Branch | Connaught Place, Delhi | Location | Low |
| Transaction Date | 2024-10-15 | Date | Low |
| Transaction Type | UPI Transfer | Category | Low |
| Amount | ₹12,500 | Financial | Medium |
| Recipient | Priya Singh | Person Name | High |
| Recipient Account | 9876543210987654 | Financial ID | Restricted |
| Balance After | ₹2,34,500 | Financial | Medium |
| Merchant Category | Electronics | Category | Low |

### Sub-feature A: Synthetic Data Generation
1. Bank Data Officer uploads the real transaction dataset
2. Platform detects PII, classifies risk
3. Officer selects: **"Generate synthetic data for fraud-model training"**
4. Platform generates synthetic rows that:
   - Replace all names/account numbers/PAN/phone/email with fake equivalents (Faker)
   - Preserve statistical distributions (amount spread, time-of-day patterns, transaction-type ratios)
   - Preserve correlations (e.g. unusual-hour + high-amount → flagged pattern ratio preserved)
   - Break any 1-to-1 mapping to real customers
5. Output: synthetic CSV labelled `SYNTHETIC — NOT REAL CUSTOMER DATA`
6. Data Scientist trains on the synthetic set

### Sub-feature B: Differential Privacy Aggregate Queries (optional, if feasible)

| Query | Real Answer | DP Answer (with noise) |
|---|---|---|
| Average transaction amount this month? | ₹8,430 | ₹8,390 ± 120 |
| How many accounts had transactions > ₹1,00,000? | 47 | 44 ± 5 |
| Transaction-type distribution? | exact histogram | noisy histogram |

Platform shows the privacy budget used (`ε = 1.0, δ = 10⁻⁵`) and warns when it's running low, to
prevent many narrow queries from reverse-engineering individual records.

---

## DPDP Principle Mapping (applies across all three modes)

| DPDP Principle | What it means | Where it shows up here |
|---|---|---|
| Purpose Limitation | Use data only for the stated purpose | User selects a purpose before access; policy engine checks role + purpose together |
| Data Minimisation | Show/share only what's needed | Masking in Mode 1; field removal/generalization in Mode 2; synthetic-only in Mode 3 |
| Consent & Notice | Data subject should know what's happening | Demo notice shown at data intake: purpose, fields collected, retention period |
| Storage Limitation / Retention | Don't keep data longer than needed | `retention_expires_at` on datasets; Mode 2 release candidates auto-expire (e.g. 30 days) |
| Data Principal Rights | Right to access/correct/erase own data | Demo "Data Subject Panel": who accessed my record, request deletion |
| Security Safeguards | Protect data with technical measures | Argon2id hashing, TLS, encryption at rest, server-side RBAC, no PII in logs |
| Accountability / Audit | Be able to demonstrate compliance | `security_events` table logged on every access/share/transform, viewable by Admin |
| Data Fiduciary Obligations | Org processing data has responsibilities | The platform itself is the tool that helps the org (hospital/university/bank) meet these obligations |

### DPDP Compliance Dashboard (Admin-only screen)
A small dashboard summarizing: purpose-tagged access %, fields masked this period, encryption
status, audit event count, datasets past retention date, active consent records, pending deletion
requests. This demonstrates engineering alignment with DPDP — it does not certify legal compliance.

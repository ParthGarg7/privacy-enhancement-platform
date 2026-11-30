"""
Synthetic demo-data generators for the three domains.

ALL data produced here is fake (Faker + randomness). No real person's data is used anywhere.
Field names match the risk-rule `match_value` keys so detection/risk/policy line up end to end.
"""
from __future__ import annotations

import random
import string

from faker import Faker

# Indian locale for realistic names, cities, and phone formats.
fake = Faker("en_IN")


def _aadhaar() -> str:
    """Fake Aadhaar-shaped number: 4-4-4 digits. NOT a real/valid Aadhaar."""
    return "-".join("".join(random.choices(string.digits, k=4)) for _ in range(3))


def _pan() -> str:
    """Fake PAN-shaped string: 5 letters + 4 digits + 1 letter."""
    return (
        "".join(random.choices(string.ascii_uppercase, k=5))
        + "".join(random.choices(string.digits, k=4))
        + random.choice(string.ascii_uppercase)
    )


def _phone() -> str:
    """Fake +91 mobile number."""
    return "+91-" + "".join(random.choices(string.digits, k=5)) + "-" + "".join(random.choices(string.digits, k=5))


# ---------------------------------------------------------------------------
# HOSPITAL — patient_record
# ---------------------------------------------------------------------------
def generate_patient_record() -> dict:
    name = fake.name()
    first = name.split()[0].lower()
    diagnoses = ["Type 2 Diabetes Mellitus", "Hypertension", "Asthma", "Migraine", "Anemia"]
    meds = ["Metformin 500mg, twice daily", "Amlodipine 5mg, once daily",
            "Salbutamol inhaler, as needed", "Paracetamol 650mg, thrice daily"]
    return {
        "patient_id": "PAT-" + "".join(random.choices(string.digits, k=8)),
        "full_name": name,
        "date_of_birth": fake.date_of_birth(minimum_age=1, maximum_age=90).isoformat(),
        "gender": random.choice(["Male", "Female", "Other"]),
        "phone": _phone(),
        "email": f"{first}.{random.randint(1, 999)}@example.com",
        "aadhaar_number": _aadhaar(),
        "blood_group": random.choice(["A+", "A-", "B+", "B-", "O+", "O-", "AB+", "AB-"]),
        "allergies": random.choice(["Penicillin, Sulfa drugs", "None known", "Pollen", "Lactose"]),
        "diagnosis": random.choice(diagnoses),
        "prescribed_medication": random.choice(meds),
        "treating_doctor": "Dr. " + fake.name(),
        "room_ward": f"Ward {random.randint(1, 5)}{random.choice('ABC')}, Bed {random.randint(1, 30)}",
        "admission_date": fake.date_this_year().isoformat(),
        "insurance_provider": random.choice(["Star Health", "HDFC Ergo", "ICICI Lombard", "LIC"]),
        "insurance_policy_no": "POL-" + "".join(random.choices(string.digits, k=10)),
        "billing_amount": f"₹{random.randint(5, 120) * 1000:,}",
        "emergency_contact": f"{fake.name()}, {_phone()}",
    }


# ---------------------------------------------------------------------------
# UNIVERSITY — student_record
# ---------------------------------------------------------------------------
def generate_student_record() -> dict:
    name = fake.name()
    first = name.split()[0].lower()
    depts = ["Computer Science", "Mechanical", "Electronics", "Civil", "Chemical"]
    return {
        "student_id": f"STU-2024-{random.randint(1, 9999):04d}",
        "full_name": name,
        "email": f"{first}.{random.randint(1, 999)}@university.edu",
        "phone": _phone(),
        "date_of_birth": fake.date_of_birth(minimum_age=17, maximum_age=25).isoformat(),
        "aadhaar_number": _aadhaar(),
        "department": random.choice(depts),
        "semester": f"{random.randint(1, 8)}",
        "cgpa": round(random.uniform(5.0, 9.8), 2),
        "attendance_percent": random.randint(55, 100),
        "backlogs": random.randint(0, 4),
        "scholarship": random.choice(["None", "Merit - ₹50,000/yr", "Need-based - ₹30,000/yr"]),
        "hostel_room": f"Block {random.choice('ABCD')}, Room {random.randint(100, 499)}",
        "parent_name": fake.name(),
        "parent_phone": _phone(),
    }


# ---------------------------------------------------------------------------
# BANKING — transaction_record
# ---------------------------------------------------------------------------
def generate_transaction_record() -> dict:
    return {
        "account_holder": fake.name(),
        "account_number": "".join(random.choices(string.digits, k=16)),
        "pan": _pan(),
        "phone": _phone(),
        "email": fake.email(),
        "branch": f"{fake.city()} Branch",
        "transaction_date": fake.date_this_year().isoformat(),
        "transaction_type": random.choice(["UPI Transfer", "NEFT", "ATM Withdrawal", "Card Payment"]),
        "amount": f"₹{random.randint(1, 200) * 100:,}",
        "recipient": fake.name(),
        "recipient_account": "".join(random.choices(string.digits, k=16)),
        "balance_after": f"₹{random.randint(5, 500) * 1000:,}",
        "merchant_category": random.choice(["Electronics", "Groceries", "Fuel", "Dining", "Travel"]),
    }


# Map domain -> (dataset_type, generator function) for the seeder.
GENERATORS = {
    "hospital": ("patient_record", generate_patient_record),
    "university": ("student_record", generate_student_record),
    "banking": ("transaction_record", generate_transaction_record),
}

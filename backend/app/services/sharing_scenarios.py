"""
Loader for Mode 2 sharing scenarios (see app/db/seed/data/sharing_scenarios.json).

A scenario pairs a real-world sharing purpose with a default per-field transformation plan.
The admin panel lists the scenarios, pre-fills the chosen one's plan, and lets the admin
override any field before generating the release.
"""
from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path

_PATH = Path(__file__).parent.parent / "db" / "seed" / "data" / "sharing_scenarios.json"


@lru_cache(maxsize=1)
def _load() -> dict:
    with open(_PATH, encoding="utf-8") as f:
        return json.load(f)


def list_scenarios(dataset_type: str) -> list[dict]:
    """Return scenario summaries (id, name, purpose, description) for a dataset type."""
    scenarios = _load().get(dataset_type, [])
    return [
        {"id": s["id"], "name": s["name"], "purpose": s["purpose"], "description": s["description"]}
        for s in scenarios
    ]


def get_scenario(dataset_type: str, scenario_id: str) -> dict | None:
    """Return the full scenario (including its per-field plan), or None if not found."""
    for s in _load().get(dataset_type, []):
        if s["id"] == scenario_id:
            return s
    return None


def plan_for(dataset_type: str, scenario_id: str) -> dict:
    """Return just the per-field plan for a scenario (empty dict if the scenario is unknown)."""
    s = get_scenario(dataset_type, scenario_id)
    return s["plan"] if s else {}

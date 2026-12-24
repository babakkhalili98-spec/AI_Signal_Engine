"""Curated external evidence stored as reference DNA, separate from market outcomes.

External literature can seed and preserve established mechanisms, but it must
never inflate instrument sample counts or directly change production scoring.
"""
from __future__ import annotations

import re
from typing import Any

from .research_database import ResearchDatabase

EVIDENCE_CLASSES = {
    "ESTABLISHED_MECHANISM",
    "REPLICATED_EMPIRICAL",
    "SINGLE_STUDY",
    "PRELIMINARY",
    "CONTRADICTED_OR_MIXED",
}


def _slug(value: Any) -> str:
    return re.sub(r"[^A-Za-z0-9_.-]+", "_", str(value or "")).strip("_")


def record_external_dna_reference(
    finding: dict,
    database: ResearchDatabase,
) -> dict:
    """Save a sourced external finding to reference DNA after basic validation.

    Required: stable id, title, source, year, URL, mechanism/finding, scope,
    limitations and evidence_class. This function records provenance; it does
    not independently certify a paper or promote the claim to production.
    """
    if not isinstance(finding, dict):
        raise TypeError("finding must be a dictionary")
    required = (
        "finding_id", "title", "source", "year", "url",
        "finding", "scope", "limitations", "evidence_class",
    )
    missing = [key for key in required if finding.get(key) in (None, "")]
    if missing:
        raise ValueError(f"Missing external evidence fields: {', '.join(missing)}")

    evidence_class = str(finding["evidence_class"]).upper()
    if evidence_class not in EVIDENCE_CLASSES:
        raise ValueError(f"Unsupported evidence_class: {evidence_class}")
    finding_id = _slug(finding["finding_id"])
    if not finding_id:
        raise ValueError("finding_id must contain a safe identifier")

    record = {
        **finding,
        "finding_id": finding_id,
        "year": int(finding["year"]),
        "evidence_class": evidence_class,
        "dna_layer": "EXTERNAL_REFERENCE",
        "status": "REFERENCE_ONLY",
        "verified_by_project": False,
        "instrument_sample_contribution": 0,
        "production_scoring_effect": False,
        "requires_instrument_specific_testing": True,
    }
    database.save_research_finding("dna_reference", finding_id, record)
    return {
        "stored": True,
        "finding_id": finding_id,
        "dna_layer": "EXTERNAL_REFERENCE",
        "status": "REFERENCE_ONLY",
        "production_effect": False,
    }

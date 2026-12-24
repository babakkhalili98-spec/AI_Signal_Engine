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


# Curated starter references. These are literature priors, not engine outcomes.
CORE_EXTERNAL_DNA_REFERENCES = (
    {
        "finding_id": "monetary_policy_surprise_fx_response",
        "title": "The Sensitivity of the U.S. Dollar Exchange Rate to Changes in Monetary Policy Expectations",
        "source": "Stephanie E. Curcuru, Federal Reserve IFDP Notes",
        "year": 2017,
        "url": "https://www.federalreserve.gov/econres/notes/ifdp-notes/the-sensitivity-of-the-us-dollar-exchange-rate-to-changes-in-monetary-policy-expectations-20170922.htm",
        "finding": "Unexpected changes in relative U.S. monetary-policy expectations can move the dollar; anticipated policy changes should have much less announcement effect.",
        "scope": "U.S. dollar exchange rates around monetary-policy expectation changes.",
        "limitations": "Currency-specific and time-varying response; not a universal mapping from announced policy-rate level to FX direction.",
        "evidence_class": "REPLICATED_EMPIRICAL",
    },
    {
        "finding_id": "fed_policy_vs_information_shock",
        "title": "Monetary Policy Announcements, Information Shocks, and Exchange Rate Dynamics",
        "source": "Daniel Gründler, Eric Mayer and Johann Scharler, Open Economies Review",
        "year": 2023,
        "url": "https://link.springer.com/article/10.1007/s11079-022-09682-6",
        "finding": "Pure contractionary policy shocks and central-bank information shocks can produce different timing and persistence in exchange-rate responses.",
        "scope": "High-frequency FX and financial-market responses around U.S. FOMC announcements.",
        "limitations": "Identified shock types and studied sample; do not generalize to every central bank, pair or timeframe.",
        "evidence_class": "SINGLE_STUDY",
    },
    {
        "finding_id": "policy_surprise_fx_response_mixed_evidence",
        "title": "Monetary Policy and Exchange Rates during the Global Tightening",
        "source": "Emre Yoldas, Federal Reserve FEDS Notes",
        "year": 2024,
        "url": "https://www.federalreserve.gov/econres/notes/feds-notes/monetary-policy-and-exchange-rates-during-the-global-tightening-20240510.html",
        "finding": "Across a broad currency sample, exchange-rate movements were not generally consistent with survey-based interest-rate surprises; results were more directionally consistent among advanced-economy currencies.",
        "scope": "Global tightening period and broad set of currencies.",
        "limitations": "Period-specific findings; emphasizes heterogeneity and other drivers such as global risk appetite.",
        "evidence_class": "CONTRADICTED_OR_MIXED",
    },
    {
        "finding_id": "fed_surprise_currency_returns_2026",
        "title": "U.S. Interest Rate Surprises and Currency Returns",
        "source": "The Review of Financial Studies",
        "year": 2026,
        "url": "https://academic.oup.com/rfs/advance-article/doi/10.1093/rfs/hhag109/9214405",
        "finding": "Currency exposures to U.S. monetary-policy and central-bank information shocks are heterogeneous across currencies and time.",
        "scope": "Currency returns and exposure to U.S. monetary-policy shocks; published 10 December 2026.",
        "limitations": "Does not establish a universal same-direction response for all currency pairs or a direct gold-price rule.",
        "evidence_class": "SINGLE_STUDY",
    },
)


def seed_core_external_dna_references(database: ResearchDatabase) -> list[dict]:
    """Idempotently seed curated monetary-policy/FX literature into reference DNA."""
    results = []
    for finding in CORE_EXTERNAL_DNA_REFERENCES:
        results.append(record_external_dna_reference(dict(finding), database))
    return results

import pytest

from RnD.external_dna_registry import record_external_dna_reference
from RnD.research_database import ResearchDatabase


def test_reputable_external_finding_is_stored_as_reference_only(tmp_path):
    database = ResearchDatabase(str(tmp_path))
    result = record_external_dna_reference({
        "finding_id": "fed_fx_information_shock",
        "title": "Monetary Policy Announcements, Information Shocks, and Exchange Rate Dynamics",
        "source": "Gründler, Mayer and Scharler",
        "year": 2023,
        "url": "https://link.springer.com/article/10.1007/s11079-022-09682-6",
        "finding": "Policy and central-bank information shocks can produce different exchange-rate responses.",
        "scope": "Published empirical research; not a universal intraday trading rule.",
        "limitations": "Instrument, period and identification-method dependent.",
        "evidence_class": "SINGLE_STUDY",
    }, database)
    assert result["stored"] is True
    assert result["dna_layer"] == "EXTERNAL_REFERENCE"
    saved = database.load_research_finding("dna_reference", "fed_fx_information_shock")
    assert saved["instrument_sample_contribution"] == 0
    assert saved["production_scoring_effect"] is False
    assert saved["requires_instrument_specific_testing"] is True


def test_external_finding_requires_provenance_and_limitations(tmp_path):
    database = ResearchDatabase(str(tmp_path))
    with pytest.raises(ValueError):
        record_external_dna_reference({
            "finding_id": "unsupported",
            "title": "Claim without source",
            "evidence_class": "ESTABLISHED_MECHANISM",
        }, database)


def test_external_evidence_class_must_be_declared(tmp_path):
    database = ResearchDatabase(str(tmp_path))
    finding = {
        "finding_id": "bad_class", "title": "x", "source": "x", "year": 2024,
        "url": "https://example.com", "finding": "x", "scope": "x",
        "limitations": "x", "evidence_class": "CERTAIN",
    }
    with pytest.raises(ValueError):
        record_external_dna_reference(finding, database)


def test_core_monetary_policy_references_seed_reference_dna_only(tmp_path):
    from RnD.external_dna_registry import seed_core_external_dna_references
    database = ResearchDatabase(str(tmp_path))
    results = seed_core_external_dna_references(database)
    assert len(results) >= 3
    assert all(item["status"] == "REFERENCE_ONLY" for item in results)
    saved = database.get_all_research_findings("dna_reference")
    assert len(saved) >= 3
    assert all(item["instrument_sample_contribution"] == 0 for item in saved)
    assert all(item["production_scoring_effect"] is False for item in saved)

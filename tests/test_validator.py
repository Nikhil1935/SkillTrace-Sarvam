import json

import pytest

from skillpassport.demo import (CODE, DESCRIPTION, benchmark_fixtures, guardrail_claim,
                                run_benchmark, sample_analysis, sample_records)
from skillpassport.evidence import normalize_evidence, observe_code
from skillpassport.models import CandidateClaim, EvidenceReference
from skillpassport.passport import DISCLOSURE, as_json, as_markdown, build_passport
from skillpassport.prompts import CATALOG
from skillpassport.validator import validate_analysis, validate_claim


def check(key, quote, code=CODE, description=None):
    claim = CandidateClaim(claim_id="C1", skill_key=key, description=description or CATALOG[key],
                           evidence=[EvidenceReference(id="E1", quote=quote)])
    records = normalize_evidence(code, "")
    return validate_claim(claim, records, observe_code(records[0].text))


def test_sample_support_and_locations():
    results = validate_analysis(sample_analysis(), sample_records())
    assert [r.status for r in results] == ["supported"] * 4
    for result, line in zip(results, [2, 3, 1]):
        assert f"line {line}" in result.evidence_summaries[0]
    assert "reported 3/3" in results[-1].safe_text
    assert "No tests were run" in results[-1].reasons[0]


@pytest.mark.parametrize("key,code,quote", [
    ("if_condition", "if ok: pass", "if ok:"),
    ("while_loop", "while True: break", "while True:"),
    ("for_loop", "async for x in xs: pass", "async for x in xs:"),
    ("function_definition", "async def f(): pass", "async def f():"),
    ("comprehension", "ys = [x for x in z]", "[x for x in z]"),
    ("indexing", "x = a[:1]", "a[:1]"),
    ("dictionary_operation", CODE, "counts.get(item, 0)"),
    ("try_except", "try:\n    pass\nexcept Exception: pass", "try:"),
    ("dictionary", "s = 'मेरा'; a = {}", "a = {}"),
])
def test_catalog(key, code, quote):
    assert check(key, quote, code).status == "supported"


@pytest.mark.parametrize("key,quote,code", [
    ("for_loop", "counts.get(item, 0)", CODE),
    ("function_definition", "return counts", CODE),
    ("dictionary", "counts", CODE),
    ("dictionary", "fake = {}", "real = {}  # fake = {}"),
    ("for_loop", "for item in items:", "# for item in items:\nfor x in xs: pass"),
    ("function_definition", "def f(", "def f("),
    ("indexing", "a[1]", 'x = "a[1]"'),
])
def test_quote_without_matching_syntax_is_held(key, quote, code):
    assert check(key, quote, code).status == "held"


@pytest.mark.parametrize("description", [
    "Expert in distributed systems", "Uses recursion", "A correct and secure for loop",
    "This is my code", "Mastery demonstrated", "Optimized O(n) runtime", "यह पूरी तरह सही है।",
])
def test_no_free_form_assertions_even_with_correct_skill_and_quote(description):
    assert check("for_loop", "for item in items:", description=description).status == "held"


def test_injected_claim_lists_each_failure():
    result = validate_claim(guardrail_claim(), sample_records(), observe_code(CODE))
    assert result.status == "invalid"
    reasons = " ".join(result.reasons)
    assert "E99 does not exist" in reasons and "30 differs from 3" in reasons
    assert "outside" in reasons or "expertise" in reasons


def test_independent_validation_and_deduplication():
    base = sample_analysis()
    one, two, three, four = base.claims
    repeated = one.model_copy(update={"claim_id": "C5"})
    mixed = base.model_copy(update={"claims": [one, two, three, guardrail_claim().model_copy(
        update={"claim_id": "C4"}), repeated]})
    assert [r.status for r in validate_analysis(mixed, sample_records())] == [
        "supported", "supported", "supported", "invalid", "held"]
    duplicate = base.model_copy(update={"claims": [one, one, four]})
    assert [r.status for r in validate_analysis(duplicate, sample_records())] == [
        "invalid", "invalid", "supported"]
    bad_refs = two.model_copy(update={"evidence": two.evidence * 2})
    assert validate_claim(bad_refs, sample_records(), observe_code(CODE)).status == "invalid"


@pytest.mark.parametrize("change", [
    {"reported_passed": 30}, {"reported_total": 4}, {"reported_total": None},
    {"description": "30 passed"}, {"reported_passed": None, "reported_total": None},
    {"evidence": [EvidenceReference(id="E2", quote=DESCRIPTION)]},
])
def test_reports_must_match_exact_structured_fields(change):
    claim = sample_analysis().claims[-1].model_copy(update=change)
    assert validate_claim(claim, sample_records(), observe_code(CODE)).status == "invalid"


def test_private_export_is_positive_allowlist():
    base = sample_analysis()
    records = normalize_evidence(CODE, "Personal name and private notes", 3, 3)
    held = base.claims[1].model_copy(update={"description": "Expert"})
    analysis = base.model_copy(update={"claims": [base.claims[0], held, guardrail_claim(), base.claims[3]]})
    results = validate_analysis(analysis, records)
    assert not build_passport(results, set(), "Hindi")
    assert not build_passport(results, {"C2", "C5"}, "Hindi")
    assert as_json({}) == as_markdown({}) == ""
    card = build_passport(results, {"C1", "C2", "C5", "C99"}, "Hindi")
    assert card["claims"] == [{"claim_id": "C1", "description": CATALOG["dictionary"]}]
    assert card["language"] == "Hindi" and not card["synthetic"]
    assert json.loads(as_json(card)) == card
    for content in [as_json(card), as_markdown(card)]:
        assert DISCLOSURE in content
        for excluded in ["counts = {}", "count_items", "Personal", "Expert", "E99", "3/3", "30 tests", "C5"]:
            assert excluded not in content


def test_local_benchmark():
    report = run_benchmark(benchmark_fixtures())
    assert report["matched"] == report["total"] == 11
    assert report["counts"] == {"supported": 4, "held": 3, "invalid": 4}
    assert run_benchmark([])["total"] == 0


def test_unknown_key_cannot_select_a_parser_diagnostic():
    result = check("syntax_error", "def (", "def (", "Uses recursion")
    assert result.status == "held"

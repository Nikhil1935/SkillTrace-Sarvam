"""Check actual quoted spans and structured counts independently of model prose."""

from collections import Counter
import re

from .evidence import observe_code
from .models import Analysis, CandidateClaim, EvidenceRecord, ValidationResult
from .prompts import CATALOG


def _anchor(record: EvidenceRecord, quote: str, key: str, observations: dict) -> int | None:
    # Search every occurrence. A matching word elsewhere on the same line or
    # inside a comment does not establish the presence of the cited syntax.
    if key not in CATALOG:
        return None
    for obs in observations.get(key, []):
        if record.text[obs.start:obs.end] != obs.text:
            continue
        first = max(0, obs.end - len(quote))
        if record.text.find(quote, first, obs.start + len(quote)) != -1:
            return obs.line
    return None


def validate_claim(claim: CandidateClaim, records: list[EvidenceRecord],
                   observations: dict) -> ValidationResult:
    lookup = {r.id: r for r in records}
    invalid, held, summaries = [], [], []
    seen = set()
    code_match = None
    report = None
    key = claim.skill_key
    if len(lookup) != len(records):
        invalid.append("Duplicate evidence record ID.")
    for ref in claim.evidence:
        if ref.id in seen:
            invalid.append(f"{ref.id} was cited twice.")
            continue
        seen.add(ref.id)
        record = lookup.get(ref.id)
        if record is None:
            invalid.append(f"{ref.id} does not exist.")
            continue
        if not ref.quote.strip() or ref.quote not in record.text:
            invalid.append(f"{ref.id} does not contain the exact quote.")
            continue
        source = f"{ref.id} · {record.kind.replace('_', ' ')}"
        if record.kind == "code":
            line = _anchor(record, ref.quote, key, observations)
            if line:
                code_match = f"{ref.id}, line {line}"
                source += f" · line {line}"
        elif record.kind == "test_report":
            report = record
            if ref.quote != report.text:
                invalid.append(f"{ref.id} must quote the full test report.")
        summaries.append(source)

    safe = CATALOG.get(key, "")
    if key not in CATALOG:
        held.append("This claim is outside the catalog. Syntax and reported counts cannot establish expertise.")
    elif claim.description.strip().casefold().rstrip(".") != safe.casefold().rstrip("."):
        held.append("The description differs from the narrow catalog statement for this skill.")

    counts = (claim.reported_passed, claim.reported_total)
    if key == "test_report" or counts != (None, None):
        if report is None:
            invalid.append("Counts need a citation to a structured learner report.")
        else:
            expected = (report.test_passed, report.test_total)
            if counts == (None, None):
                invalid.append("No structured reported counts were supplied.")
            for label, given, actual in zip(("passed", "total"), counts, expected):
                if given != actual:
                    if given is None:
                        invalid.append(f"The claim omits the {label} count in {report.id}.")
                    elif actual is None:
                        invalid.append(f"{report.id} has no reported {label} count.")
                    else:
                        invalid.append(f"Reported {label} count {given} differs from {actual} in {report.id}.")
            if key == "test_report":
                p, t = expected
                if p is not None and t is not None:
                    safe = f"Learner reported {p}/{t} tests passed."
                elif p is not None:
                    safe = f"Learner reported {p} tests passed (total unspecified)."
                else:
                    safe = f"Learner reported {t} tests in total (passed count unspecified)."
        if key != "test_report":
            invalid.append("Report numbers belong in a separate test report claim.")
    elif key in CATALOG and not code_match:
        if "syntax_error" in observations:
            held.extend(observations["syntax_error"])
        else:
            held.append(f"Cited evidence does not demonstrate {key.replace('_', ' ')} in the quoted code.")

    # Even when counts are correct in structured fields, a different number
    # embedded in a custom description cannot be accepted.
    if key == "test_report" and report:
        numbers = re.findall(r"\d+", claim.description)
        expected_numbers = [str(n) for n in (report.test_passed, report.test_total) if n is not None]
        if numbers and numbers != expected_numbers:
            invalid.append(f"Numbers in the description disagree with {report.id}.")
    if invalid or held:
        status = "invalid" if invalid else "held"
        safe = "Inconsistent evidence" if invalid else "Insufficient support"
        reasons = invalid + held
    elif key == "test_report":
        status, reasons = "supported", ["Counts match the learner’s report. No tests were run."]
    else:
        status, reasons = "supported", [f"Matched the quoted syntax in {code_match}."]
    return ValidationResult(claim_id=claim.claim_id, status=status, safe_text=safe,
                            reasons=reasons, evidence_summaries=summaries,
                            synthetic=any(r.synthetic for r in records))


def validate_analysis(analysis: Analysis, records: list[EvidenceRecord]) -> list[ValidationResult]:
    code = next((r.text for r in records if r.kind == "code"), "")
    observed = observe_code(code)
    ids = Counter(c.claim_id for c in analysis.claims)
    results, approved = [], set()
    for claim in analysis.claims:
        result = validate_claim(claim, records, observed)
        # There is at most one code record and one count report per attempt.
        # Auxiliary description quotes must not make a second skill distinct.
        if ids[claim.claim_id] > 1:
            result = result.model_copy(update=dict(status="invalid", safe_text="Duplicate claim ID",
                                                   reasons=[f"{claim.claim_id} is not unique."]))
        elif result.status == "supported":
            if claim.skill_key in approved:
                result = result.model_copy(update=dict(status="held", safe_text="Duplicate claim",
                                                       reasons=["This skill is already supported by the same source."]))
            else:
                approved.add(claim.skill_key)
        results.append(result)
    return results

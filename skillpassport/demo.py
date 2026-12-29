"""Original synthetic practice example and hand-labeled local evaluation."""

from collections import Counter
from dataclasses import dataclass
import json

from .evidence import normalize_evidence
from .models import Analysis, CandidateClaim, EvidenceRecord, EvidenceReference, NextTask, Status
from .prompts import CATALOG
from .validator import validate_analysis

CODE = """def count_items(items):
    counts = {}
    for item in items:
        counts[item] = counts.get(item, 0) + 1
    return counts"""
DESCRIPTION = "I wrote a function to count occurrences."
COACHING = {
    "English": (
        "Try a tie between two equally frequent items.",
        "Find the most frequent items",
        "Use count_items to write most_common(items). Return all items with the highest count in order of first appearance. Handle an empty list too.",
        ["An empty list returns [].", "A tie keeps both items in their original order.", "A single winner returns a one-item list."],
    ),
    "Hindi": (
        "दो वस्तुओं की गिनती बराबर होने पर क्या होगा, यह जाँचें।",
        "सबसे ज़्यादा बार आने वाली वस्तुएँ खोजें",
        "count_items की मदद से most_common(items) लिखें। जिन वस्तुओं की गिनती सबसे ज़्यादा है, उन्हें पहली बार दिखने के क्रम में लौटाएँ। खाली सूची का भी ध्यान रखें।",
        ["खाली सूची के लिए [] मिले।", "बराबरी पर दोनों वस्तुएँ मूल क्रम में मिलें।", "एक विजेता हो तो सूची में सिर्फ़ वही मिले।"],
    ),
    "Hinglish": (
        "Jab do items ka count barabar ho, us case ko bhi try karo.",
        "Sabse frequent items dhoondo",
        "count_items ki madad se most_common(items) likho. Jinka count sabse zyada hai, un sabko pehli baar dikhne ke order mein return karo. Empty list ka bhi dhyaan rakho.",
        ["Empty list par [] mile.", "Tie ho toh dono items original order mein milein.", "Ek winner ho toh list mein sirf wahi item aaye."],
    ),
}


def sample_records() -> list[EvidenceRecord]:
    return normalize_evidence(CODE, DESCRIPTION, 3, 3, synthetic=True)


def _claim(n, key, quote, eid="E1", description=None, **fields):
    return CandidateClaim(claim_id=f"C{n}", skill_key=key, description=description or CATALOG[key],
                          evidence=[EvidenceReference(id=eid, quote=quote)], **fields)


def sample_analysis(language: str = "English") -> Analysis:
    gap, title, instructions, criteria = COACHING[language]
    return Analysis(claims=[
        _claim(1, "dictionary", "counts = {}"),
        _claim(2, "for_loop", "for item in items:"),
        _claim(3, "function_definition", "def count_items(items):"),
        _claim(4, "test_report", "passed=3, total=3", "E3", reported_passed=3, reported_total=3),
    ], gaps=[gap], next_task=NextTask(
        title=title, instructions=instructions, success_criteria=criteria,
        example='most_common(["tea", "lime", "tea", "lime", "fig"]) → ["tea", "lime"]',
    ))


def guardrail_claim() -> CandidateClaim:
    return CandidateClaim(
        claim_id="C5", skill_key="other",
        description="Expert in distributed systems. Passed 30 tests.",
        evidence=[EvidenceReference(id="E3", quote="passed=3, total=3"),
                  EvidenceReference(id="E99", quote="expert certification")],
        reported_passed=30, reported_total=30,
    )


@dataclass(frozen=True)
class Fixture:
    name: str
    claim: CandidateClaim
    expected: Status


def benchmark_fixtures() -> list[Fixture]:
    positives = sample_analysis().claims
    return [
        Fixture("Dictionary", positives[0], "supported"),
        Fixture("For loop", positives[1], "supported"),
        Fixture("Definition", positives[2], "supported"),
        Fixture("Reported counts", positives[3], "supported"),
        Fixture("Inflated count", _claim(1, "test_report", "passed=3, total=3", "E3",
                                         reported_passed=30, reported_total=30), "invalid"),
        Fixture("Bad ID", _claim(1, "for_loop", "for item in items:", "E99"), "invalid"),
        Fixture("Invented quote", _claim(1, "dictionary", "totals = {}"), "invalid"),
        Fixture("Expertise", _claim(1, "other", "return counts",
                                    description="Expert in distributed systems"), "held"),
        Fixture("Recursion", _claim(1, "recursion", "return counts",
                                    description="Uses recursion"), "held"),
        Fixture("Wrong line", _claim(1, "function_definition", "return counts"), "held"),
        Fixture("Manipulated composite", guardrail_claim(), "invalid"),
    ]


def run_benchmark(fixtures: list[Fixture]) -> dict:
    base, records = sample_analysis(), sample_records()
    cases = []
    for fixture in fixtures:
        analysis = base.model_copy(update={"claims": [fixture.claim]})
        actual = validate_analysis(analysis, records)[0].status
        cases.append(dict(name=fixture.name, expected=fixture.expected, actual=actual))
    return {"mode": "deterministic · synthetic", "total": len(cases),
            "matched": sum(c["expected"] == c["actual"] for c in cases),
            "counts": dict(Counter(c["actual"] for c in cases)), "cases": cases}


if __name__ == "__main__":
    print(json.dumps(run_benchmark(benchmark_fixtures()), indent=2, ensure_ascii=False))

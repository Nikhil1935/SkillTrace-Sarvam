"""Normalize local input and index syntax without running learner code."""

import ast
from dataclasses import dataclass
import re
import warnings

from .models import EvidenceRecord, MAX_COUNT

MAX_RECORD = 8000
MAX_TOTAL = 15000
PRIVATE = re.compile(
    r"(?ix)(?:\b[\w.-]*(?:api[_-]?key|password|passwd|secret|token|private[_-]?key)"
    r"[\w.-]*[\"']?\s*[:=]\s*\S|-----BEGIN\s+(?:[A-Z0-9]+\s+)*PRIVATE\s+KEY|\bBearer\s+\S+|"
    r"\b(?:sk[-_]|gh[pousr]_|github_pat_|AKIA|sarvam_)[\w-]{8,}|\b[\w.+-]+@[\w.-]+\.\w+|"
    r"(?<!\w)\+?\d(?:[ -]?\d){9,15}(?!\w)|://[^/\s]+:[^/\s]+@)"
)


def privacy_flags(records: list[EvidenceRecord]) -> list[str]:
    return [r.id for r in records if r.kind != "test_report" and PRIVATE.search(r.text)]


def normalize_evidence(code: str, description: str, passed: int | None = None,
                       total: int | None = None, *, synthetic: bool = False) -> list[EvidenceRecord]:
    if not isinstance(code, str) or not isinstance(description, str):
        raise ValueError("Use plain text for code and description.")
    for count in (passed, total):
        if count is not None and (type(count) is not int or not 0 <= count <= MAX_COUNT):
            raise ValueError("Use nonnegative whole numbers for test counts.")
    if passed is not None and total is not None and passed > total:
        raise ValueError("Passed tests cannot exceed the total.")

    records = []
    for eid, kind, text in (("E1", "code", code.strip()), ("E2", "description", description.strip())):
        if len(text) > MAX_RECORD:
            raise ValueError(f"Shorten the {kind} to 8,000 characters. Nothing was truncated.")
        if text:
            records.append(EvidenceRecord(id=eid, kind=kind, text=text, synthetic=synthetic))
    if passed is not None or total is not None:
        values = [f"{k}={v}" for k, v in (("passed", passed), ("total", total)) if v is not None]
        records.append(EvidenceRecord(id="E3", kind="test_report", text=", ".join(values),
                                      test_passed=passed, test_total=total, synthetic=synthetic))
    if not records:
        raise ValueError("Add Python code, a description or reported test counts.")
    if sum(len(record.text) for record in records) > MAX_TOTAL:
        raise ValueError("Shorten the evidence to 15,000 characters in total. Nothing was truncated.")
    return records


@dataclass(frozen=True)
class Observation:
    line: int
    start: int
    end: int
    text: str


def observe_code(code: str) -> dict[str, list]:
    """Index anchors by absolute character offset. AST columns count UTF-8 bytes."""
    if len(code) > MAX_RECORD:
        return {"syntax_error": ["Code exceeds the input limit."]}
    try:
        with warnings.catch_warnings():
            # Parser warnings can echo learner input to stderr.
            warnings.simplefilter("ignore")
            tree = ast.parse(code)
    except (SyntaxError, ValueError, RecursionError, OverflowError) as exc:
        line = getattr(exc, "lineno", None)
        where = f" on line {line}" if line else ""
        return {"syntax_error": [f"Python could not parse this code{where}. Check the syntax and indentation."]}

    lines = re.findall(r"[^\r\n]*(?:\r\n?|\n|$)", code)
    offsets = [0]
    for line in lines:
        offsets.append(offsets[-1] + len(line))

    def position(line: int, column: int) -> int:
        return offsets[line - 1] + len(lines[line - 1].encode()[:column].decode())

    found: dict[str, list] = {}
    for node in ast.walk(tree):
        if not isinstance(node, (ast.stmt, ast.expr)):
            continue
        start = position(node.lineno, node.col_offset)
        end = position(node.end_lineno, node.end_col_offset)
        key = None
        # Compound statements include the body in their span. Only the header
        # can support a claim about that statement.
        if isinstance(node, (ast.For, ast.AsyncFor, ast.While, ast.If, ast.FunctionDef,
                             ast.AsyncFunctionDef, ast.Try, getattr(ast, "TryStar", ast.Try))):
            if isinstance(node, (ast.For, ast.AsyncFor)):
                key = "for_loop"
                end = position(node.iter.end_lineno, node.iter.end_col_offset)
            elif isinstance(node, (ast.While, ast.If)):
                key = "while_loop" if isinstance(node, ast.While) else "if_condition"
                end = position(node.test.end_lineno, node.test.end_col_offset)
            elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                key = "function_definition"
                end = code.find("(", start, end) + 1
            elif node.handlers:
                key = "try_except"
                end = code.find(":", start, end) + 1
        elif isinstance(node, (ast.ListComp, ast.DictComp, ast.SetComp, ast.GeneratorExp)):
            key = "comprehension"
        elif isinstance(node, ast.Dict):
            key = "dictionary"
        elif isinstance(node, ast.Subscript):
            key = "indexing"
        elif (isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute)
              and node.func.attr in {"get", "keys", "values", "items", "setdefault", "update"}):
            key = "dictionary_operation"
        if key and end > start:
            found.setdefault(key, []).append(Observation(node.lineno, start, end, code[start:end]))
    return found

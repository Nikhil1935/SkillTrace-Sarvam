"""All three authorized records fit this one fixed local task."""

from .evidence import MAX_TOTAL
from .models import EvidenceRecord


def select_evidence(records: list[EvidenceRecord], task: str) -> list[EvidenceRecord]:
    if not task.strip() or not 1 <= len(records) <= 3:
        raise ValueError("Select one Python practice task with up to three records.")
    if len({r.id for r in records}) != len(records) or len({r.kind for r in records}) != len(records):
        raise ValueError("Each evidence source needs a unique ID and kind.")
    if sum(len(r.text) for r in records) > MAX_TOTAL:
        raise ValueError("Evidence exceeds 15,000 characters.")
    return list(records)

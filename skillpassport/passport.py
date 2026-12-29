"""Public projection. Raw evidence, model prose and review notes never enter it."""

from datetime import date
import json

from .models import LANGUAGES, ValidationResult

DISCLOSURE = "Evidence supplied by learner; not independently verified."


def build_passport(results: list[ValidationResult], approved_ids: set[str],
                   language: str) -> dict:
    if language not in LANGUAGES:
        raise ValueError("Choose a supported coaching language.")
    selected = [r for r in results if r.status == "supported" and r.claim_id in approved_ids]
    if not selected:
        return {}
    return {
        "title": "SkillTrace · SkillPassport AI",
        "date": date.today().isoformat(),
        "language": language,
        "synthetic": any(r.synthetic for r in selected),
        "claims": [{"claim_id": r.claim_id, "description": r.safe_text} for r in selected],
        "disclosure": DISCLOSURE,
    }


def as_json(card: dict) -> str:
    return json.dumps(card, ensure_ascii=False, indent=2) if card else ""


def as_markdown(card: dict) -> str:
    if not card:
        return ""
    label = " · Synthetic sample" if card["synthetic"] else ""
    lines = [f"# {card['title']}{label}", "", f"{card['date']} · Coaching in {card['language']}", ""]
    lines.extend(f"- **{c['claim_id']}** · {c['description']}" for c in card["claims"])
    return "\n".join([*lines, "", card["disclosure"], ""])

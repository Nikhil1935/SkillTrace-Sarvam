"""SkillTrace • a single-session Python practice passport."""

from base64 import b64encode
from collections import Counter
from html import escape
from pathlib import Path

from dotenv import load_dotenv
import streamlit as st

from skillpassport import demo
from skillpassport.evidence import normalize_evidence, observe_code, privacy_flags
from skillpassport.models import LANGUAGES, Analysis, CandidateClaim, ValidationResult
from skillpassport.passport import as_json, as_markdown, build_passport
from skillpassport.prompts import AnalysisError, build_messages, parse_analysis
from skillpassport.retrieval import select_evidence
from skillpassport.sarvam_client import SarvamError, call_sarvam, speak_coaching
from skillpassport.validator import validate_analysis, validate_claim

ROOT = Path(__file__).parent
ASSETS = ROOT / "skillpassport"
st.set_page_config(page_title="SkillTrace · SkillPassport AI", page_icon=":material/code:", layout="wide")
load_dotenv(ROOT / ".env")
state = st.session_state


def artwork(svg: str, kind: str) -> str:
    """Use local images because Streamlit filters inline SVG elements."""
    data = b64encode(svg.encode()).decode("ascii")
    return f'<img alt="" class="{kind}" src="data:image/svg+xml;base64,{data}">'


MARK = """<svg xmlns="http://www.w3.org/2000/svg" width="37" height="37" viewBox="0 0 40 40" fill="none" aria-hidden="true">
 <rect width="40" height="40" rx="12" fill="#087e72"/>
 <path d="M10 13.5 20 8l10 5.5L20 19z" fill="#fff"/>
 <path d="m10 20 10 5.5L30 20m-20 6.5L20 32l10-5.5" stroke="#9bf0d9" stroke-width="3.2" stroke-linejoin="round" stroke-linecap="round"/>
</svg>"""
LOGO = f"""
<div class="brand">{artwork(MARK, "brand-mark")}
SkillTrace <span class="product">SkillPassport AI</span><span class="edition">Sarvam Edition</span>
</div>"""
HERO = f"""
<div class="hero">
  <div class="hero-copy">
    <h1>Show what you can do.<br><span>Know what to learn next.</span></h1>
    <p>Turn Python practice into a skill passport and a personalized exercise.</p>
  </div>
  {artwork((ASSETS / "passport.svg").read_text(), "passport-art")}
</div>"""
ICONS = {
    "Practice evidence": "M7 7l-5 5 5 5m10-10 5 5-5 5M14 4l-4 16",
    "Claim review": "M4 4h16v16H4zM8 12l3 3 5-6",
    "Next exercise": "M12 2l2.6 7.4L22 12l-7.4 2.6L12 22l-2.6-7.4L2 12l7.4-2.6z",
    "Your skill passport": "M4 3h16v18H4zM8 16h8M15 10a3 3 0 1 1-6 0 3 3 0 0 1 6 0Z",
    "Guardrail demo": "M12 2l9 4v5q0 7-9 11-9-4-9-11V6zM8 12l3 3 5-6",
}


def heading(title: str):
    color = "#5151ac" if title == "Next exercise" else "#087e72"
    icon = f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24"
        stroke="{color}" fill="none" stroke-width="1.85" stroke-linecap="round"
        stroke-linejoin="round"><path d="{ICONS[title]}"/></svg>"""
    st.html(f'<div class="section"><i>{artwork(icon, "icon")}</i><h2>{title}</h2></div>',
            width="content")


def row(key=None):
    return st.container(horizontal=True, horizontal_alignment="distribute",
                        vertical_alignment="center", key=key)


def clear_review():
    for key in list(state):
        if key in {"analysis", "source", "elapsed", "error", "audio"}:
            del state[key]
        elif key == "speech_consent" or key.startswith(("approve_", "step_")):
            state[key] = False


def clear_all():
    state.clear()
    # Streamlit may reuse the existing browser widgets after clearing the
    # server session. Explicit values reset their visible contents as well.
    state.update(code="", description="", passed=None, total=None, language="English", consent=False)


def edit():
    clear_review()
    state.consent = False
    state.synthetic = False


def load_sample():
    edit()
    state.update(code=demo.CODE, description=demo.DESCRIPTION, passed=3, total=3,
                 synthetic=True, source="Sample")


def change_language():
    if not state.language:
        state.language = state.get("last_language", "English")
        return
    state.last_language = state.language
    sample = state.get("source") == "Sample"
    clear_review()
    if sample:
        state.source = "Sample"


def evidence_form():
    with st.container(key="workbench"):
        with row():
            heading("Practice evidence")
            st.button("Load synthetic sample", icon=":material/science:", key="sample", on_click=load_sample)
        if state.get("synthetic"):
            st.html('<div class="source"><span class="pill sample">Synthetic evidence</span>'
                    'Sample review below. Analyze sends this example to Sarvam for a live review.</div>'
                    if state.get("source") == "Sample" else
                    '<div class="source"><span class="pill sample">Synthetic evidence</span>Item counter example</div>')
        left, right = st.columns([1.18, 1], gap="medium")
        with left:
            code = st.text_area("Python code", key="code", height=268,
                                placeholder="# Paste your Python practice code here…", on_change=edit)
        with right:
            description = st.text_area("Attempt description", key="description", height=100,
                                       placeholder="What did you try, and where did you get stuck?", on_change=edit)
            with st.container(key="counts"):
                c1, c2 = st.columns(2)
                passed = c1.number_input("Tests passed", key="passed", value=None, min_value=0,
                                         step=1, placeholder="Optional", on_change=edit)
                total = c2.number_input("Total tests", key="total", value=None, min_value=0,
                                        step=1, placeholder="Optional", on_change=edit)
            language = st.segmented_control("Coaching language", LANGUAGES, default="English",
                                            key="language", width="stretch", on_change=change_language)

        records, flagged = [], []
        try:
            records = select_evidence(normalize_evidence(
                code, description, passed, total, synthetic=state.get("synthetic", False)
            ), "Python practice")
            flagged = privacy_flags(records)
        except ValueError as exc:
            if code.strip() or description.strip() or passed is not None or total is not None:
                st.warning(str(exc))
        if flagged:
            st.warning("Possible credential or personal data in " + ", ".join(flagged) +
                       ". Remove it before sending your evidence.")
        if code.strip() and records:
            errors = observe_code(code.strip()).get("syntax_error")
            if errors:
                st.warning(errors[0] + " Syntax claims will be held. You can still ask for coaching.")

        with row("send"):
            consent = st.checkbox("I agree to send this nonconfidential evidence to Sarvam.", key="consent",
                                  disabled=bool(flagged) or not records)
            submit = st.button("Retry analysis" if state.get("error") else "Analyze",
                               icon=":material/auto_awesome:", type="primary", key="submit",
                               disabled=not (consent and records and language) or bool(flagged))
    if submit and consent and records and language and not flagged:
        clear_review()
        with st.spinner("Asking Sarvam for candidates and checking the cited evidence…", show_time=True):
            try:
                raw, elapsed = call_sarvam(build_messages(records, language))
                state.elapsed = elapsed
                state.analysis = parse_analysis(raw)
                state.source = "Live Sarvam"
            except (SarvamError, AnalysisError) as exc:
                state.error = str(exc)
        # Redraw the input panel too, so sample hints and retry labels reflect
        # the new outcome. Only the button event above can start a request.
        st.rerun()
    return records, language


def claim_card(claim: CandidateClaim, result: ValidationResult):
    with st.container(border=True):
        st.html(f'<div class="claim-head"><span class="pill {result.status}">{result.status.title()}</span>'
                f'<small>{result.claim_id}</small><b>{escape(result.safe_text)}</b></div>'
                + (f'<div class="claim-copy">Candidate · {escape(claim.description)}</div>'
                   if result.status != "supported" else "")
                + "".join(f'<div class="explain">{escape(reason)}</div>' for reason in result.reasons))
        with st.expander("Inspect citations · " + ", ".join(ref.id for ref in claim.evidence)):
            for ref in claim.evidence:
                summary = next((s for s in result.evidence_summaries if s.startswith(ref.id + " · ")), None)
                st.caption(summary or f"{ref.id} · unconfirmed citation")
                st.code(ref.quote, language=None, wrap_lines=True)


def guardrail():
    with row("tools"):
        st.markdown(":material/lock: &nbsp; Session only · Code and tests are never run.", width="content")
        if st.button("Hide guardrail" if state.get("guard") else "Demonstrate guardrail",
                     icon=":material/shield:", type="tertiary", key="simulate"):
            state.guard = not state.get("guard")
            st.rerun()
    if state.get("guard"):
        with st.container(key="guardrail"):
            heading("Guardrail demo")
            st.caption("Simulated claim against the synthetic 3/3 report. This is a local demonstration, separate from Sarvam and your passport.")
            claim = demo.guardrail_claim()
            claim_card(claim, validate_claim(claim, demo.sample_records(), observe_code(demo.CODE)))
            with st.expander("Local benchmark · synthetic cases"):
                report = demo.run_benchmark(demo.benchmark_fixtures())
                st.write(f"{report['matched']} of {report['total']} expected validator outcomes matched.")
                st.table(report["cases"])


def coaching(analysis: Analysis, language: str):
    task = analysis.next_task
    with st.container(key="coaching"):
        heading("Next exercise")
        label = "Sample coaching" if state.source == "Sample" else "AI coaching"
        st.html(f'<div class="kicker">{label} · {language}</div>')
        for gap in analysis.gaps:
            st.html(f'<div class="explain">{escape(gap)}</div>')
        st.html(f'<div class="coaching-title">{escape(task.title)}</div>'
                f'<div class="coaching-text">{escape(task.instructions)}</div>')
        st.code(task.example, language=None, wrap_lines=True)
        st.html('<div class="kicker">Success checklist</div>')
        for i, criterion in enumerate(task.success_criteria):
            # Render model text separately from Markdown-capable widget labels.
            with st.container(horizontal=True, wrap=False, vertical_alignment="center", gap="small"):
                st.checkbox(f"Criterion {i + 1}", key=f"step_{i}", label_visibility="collapsed")
                st.html(f'<div class="coaching-text">{escape(criterion)}</div>')
        with st.expander("Listen with Bulbul · optional", icon=":material/volume_up:"):
            st.caption("This separate live request uses Sarvam credits, even for the sample. Review the exact text below.")
            text = task.title + "\n" + task.instructions
            st.code(text, language=None, wrap_lines=True)
            reviewed = st.checkbox("I reviewed this text and agree to send it to Sarvam for speech.",
                                   key="speech_consent")
            if "audio" in state:
                st.caption("AI-generated speech · Sarvam Bulbul")
                st.audio(state.audio, format="audio/wav")
            elif st.button("Generate audio", key="speak", disabled=not reviewed) and reviewed:
                try:
                    with st.spinner("Generating speech…"):
                        state.audio = speak_coaching(text, language)
                    st.rerun()
                except SarvamError as exc:
                    st.warning(str(exc))


def review(analysis: Analysis, results: list[ValidationResult]):
    with st.container(key="review"):
        with row():
            heading("Claim review")
            if state.source == "Sample":
                st.html('<div class="source"><span class="pill sample">Sample</span>Offline fixture</div>', width="content")
            else:
                st.html(f'<div class="source"><span class="pill live">Live Sarvam</span>{state.elapsed:,} ms</div>', width="content")
        counts = Counter(r.status for r in results)
        st.html('<div class="counts">' + "".join(
            f'<span class="pill {s}">{counts[s]} {s}</span>' for s in ("supported", "held", "invalid")
        ) + '</div>')
        st.caption("Supported means the cited evidence passed a narrow local check. Authorship and mastery remain unverified.")
        if not results:
            st.info("No candidate claims. Add a more specific code example to try again.")
        for claim, result in zip(analysis.claims, results):
            claim_card(claim, result)
        with st.expander("Raw candidate claims · unverified"):
            st.json([claim.model_dump() for claim in analysis.claims])


def passport(results: list[ValidationResult], language: str):
    with st.container(key="passport"):
        heading("Your skill passport")
        st.caption("Select supported claims to approve them for sharing. Code, quotes and coaching stay out of the card.")
        select, preview = st.columns(2, gap="medium")
        with select:
            approved = {r.claim_id for r in results if r.status == "supported"
                        and st.checkbox(f"{r.claim_id} · {r.safe_text}", key=f"approve_{r.claim_id}")}
        card = build_passport(results, approved, language)
        with preview, st.container(key="preview"):
            st.html('<div class="kicker">Public card preview</div>')
            if not card:
                st.caption("No public card yet. Approve at least one supported claim to enable downloads.")
                return
            st.markdown(as_markdown(card).replace("# SkillTrace", "#### SkillTrace", 1))
            with st.container(horizontal=True):
                st.download_button("JSON", as_json(card), "skilltrace.json", "application/json",
                                   icon=":material/download:", on_click="ignore")
                st.download_button("Markdown", as_markdown(card), "skilltrace.md", "text/markdown",
                                   icon=":material/download:", on_click="ignore")


def main():
    st.html(ASSETS / "style.css")
    with row("mast"):
        st.html(LOGO, width="content")
        st.button("Clear all", key="reset", icon=":material/restart_alt:", type="tertiary",
                  on_click=clear_all)
    st.html(HERO)
    records, language = evidence_form()
    if state.get("error"):
        timing = f" Response took {state.elapsed:,} ms." if "elapsed" in state else ""
        st.error("Error · " + state.error + timing)
    guardrail()
    if records and language and state.get("source"):
        analysis = demo.sample_analysis(language) if state.source == "Sample" else state.analysis
        results = validate_analysis(analysis, records)
        left, right = st.columns([1.18, 1], gap="medium")
        with left:
            review(analysis, results)
        with right:
            coaching(analysis, language)
        passport(results, language)
    st.html('<div class="footnote">AI-assisted learning tool · Not a formal credential or independent proof of identity or mastery.</div>')


if __name__ == "__main__":
    main()

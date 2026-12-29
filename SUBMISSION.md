# SkillTrace — SkillPassport AI, Sarvam Edition

**Track** · Resolution 04 — Learn a New Skill

**One-line pitch** · Turn a Python practice attempt into a shareable record of what the code shows and one exercise to try next.

## Project description

A student writes a function that counts repeated items. What can they show a mentor without sharing the solution? SkillTrace lets them share a specific observation, such as the presence of a for loop, while keeping the source private.

With the learner’s consent, Sarvam 105B proposes claims, cites exact excerpts and suggests one exercise in English, Hindi or Hinglish. Python checks the citations against the submitted records, matches syntax to the quoted code and compares any test counts with the learner’s report. The learner inspects those decisions and chooses which supported statements to export as Markdown or JSON.

In the synthetic demo, a deliberately altered claim turns three reported passes into thirty and cites a missing record. SkillTrace explains both failures. The next exercise asks the learner to handle tied counts and empty input. The app never executes learner code or certifies mastery.

## Implementation and evaluation

- Python, Streamlit, Sarvam Chat V2, optional Bulbul speech with separate consent, Pydantic and Python’s abstract syntax tree.
- The validator matched 11 of 11 hand-labeled synthetic cases. All 107 automated tests passed with network access blocked. These checks measure application behavior, not live model accuracy.
- In one live Sarvam 105B run on the synthetic example, four of five candidates passed. The code did define a function, but the proposed quote did not appear verbatim. SkillTrace blocked that claim until it could be supported by an exact citation.
- AI assistance disclosure — OpenAI Codex assisted with implementation, interface design, testing and documentation. The synthetic counter comes from the project brief.

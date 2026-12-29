# SkillTrace — SkillPassport AI, Sarvam Edition

**Show what you can do. Know what to learn next.**

A course list rarely shows which Python constructs a learner has tried or what to practice next. SkillTrace takes one self-authored attempt, checks narrow claims against the learner’s evidence and lets the learner choose what to share. A generic model summary could easily turn a loop into a claim of expertise. Here, only a local check can make a statement eligible for the card.

[Watch the two-minute Hinglish demo](https://raw.githubusercontent.com/Nikhil1935/SkillTrace-Sarvam/main/SkillTrace-Hinglish-Demo-v2.mp4) · [Project summary](SUBMISSION.md)

The walkthrough shows live Sarvam 105B analysis, a simulated citation failure, Bulbul tutor playback at 1:20 and a shareable Skill Card at 1:30.

## Run locally

Use Python 3.10 or newer. The project runs on the loopback interface. From the project directory, use the following commands.

```sh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
streamlit run app.py
```

Open [SkillTrace locally](http://127.0.0.1:8501). **Load synthetic sample** works immediately without a key or network. The offline review is labeled **Sample**. The sample uses fixed candidates and the real validator.

For live analysis, use the project’s existing `.env` or create it once with `(umask 077 && cp -n .env.example .env)` on macOS. In a private editor, paste the key after `SARVAM_API_KEY=`, keep the model line below and save. Edit only `.env`. An environment variable takes precedence. Restart Streamlit after changing an existing key.

```dotenv
SARVAM_API_KEY=
SARVAM_MODEL=sarvam-105b
```

Keep the key out of code, Git, chat, screenshots and demo recordings. Check your allowed credits before using **Analyze**. A live request can consume credits, including on retries. There is no automated purchase or provider fallback.

## Try a review

1. Choose **Hinglish**, then **Load synthetic sample**. Inspect the code, attempt and learner-reported 3/3. Change language to see the corresponding sample exercise.
2. For a live review, check the evidence, give consent and click **Analyze**. Only a successful, parsed response shows **Live Sarvam** and measured elapsed milliseconds. A missing key, bad response or network problem shows **Error** with a retry. Reload the sample explicitly to return to offline mode.
3. Compare the raw candidate panel with **Claim review**. Expand a citation to see the private excerpt and location. The suggested exercise and success checklist are separate from the factual checks.
4. Click **Demonstrate guardrail** to validate an intentionally manipulated claim on separate synthetic evidence. It cites E99 and reports 30 passed against 3. Expand the local benchmark to inspect each expected and observed status.
5. Approve individual supported claims, check the public preview, then download JSON or Markdown. Neither format includes exact excerpts. **Clear all** resets the session. See [DEMO.md](DEMO.md) for the two-minute walkthrough and [SUBMISSION.md](SUBMISSION.md) for the project description.

### Optional read-aloud

Open **Listen with Bulbul** in the exercise. Review the displayed title and instructions, grant separate permission and click **Generate audio**. This is a live, credit-consuming action even on a sample. The app uses the [Bulbul conversion endpoint](https://docs.sarvam.ai/api-reference/text-to-speech/convert) with a stock v3 voice. It requests English for English and Hindi for Hindi or Hinglish. Roman-script pronunciation may vary. It decodes base64 WAV audio in session memory and never includes it in the public card. Audio failures leave the written review usable.

## How it works

```text
Python + description + reported counts
  → normalize E1/E2/E3 → bounded local selection → privacy check and consent
  → Sarvam Chat V2 → strict JSON and typed candidates
  → exact citation + Python AST + numeric comparisons
  → learner review → allowlisted JSON and Markdown
                    ↘ private coaching and one exercise
```

**Why Sarvam matters.** Sarvam chooses which constructs are worth explaining, points to evidence, suggests gaps and designs a focused exercise around the learner's attempt. It receives an untrusted JSON payload with a separate system instruction. Coaching is requested in English, Hindi in Devanagari, or Roman-script Hinglish. Validated public statements use a fixed English vocabulary in all three modes. Model quality and language fidelity can vary.

- `app.py` manages session state, consent, errors, review and downloads. The theme and original passport illustration are in `skillpassport/style.css` and `skillpassport/passport.svg`.
- `models.py`, `evidence.py` and `retrieval.py` define typed records, stable source IDs and local selection. Up to three records fit a single task. The limits are 8,000 characters per record and 15,000 combined. Over-limit input is rejected without truncation. Counts are optional nonnegative integers. Supplied code is only parsed.
- `prompts.py` and `sarvam_client.py` call the official SDK's `chat.completions_v2` using a strict JSON Schema. The default model is `sarvam-105b`. There is a 35-second SDK timeout per attempt and at most one retry on transient network or service errors. The clock includes client setup and any retry. Strict parsing rejects malformed output, unknown fields, duplicate JSON keys and more than five candidates.
- `validator.py` checks each well-formed candidate independently. A quote must exactly match its source and cover the AST anchor for the cited construct. Reports require matching structured fields. Duplicate claim IDs invalidate both candidates, and repeated supported skills from the same source are held.
- `passport.py` exports only approved supported IDs and canonical descriptions, date, language, sample flag, title and disclosure. It never receives private quotes. No approval means no public card.
- `demo.py` contains the original synthetic example, translated sample coaching, simulated manipulation and benchmark. The counter is the prompt's example with Python indentation restored. No real coursework, assessment material or other teams’ assets are used. This project was built with AI coding assistance.

| Status | Interpretation |
| --- | --- |
| Supported | The exact cited syntax or reported counts match the narrow catalog claim. |
| Held | Evidence is insufficient, the wording exceeds the catalog, syntax cannot be parsed, or the skill is a duplicate. |
| Invalid | A citation, identifier or numeric check failed. |

The syntax catalog covers for and while loops, if conditions, function definitions, comprehensions, dictionary literals, dictionary-style method calls, subscripts and try/except. A method name cannot establish the receiver's type. A syntax error still permits coaching. Claims of recursion, mastery, performance, authorship, security or correctness are outside these checks. Conservative matching can hold accurate paraphrases.

## Evaluation

```sh
source .venv/bin/activate
python -m pytest -q
python -m skillpassport.demo
```

On 29 Dec 2026, **107 tests passed, 0 failed** on both Python 3.15.2 with Streamlit 1.69.0 and Python 3.10.22 with Streamlit 1.65.0. Tests exercise the actual SDK with a mocked HTTP transport for Chat and Bulbul, invalid responses, transient failures, privacy gates, all three language settings, Streamlit reruns and export filtering. Network connections and local key loading are disabled in the suite. Browser checks covered the synthetic workflow, narrow-screen layout, Hindi and Hinglish coaching, guardrail, approval, both download events and reset.

The deterministic benchmark matched **11 of 11** hand-labeled cases on the synthetic counter. Four were supported, three held and four invalid. These cases test the validator only. They do not measure live model accuracy, learning outcomes or production latency. The initial live chat response failed strict parsing. After switching to structured output, a live Sarvam 105B smoke test through Streamlit with the synthetic counter and Hinglish selected returned five candidates in **1,309 ms**. Four passed. The validator rejected the function-definition candidate for a non-exact E1 quote. Approving one claim enabled both download formats. An earlier recording used a separate run. After strengthening the Hinglish prompt, the live response took **1,642 ms**, supported four claims and suggested an exercise on ties and empty input in Roman-script Hinglish. These timings are individual observations. The linked demo uses a further live run and includes Sarvam Bulbul narration and actual in-app tutor playback. Automated player tests use mocks.

## Privacy and limitations

- Use only your own nonconfidential practice. The app flags common credential, contact and identifier patterns before sending. Detection is heuristic. Review everything yourself.
- The app keeps evidence and results in Streamlit session memory. No database, GitHub retrieval or code runner is involved. Editing evidence clears consent, results and approvals. Changing languages clears a live review, so the next call requires another click.
- Analyze transmits all selected records to Sarvam. Provider processing is governed by [Sarvam's terms](https://www.sarvam.ai/terms-of-service). Clearing a session cannot recall transmitted data or downloaded files.
- Test counts are supplied by the learner. No checks establish who wrote the code or whether it runs. Coaching may contain mistakes. This is an AI-assisted learning aid, with no credential, confidence score or identity verification.
- For any future hosted demo, keep the secret in a server-side environment, restrict access, add rate limits and spending controls, require HTTPS and avoid request-body logs. Keep the local bind address unless deliberately configuring a protected host. No deployment is included.

## Event and references

The [official event page](https://www.sarvam.ai/year-end-hackathon) lists **Resolution 04 · Learn a New Skill** and awards 0–10 points for originality, including novel approaches to existing ideas. The [event FAQ](https://www.sarvam.ai/year-end-hackathon/faq) gives the cutoff as midnight IST between 29 and 30 December 2026. The leaderboard update is separate from the final submission.

The public event page, FAQ and [registration listing](https://luma.com/b6qvpfh5) did not establish an explicit AI coding-assistance policy. Before publishing or submitting, check the organizers’ Discord rules and final announcement for originality, AI tool use and disclosure requirements. Retain an accurate description of the assistance used. No private accounts were accessed.

Implementation references include the [Sarvam quickstart](https://docs.sarvam.ai/api/getting-started/quickstart), [Chat V2 reference](https://docs.sarvam.ai/api-reference/chat/chat-completions-v2), [JSON mode guide](https://docs.sarvam.ai/api/token-factory/chat-completions), [SDK options](https://docs.sarvam.ai/api/getting-started/sdks) and [error guidance](https://docs.sarvam.ai/api/getting-started/errors-troubleshooting).

**Future evaluation** should compare raw live candidates and validated claims on diverse independently labeled attempts, record observed latency and ask learners to assess exercise clarity in each language.

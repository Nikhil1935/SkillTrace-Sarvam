# SkillTrace · Two-minute demo

Run `python -m pytest -q` and `python -m skillpassport.demo` in the activated environment before recording. Keep their summaries ready and close the key editor. Start on the empty Streamlit screen. Use only the synthetic example. Allow for real API wait time by trimming silence in the recording.

| Time | Show | Say |
| --- | --- | --- |
| 0:00–0:13 | Home screen | “If I show you a Python course certificate, can you tell what I’ve practiced or what I should try next? SkillTrace starts with a piece of work.” |
| 0:13–0:28 | Choose Hinglish and click **Load synthetic sample**. Point to the function and counts. | “This synthetic attempt counts how often each item appears. The learner reports three passes out of three. SkillTrace never executes the code. The review you see right now is the offline sample.” |
| 0:28–0:44 | **Live route only.** Consent and click **Analyze** once. Wait for **Live Sarvam**. | “With permission, Sarvam 105B reads the attempt, proposes claims with exact quotations and designs one exercise in Hinglish.” Point out the measured time only after success. |
| 0:44–1:01 | Open **Raw candidate claims**, then expand a supported citation. | “Here’s the proposed claim and here’s the excerpt. Python checks both the source ID and the syntax at that location. Even an exact quote can’t prove the student has mastered Python.” |
| 1:01–1:17 | Click **Demonstrate guardrail**. Point to E99 and the count mismatch. | “I made this false claim deliberately. It cites a record that doesn’t exist and turns three passes into thirty. Both problems show up here, and this claim stays out of the passport.” |
| 1:17–1:33 | Select one supported claim. Show the preview and download Markdown. | “I decide what to share. Only this statement goes onto my card, together with a disclosure that the evidence comes from the learner. My code and the private quotes stay out.” |
| 1:33–1:48 | Show **Next exercise**. Read one criterion exactly as displayed. | “Now I have something concrete to try in my preferred language. I can use the checklist to decide whether my next attempt covers the tricky case.” |
| 1:48–2:00 | Show the benchmark and pytest summaries. | “The validator matched all eleven hand-labeled cases. All 107 automated tests passed with the network blocked. Those results measure the app’s checks, not a learner’s ability.” |

**If the live run shows an invalid quote**, point out the difference between a plausible claim and a correct citation. In one live test, the function existed but its quoted excerpt did not match. Only describe the results visible in your own recording.

**Offline recording.** Replace the live segment with “This is a prepared example of the response format. The validator is running locally. I’ll show how it checks the loop on line three.” Expand the loop citation. For the exercise, read “Tie ho toh dono items original order mein milein.” Skip live timing and audio. If a live call fails or yields no eligible claims, explicitly reload and identify the sample before continuing.

[Official Sarvam quickstart](https://docs.sarvam.ai/api/getting-started/quickstart) · [Hackathon FAQ](https://www.sarvam.ai/year-end-hackathon/faq) · [Track and scoring](https://www.sarvam.ai/year-end-hackathon)

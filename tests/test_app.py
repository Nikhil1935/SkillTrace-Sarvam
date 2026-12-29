"""Streamlit reruns, approval boundaries and error recovery, with no live calls."""

import json
from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

from skillpassport import demo, sarvam_client


@pytest.fixture
def app():
    page = AppTest.from_file(str(Path(__file__).parents[1] / "app.py"), default_timeout=10).run()
    assert not page.exception
    return page


def html(page):
    assert not page.exception
    return " ".join(x.value for x in page.get("html"))


def load(page):
    page.button(key="sample").click().run()
    assert "Offline fixture" in html(page)
    return page


def consent(page):
    page.checkbox(key="consent").check().run()
    assert not page.button(key="submit").disabled


def test_sample_approvals_guardrail_and_reset(app):
    assert app.button(key="submit").disabled
    load(app)
    assert app.text_area(key="code").value == demo.CODE
    assert "4 supported" in html(app) and not app.get("download_button")
    assert all(not box.value for box in app.checkbox)
    app.checkbox(key="approve_C2").check().run()
    assert len(app.get("download_button")) == 2
    assert "Synthetic sample" in app.markdown[-1].value and "C1" not in app.markdown[-1].value
    app.button(key="simulate").click().run()
    assert "E99 does not exist" in html(app) and "30 differs from 3" in html(app)
    assert "C5" not in app.markdown[-1].value
    app.button(key="reset").click().run()
    assert not app.exception and not app.get("download_button")
    assert not any(field.value for field in app.text_area)
    assert all(field.value is None for field in app.number_input)
    assert len(app.checkbox) == 1 and not app.checkbox[0].value
    assert "E99" not in html(app) and "Offline fixture" not in html(app)


@pytest.mark.parametrize("language,word", [("English", "Find the most"), ("Hindi", "वस्तुएँ"),
                                          ("Hinglish", "dhoondo")])
def test_offline_language(app, language, word):
    load(app)
    app.get("segmented_control")[0].select(language).run()
    assert word in html(app) and "Live Sarvam" not in html(app)


def test_edit_clears_consent_and_selection(app):
    load(app)
    consent(app)
    app.checkbox(key="approve_C4").check().run()
    app.number_input(key="passed").set_value(4).run()
    assert app.warning and app.button(key="submit").disabled
    assert not app.checkbox[0].value and not app.get("download_button")
    assert "Offline fixture" not in html(app)
    load(app)
    assert not app.checkbox(key="approve_C4").value


def test_privacy_block_and_syntax_warning(app):
    app.text_area(key="description").input("contact@example.org").run()
    assert app.button(key="submit").disabled and app.checkbox(key="consent").disabled
    assert "personal data" in app.warning[0].value
    app.text_area(key="description").input("").run()
    app.text_area(key="code").input("def foo(").run()
    assert "syntax" in app.warning[0].value and not app.exception


def test_absent_key_no_silent_fallback(app):
    load(app)
    consent(app)
    app.button(key="submit").click().run()
    assert "SARVAM_API_KEY" in app.error[0].value
    assert "Offline fixture" not in html(app) and "Live Sarvam" not in html(app)
    assert app.button(key="submit").label == "Retry analysis"
    assert not app.get("download_button")


def test_mocked_response_retry_and_reruns(app, monkeypatch):
    calls = []

    def fake_call(messages):
        calls.append(messages)
        if len(calls) == 1:
            return "bad JSON", 20
        data = demo.sample_analysis().model_dump()
        data["gaps"] = ["<img src='https://example.invalid'>"]
        data["claims"].append(demo.guardrail_claim().model_dump())
        return json.dumps(data), 123

    monkeypatch.setattr(sarvam_client, "call_sarvam", fake_call)
    load(app)
    consent(app)
    assert not calls
    app.button(key="submit").click().run()
    assert "malformed" in app.error[0].value and len(calls) == 1
    app.button(key="submit").click().run()
    assert len(calls) == 2 and not app.error
    assert "Live Sarvam" in html(app) and "123 ms" in html(app)
    assert app.button(key="submit").label == "Analyze" and "Sample review below" not in html(app)
    assert "1 invalid" in html(app) and "&lt;img" in html(app)
    assert not app.get("download_button")
    app.checkbox(key="approve_C1").check().run()
    app.checkbox(key="step_0").check().run()
    assert len(calls) == 2 and len(app.get("download_button")) == 2
    app.get("segmented_control")[0].select("Hindi").run()
    assert "Live Sarvam" not in html(app) and not app.get("download_button")
    assert len(calls) == 2


def test_speech_requires_separate_consent_and_preserves_review_on_failure(app, monkeypatch):
    calls = []

    def fail_speech(text, language):
        calls.append(text)
        raise sarvam_client.SarvamError("Audio unavailable")

    monkeypatch.setattr(sarvam_client, "speak_coaching", fail_speech)
    load(app)
    consent(app)
    app.checkbox(key="approve_C1").check().run()
    assert app.button(key="speak").disabled and not calls
    app.checkbox(key="speech_consent").check().run()
    app.button(key="speak").click().run()
    task = demo.sample_analysis().next_task
    assert calls == [task.title + "\n" + task.instructions]
    assert "Audio unavailable" in app.warning[-1].value
    assert "4 supported" in html(app) and len(app.get("download_button")) == 2
    app.get("segmented_control")[0].select("Hindi").run()
    assert not app.checkbox(key="speech_consent").value and len(calls) == 1


def test_speech_playback_survives_reruns_until_evidence_changes(app, monkeypatch):
    calls = []

    def fake_audio(text, language):
        calls.append(language)
        return bytes(256)

    monkeypatch.setattr(sarvam_client, "speak_coaching", fake_audio)
    load(app)
    app.checkbox(key="speech_consent").check().run()
    app.button(key="speak").click().run()
    assert not app.exception and len(app.get("audio")) == 1
    app.checkbox(key="step_1").check().run()
    assert calls == ["English"] and len(app.get("audio")) == 1
    app.text_area(key="code").input("a = 0").run()
    assert "audio" not in app.session_state and not app.get("audio")

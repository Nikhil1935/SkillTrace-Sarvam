"""Explicit live boundary. No sample fallback and no provider error bodies in UI."""

from base64 import b64decode
import os
from collections import deque
from pathlib import Path
from threading import Lock
from time import perf_counter, sleep

import httpx
from sarvamai import SarvamAI

from .evidence import PRIVATE
from .prompts import response_format

TIMEOUT = 35.0
ERRORS = {
    401: "Check SARVAM_API_KEY and restart the app. Authentication failed (401).",
    403: "Check SARVAM_API_KEY and model access. Sarvam denied the request (403).",
    402: "Insufficient Sarvam credits (402). Check your available balance before retrying.",
    429: "Sarvam rate limit reached (429). Wait a minute and retry.",
    400: "Sarvam rejected this request (400). Check the configured model and shorten the input.",
    404: "Check SARVAM_MODEL. The requested Sarvam model was not found (404).",
}


class SarvamError(RuntimeError):
    pass


_requests = deque()
_lock = Lock()


def _reserve_request():
    """Bound public demo traffic across sessions per server process."""
    if (Path(__file__).resolve().parents[1] / ".env").is_file():
        return
    with _lock:
        now = perf_counter()
        while _requests and now - _requests[0] >= 86400:
            _requests.popleft()
        if len(_requests) >= 60 or (len(_requests) >= 6 and now - _requests[-6] < 60):
            raise SarvamError("Public demo request limit reached. Try later or load the synthetic sample.")
        _requests.append(now)


def _client() -> SarvamAI:
    if not os.environ.get("SARVAM_API_KEY", "").strip():
        raise SarvamError("Set SARVAM_API_KEY in your local .env file, then retry. No evidence was sent.")
    try:
        return SarvamAI(api_subscription_key=os.environ["SARVAM_API_KEY"], timeout=TIMEOUT)
    except Exception:
        raise SarvamError("Could not start the Sarvam client. Check the SDK and key configuration.") from None


def call_sarvam(messages: list[dict]) -> tuple[str, int]:
    start = perf_counter()
    client = _client()
    for attempt in range(2):
        _reserve_request()
        try:
            response = client.chat.completions_v2(
                model=os.getenv("SARVAM_MODEL", "").strip() or "sarvam-105b",
                messages=messages,
                response_format=response_format(),
                reasoning_effort=None,
                max_tokens=2500,
                request_options={"timeout_in_seconds": TIMEOUT, "max_retries": 0},
            )
            content = response.choices[0].message.content
        except Exception as error:
            # SDK HTTP errors carry status_code. Never surface the body, URL,
            # headers, or exception text, which could echo private input.
            status = getattr(error, "status_code", None)
            network = isinstance(error, (httpx.TransportError, ConnectionError, TimeoutError))
            transient = network or status in (429, 500, 502, 503, 504)
            if transient and attempt == 0:
                sleep(1.0)
                continue
            if network:
                message = "Could not reach Sarvam. Check the connection and retry."
            elif transient:
                message = ERRORS.get(status, "Sarvam is temporarily unavailable. Retry in a moment.")
            else:
                message = ERRORS.get(status, "Could not read the Sarvam response. Check your setup and retry.")
            raise SarvamError(message) from None
        if not isinstance(content, str) or not content.strip():
            raise SarvamError("Sarvam returned an empty response. Retry with a shorter example.")
        return content, round((perf_counter() - start) * 1000)


def speak_coaching(text: str, language: str) -> bytes:
    """Read only the reviewed title and instructions in a stock Bulbul voice."""
    if not text.strip() or len(text) > 2500 or PRIVATE.search(text):
        raise SarvamError("Check the coaching text for private details and length before generating audio.")
    client = _client()
    _reserve_request()
    try:
        response = client.text_to_speech.convert(
            text=text,
            language_code="en-IN" if language == "English" else "hi-IN",
            model="bulbul:v3",
            speaker="shubh",
            output_audio_codec="wav",
            request_options={"timeout_in_seconds": TIMEOUT, "max_retries": 0},
        )
        audio = b64decode(response.audios[0], validate=True)
        if audio[:4] != b"RIFF" or audio[8:12] != b"WAVE" or len(audio) <= 44:
            raise ValueError
        return audio
    except Exception as error:
        message = ERRORS.get(getattr(error, "status_code", None),
                             "Bulbul audio is unavailable. Retry or use the written exercise.")
        raise SarvamError(message) from None

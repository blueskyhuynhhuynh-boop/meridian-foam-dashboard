"""Chat for the advisor page: its settings, the access-code gate and one Claude API call per question.

Code computes, and the model is told only to explain. The system prompt is the page's persona file plus its evidence
document (bonus.advisor, or bonus.dana on Ask Dana), and the page checks every reply with bonus.advisor.unsupported_numbers.
If the service rejects the call (HTTP 400), it is sent once more without the fallback settings.
"""
import hmac
import json
import os
from pathlib import Path
import threading

from bonus.advisor import NO_SECRETS, SECRET

ROOT = Path(__file__).resolve().parents[1]
PERSONA = ROOT/"bonus/advisor_persona.md"                        # the Ask Dana page passes bonus/dana_persona.md instead
NAMES = {"key": "ANTHROPIC_API_KEY", "code": "ADVISOR_ACCESS_CODE", "model": "ADVISOR_MODEL"}
MODEL = "claude-opus-5-5"
QUESTION_CAP = 12                                                # questions one browser session may send
QUESTION_LIMIT = 500                                             # characters in one question, as on the command line
TIMEOUT = 180.0                                                  # seconds one attempt may take
RETRIES = 1                                                      # times the SDK repeats a call that got no answer
WRONG_LIMIT = 5                                                  # wrong access codes before the code box locks for the session
DAILY_CAP = 50                                                   # questions the whole app may send in one UTC day
DAILY = {"day": None, "count": 0, "lock": threading.Lock()}      # shared by every session of this process


def settings(secrets=None):
    """The three chat settings as text, read like mysql_store.config: Streamlit secrets, then environment, then .env."""
    from dotenv import dotenv_values
    local = dotenv_values(ROOT/".env", interpolate=False) if (ROOT/".env").is_file() else {}
    return {short: str((secrets or {}).get(name) or os.getenv(name) or local.get(name) or "").strip()
            for short, name in NAMES.items()}


def configured(chat):
    """Chat can be offered only when both an API key and an access code are set."""
    return bool(chat["key"] and chat["code"])


def unlocked(chat, entered):
    """True only when chat is configured and the visitor typed the access code. The comparison is constant-time."""
    return configured(chat) and hmac.compare_digest(str(entered or "").strip().encode(), chat["code"].encode())


def take_slot(counter, today):
    """Count one question against the app-wide daily cap. True if it may be sent.

    Every visitor's questions count, so a leaked access code cannot spend more than DAILY_CAP answers a day.
    The count lives in memory: a restart of the app starts it again, and the key's spending limit stays the hard stop.
    """
    with counter["lock"]:
        if counter["day"] != today:
            counter["day"], counter["count"] = today, 0
        if counter["count"] >= DAILY_CAP:
            return False
        counter["count"] += 1
        return True


def system_prompt(evidence, persona=PERSONA):
    """The persona, then the evidence as JSON. Sorted keys and no clock, so one evidence document gives one text."""
    rules = Path(persona).read_text(encoding="utf-8").strip()
    return rules + "\n\n## Evidence document\n\n" + json.dumps(evidence, sort_keys=True, separators=(",", ":"))


def request(system, turns, question, model=MODEL, fallback=True):
    """The exact keyword arguments of the API call a question makes. `turns` are earlier (question, answer) pairs.

    Pure: it reads nothing, and the same inputs always give the same request. It sends no tools, so the
    model cannot act or loop, and no thinking, sampling or tool-choice setting and no assistant prefill,
    which this model rejects. With fallback=False the two fallback settings are left out: that is the
    plain call ask() makes once when the service rejects the first one.
    """
    messages = []
    for asked, answered in turns:
        messages += [{"role": "user", "content": asked}, {"role": "assistant", "content": answered}]
    arguments = {
        "model": model,
        "max_tokens": 16000,
        "betas": ["server-side-fallback-2026-07-01"],
        "fallbacks": "default",                                  # if declined, another model answers in the same call
        "output_config": {"effort": "medium"},
        "cache_control": {"type": "ephemeral"},                  # a follow-up question reuses the part already sent
        "system": system,
        "messages": messages + [{"role": "user", "content": question}],
    }
    if not fallback:                                             # the plain call: the same request without the two settings
        del arguments["betas"], arguments["fallbacks"]
    return arguments


def read(response):
    """The reply text of one response, or a plain message when the model declined or ran out of room."""
    if response.stop_reason == "refusal":                        # checked before the content is read
        return None, "The advisor declined to answer that question. Ask about the price moves on this page."
    if response.stop_reason == "max_tokens":
        return None, "The answer was cut off before it finished. Ask a narrower question."
    text = "".join(block.text for block in response.content if block.type == "text").strip()
    return (text, None) if text else (None, "The advisor returned no text. Ask again.")


def ask(chat, entered, evidence, turns, question, persona=PERSONA):
    """Answer one question with one Claude API call. Returns (answer, None) or (None, a short plain message).

    If the service rejects that call with HTTP 400, for example because the account does not have the fallback
    beta, this code sends it exactly once more as a plain call without the fallback settings. A rejected call
    gives no answer. Apart from that this code never repeats a call. The SDK repeats one at most RETRIES times,
    and only when the service is busy, fails, cannot be reached or does not answer in time. A message never
    contains the key, the access code, a header or the text of an exception.
    """
    if not unlocked(chat, entered):
        return None, "Chat is off until the access code is entered."
    question = str(question).strip()
    if not 0 < len(question) <= QUESTION_LIMIT:
        return None, f"Ask one question of at most {QUESTION_LIMIT} characters."
    if SECRET.search(question):                                  # refused before any call: a question is sent and shown
        return None, NO_SECRETS
    try:
        import anthropic                                         # the official SDK, imported only when first needed
    except ImportError:
        return None, "Chat needs the anthropic package. Install requirements.txt and start the app again."
    try:
        client = anthropic.Anthropic(api_key=chat["key"], timeout=TIMEOUT, max_retries=RETRIES)
        parts = system_prompt(evidence, persona), turns, question, chat["model"] or MODEL
        try:
            return read(client.beta.messages.create(**request(*parts)))
        except anthropic.BadRequestError:                        # HTTP 400: rejected, so no answer was written
            return read(client.messages.create(**request(*parts, fallback=False)))
    except anthropic.AuthenticationError:                        # most specific first
        return None, "The API key was not accepted. Ask the app owner to check it."
    except anthropic.RateLimitError:
        return None, "The advisor is busy or has reached its spending limit. Wait a minute and ask again."
    except anthropic.APIStatusError as error:                    # any other refused request: only its code is shown
        advice = "Try again later." if error.status_code >= 500 else "Ask the app owner to look into it."
        return None, f"The advisor service returned an error (code {error.status_code}). {advice}"
    except anthropic.APITimeoutError:                            # a kind of connection error, so it comes first
        return None, "The advisor took too long to answer. Ask a narrower question or try again."
    except anthropic.APIConnectionError:
        return None, "The advisor service could not be reached. Check the connection and ask again."
    except Exception:                                            # anything else: say so plainly, show nothing raw
        return None, "The advisor could not answer because of an unexpected error. Try again later."

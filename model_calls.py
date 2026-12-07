"""A model call that failed on the way: one rule, used by the agent team and by the worksheet.

A call is made once more, and only once, when its reply never came (the connection dropped or timed out, or the
provider answered with a server error) or when the provider is limiting the key (HTTP 429). A reply that came,
however bad, is never asked again, and neither is a refusal such as a bad key or an empty credit balance.

Until 2026-11-22 the team and the worksheet each had a copy of this rule and the copies disagreed. Neither
tried a rate limit again. The team's copy read only `status_code`, so it missed Google's errors, which carry
`code`: a "model is overloaded" answer ended a run. And a call that stalled had no time limit at all on an
Anthropic or a Google model, so a run could hang for good. This file imports no provider's SDK: it reads
names and status numbers.
"""
from __future__ import annotations

import os
import threading
from typing import Any, Callable, MutableMapping

# What the agent framework (CrewAI) would send to its own servers, switched off for every run. The names and the
# values are CrewAI's, read in its code (version 1.15.34: crewai/execution.py, crewai_core/telemetry.py,
# crewai/events/utils/console_formatter.py). tests/test_model_calls.py fails if an upgrade renames one.
FRAMEWORK_SETTINGS = {
    "CREWAI_TRACING_ENABLED": "false",        # no record of the run's prompts and replies, and no question about uploading one
    "CREWAI_DISABLE_TELEMETRY": "true",       # no usage report
    "CREWAI_DISABLE_VERSION_CHECK": "true",   # no request for the newest version's number
}


def framework_sends_nothing(environment: MutableMapping[str, str] = os.environ) -> None:
    """Set the framework's three switches to "send nothing", whatever they were.

    Until 2026-11-25 the desk set none. CrewAI records a run it takes for a machine's first, and at its end asks
    "Share this execution trace with CrewAI? [y/N] (20s timeout)". The desk gives each run a new framework folder,
    so every run was a first one, and the question came twice in each. A "y" would have uploaded the roles'
    prompts and replies, which hold the members' personas, the filings' text and the LSEG price. The values are
    forced, not defaults: a member's own CREWAI_TRACING_ENABLED=true must not send a desk run anywhere."""
    environment.update(FRAMEWORK_SETTINGS)


framework_sends_nothing()   # on import: the agent team and the worksheet both load this file before a model call

CONNECTION_ERRORS = {"APIConnectionError", "APITimeoutError", "ConnectError", "ConnectTimeout", "ReadError", "ReadTimeout",
                     "WriteError", "WriteTimeout", "PoolTimeout", "Timeout", "RemoteProtocolError", "ProtocolError",
                     "ChunkedEncodingError", "ConnectionError", "InternalServerError", "ServiceUnavailableError",
                     "OverloadedError", "ServerError"}
RATE_LIMIT_ERRORS = {"RateLimitError"}
SERVER_STATUS = (408, 500, 502, 503, 504, 529)
RATE_LIMIT_STATUS = 429
RETRY_WAIT_SECONDS = 30        # before a call whose reply never came is made once more
RATE_LIMIT_WAIT_SECONDS = 60   # before a call the provider limited is made once more
REQUEST_TIME_LIMIT_SECONDS = 600   # one HTTP request to the provider, where its client takes a limit
CALL_TIME_LIMIT_SECONDS = 1200     # one whole role call (a role reads its files in several requests)


def status_of(error: BaseException) -> int | None:
    """The HTTP status an error carries. Anthropic and OpenAI name it status_code, Google names it code, and
    requests keeps it on the response."""
    for value in (getattr(error, "status_code", None), getattr(error, "code", None),
                  getattr(getattr(error, "response", None), "status_code", None)):
        if isinstance(value, int) and not isinstance(value, bool):
            return value
    return None


class TimeLimitPassed(TimeoutError):
    """A call the desk itself gave up on (within_time_limit). It is not made again: the call it gave up on is
    still running, and a second one would run beside it."""


# A provider that refuses for lack of credit says so in words. One of them sends that refusal as HTTP 429, the
# status of a rate limit; waiting a minute does not fill an account.
NO_CREDIT = ("insufficient_quota", "exceeded your current quota", "credit balance", "billing")


def no_credit(error: BaseException) -> bool:
    said = " ".join(str(part) for part in (error, getattr(error, "code", ""), getattr(error, "body", ""), getattr(error, "message", ""))).lower()
    return any(words in said for words in NO_CREDIT)


def retry_reason(error: BaseException | None) -> str | None:
    """"rate limit" or "dropped" when the same call may be made once more, read through the whole chain of
    causes; None when the call must not be repeated."""
    seen: set[int] = set()
    reason = None
    while error is not None and id(error) not in seen:
        seen.add(id(error))
        status, name = status_of(error), type(error).__name__
        if isinstance(error, TimeLimitPassed) or no_credit(error):
            return None
        if status == RATE_LIMIT_STATUS or name in RATE_LIMIT_ERRORS:
            return "rate limit"
        if isinstance(error, (ConnectionError, TimeoutError)) or name in CONNECTION_ERRORS or status in SERVER_STATUS:
            reason = "dropped"
        error = error.__cause__ or error.__context__
    return reason


def dropped_connection(error: BaseException | None) -> bool:
    """True when a model call failed on the way and may be made once more."""
    return retry_reason(error) is not None


def within_time_limit(call: Callable[[], Any], seconds: float, what: str) -> Any:
    """call(), or TimeLimitPassed when it has not returned in time.

    The call runs in a helper thread, because the Google client takes no time limit and a stalled request never
    returns. The thread is a daemon: a call that never returns cannot keep the program alive, and its late
    answer is thrown away. The error stops the run (retry_reason): until 2026-11-22 it was a plain TimeoutError,
    which the retry rule read as a dropped connection, so the role was called again beside the call still running.
    """
    box: dict[str, Any] = {}

    def work() -> None:
        try:
            box["value"] = call()
        except BaseException as error:  # handed to the caller's thread below
            box["error"] = error

    thread = threading.Thread(target=work, daemon=True)
    thread.start()
    thread.join(seconds)
    if thread.is_alive():
        raise TimeLimitPassed(f"{what}: the model did not answer in {int(seconds // 60)} minutes")
    if "error" in box:
        raise box["error"]
    return box["value"]


# The online preflight, check_pipeline.py --online, asks the model provider for one token before the talk or a live
# run. Added 2026-11-30 (audit finding L7-11): until then a key with no credit was found by a run's first role call.
ONE_TOKEN_PROMPT = "Reply with the word ok."


def reply_limit(model: str, tokens: int, base_url: str = "") -> dict[str, int]:
    """The setting that limits the length of a reply, under the name the model's provider takes.

    OpenAI's chat models take max_completion_tokens, and its newer ones refuse max_tokens (HTTP 400). Until
    2026-12-06 the worksheet's model call and the preflight's sent max_tokens to every provider: a member's run on
    an OpenAI key finished the team's verified report and then stopped in the worksheet, with no final report
    (the member's note of 2026-12-01 in manual.md). CrewAI 1.15 sends an OpenAI model the name it is given, and
    renames nothing. Every other provider's client takes max_tokens, and so does a server of your own that
    LLM_BASE_URL names: most of those know no other name."""
    if model.strip().lower().startswith("openai/") and not base_url:
        return {"max_completion_tokens": tokens}
    return {"max_tokens": tokens}


def one_token_call(model: str, api_key: str, base_url: str = "", seconds: float = 60) -> str:
    """One request for at most one output token, through the agent team's model client as Runtime builds it
    (CrewAI's LLM, with LLM_BASE_URL when it is set). An answer means the provider took the key and the model and
    the account has credit; a refusal raises the provider's error. It costs a fraction of a cent. The framework is
    imported here, not at the top, so that loading this file still loads no provider's SDK."""
    from crewai import LLM
    arguments: dict[str, Any] = {"model": model, "api_key": api_key, "timeout": seconds, **reply_limit(model, 1, base_url)}
    if base_url:
        arguments.update({"base_url": base_url, "custom_openai": True})
    client = LLM(**arguments)
    return str(within_time_limit(lambda: client.call([{"role": "user", "content": ONE_TOKEN_PROMPT}]), seconds, "The model check"))

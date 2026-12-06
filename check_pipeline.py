"""The desk's setup check. It never prints a credential or an identity value.

python check_pipeline.py            The local check: Python, the packages, the desk's files and the .env settings.
                                    It asks no one. The page runs it before each run.
python check_pipeline.py --online   The preflight before the talk or a live run. It also asks SEC EDGAR for one file
                                    with SEC_USER_AGENT, the model provider for at most one output token with API_KEY
                                    and MODEL (a fraction of a cent), and LSEG for a session, for about 20 seconds,
                                    unless .env names a closes file. One line for each check, then "ready" or "not
                                    ready". It writes nothing.

Until 2026-11-30 there was no preflight: the local check passed while the model key had no credit, and a run found
out at its first role call (audit findings L7-11, L7-14).

desk.py runs the same check of the three required settings (settings_problems) as its first step, so a run with a
wrong key or model stops before it asks SEC EDGAR or a model for anything.
"""
import argparse
from importlib.metadata import PackageNotFoundError, version
import os
import re
from pathlib import Path
import subprocess
import sys
import tempfile
from unittest.mock import patch

from api_keys import KEY_PREFIXES

ROOT = Path(__file__).resolve().parent
SEC_TEST_URL = "https://www.sec.gov/files/company_tickers.json"  # the file a run asks for first: ticker to CIK
SEC_SECONDS = 20
MODEL_SECONDS = 60
LSEG_SECONDS = 20  # an LSEG session gets about 20 seconds; its worker never waits for a login
REQUIRED = ("SEC_USER_AGENT", "API_KEY", "MODEL")
# The start of a model's name, and the start of a key of that provider.
PROVIDERS = {"anthropic/": KEY_PREFIXES["anthropic"], "gemini/": KEY_PREFIXES["google"], "openai/": KEY_PREFIXES["openai"]}
# The examples that README.md and .env.example print, as whole phrases. A setting that still holds one was never
# filled in. The first form of this list (2026-11-22) held short words, "fill" and "paste", and looked for them
# anywhere in a value: a member named Fillmore or Pasternak was told to write a name and email, on every run.
EXAMPLE_WORDS = ("your name", "your.email", "your model key")
MODEL_PLACEHOLDER = "model_id"
# Windows PowerShell 5.1 writes a file made with ">" as UTF-16. The base desk's reader accepts it and python-dotenv
# does not: until 2026-11-22 the group desk stopped on it with a codec error that named neither .env nor the cure.
NOT_UTF8 = (".env is not saved as UTF-8. Open it in a text editor and save it with the encoding UTF-8 "
            "(Windows PowerShell writes UTF-16 when a file is made with >).")


def read_settings(root: Path = ROOT) -> dict:
    """The desk's settings as a run reads them: the environment's value when it is not empty, or else the one in .env."""
    from dotenv import dotenv_values
    try:
        saved = dotenv_values(root / ".env")
    except UnicodeDecodeError:
        raise ValueError(NOT_UTF8) from None
    return {**{name: value for name, value in saved.items() if value is not None},
            **{name: value for name, value in os.environ.items() if value.strip()}}


def settings_problems(settings: dict) -> list[str]:
    """What is wrong with the three required settings: one line for each, saying what to write in .env.

    Until 2026-11-22 the check passed anything that was not blank: the README's own example lines, an Anthropic key
    with an OpenAI model, a model with no provider. The run then found out at its first model call, after the
    data steps. The lines name the setting and never print its value.
    """
    def value(name: str) -> str:
        return (settings.get(name) or "").strip()

    def example(text: str) -> bool:
        return any(word in text.lower() for word in EXAMPLE_WORDS)

    problems = []
    agent, key, model = value("SEC_USER_AGENT"), value("API_KEY"), value("MODEL")
    words = agent.split()
    email = [word for word in words if re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+", word.strip("<>(),;"))]
    if not email or len(words) < 2 or example(agent):
        problems.append("SEC_USER_AGENT in .env must hold your own name and email: SEC EDGAR asks every program for them.")
    own_server = bool(value("LLM_BASE_URL"))  # a server of your own: its model names and keys follow no provider's form
    prefix = next((start for start in PROVIDERS if model.startswith(start)), None)
    # A real key holds no space, and is more than the letters every key of its provider starts with.
    no_key = not key or example(key) or any(char.isspace() for char in key) or (not own_server and any(key in prefixes for prefixes in PROVIDERS.values()))
    if no_key:
        problems.append("API_KEY in .env is empty, only the start of a key, or still the example. Paste your model key.")
    if not model:
        problems.append("MODEL in .env is empty. Write the model with its provider: anthropic/MODEL_ID, gemini/MODEL_ID or openai/MODEL_ID.")
    elif own_server:
        pass
    elif prefix is None:
        problems.append("MODEL in .env must start with its provider: anthropic/, gemini/ or openai/, then a model ID your account can use.")
    elif model[len(prefix):].strip().lower() in ("", MODEL_PLACEHOLDER):
        problems.append("MODEL in .env names a provider and no model: after " + prefix + " write a model ID your account can use.")
    elif not no_key and (not key.startswith(PROVIDERS[prefix]) or (prefix == "openai/" and key.startswith("sk-ant-"))):
        problems.append(f"API_KEY and MODEL in .env are of two providers: MODEL starts with {prefix}, and that provider's keys start with {' or '.join(PROVIDERS[prefix])}.")
    return problems


def local_checks():
    """The check the page runs: it asks no one."""
    problems = 0
    def report(ok, text):
        nonlocal problems
        print(("ok    " if ok else "FIX   ") + text)
        problems += not ok
    report((3, 10) <= sys.version_info[:2] < (3, 14), "Use the group's Python 3.13 .venv-desk environment.")
    for name in ("crewai", "python-dotenv", "beautifulsoup4", "markdown", "pdfplumber"):
        try:
            installed = version(name)
            report(name != "crewai" or installed == "1.15.34", name + " " + installed)
        except PackageNotFoundError:
            report(False, "Install requirements-pipeline.txt: missing " + name)
    for relative in ("desk.py", "hooks/worksheet_numbers.py", "hooks/worksheet_format.py",
                     "skills/us-spinoff-seeker/scripts/seeker.py", "skills/spinoff-worksheet/scripts/worksheet.py",
                     "spinoff_factors.json", "spinoff-rules.md", "persona-why-cheap.md"):
        report((ROOT / relative).is_file(), "Local component: " + relative)
    config = {}
    try:
        from dotenv import dotenv_values
        try:
            settings = read_settings()
        except ValueError as error:
            report(False, str(error))
            return 1
        config = dotenv_values(ROOT / ".env")
        found = settings_problems(settings)
        for line in found:
            report(False, line)
        if not found:
            report(True, "SEC_USER_AGENT, API_KEY and MODEL are set, and the key and the model are of one provider.")
        for name in REQUIRED:
            if os.environ.get(name) and os.environ[name].strip() != (config.get(name) or "").strip():
                print(f"note  {name} comes from this terminal's environment, not from .env: a run uses the environment's value.")
        print("note  This check asks no one: whether the key is valid, has credit and can use the model is found by the run's first model call.")
    except ImportError:
        report(False, "Install python-dotenv to check this repository's .env.")
    from check_lseg import check as check_reader
    reader = check_reader(config)
    print(('ok    ' if reader['ok'] else 'note  ') + 'Optional LSEG: ' + reader['message'])
    return int(problems > 0)


def python_check() -> tuple[str, str]:
    """The same rule as the local check: the group's Python, 3.10 to 3.13."""
    major, minor = sys.version_info[:2]
    if (3, 10) <= (major, minor) < (3, 14):
        return "ok", f"Python {major}.{minor}."
    return "FIX", f"Python {major}.{minor}: use the group's Python 3.13 .venv-desk environment."


def sec_check(agent: str) -> tuple[str, str]:
    """One request to SEC EDGAR, with the User-Agent a run sends. The line never holds the User-Agent."""
    import requests
    try:
        answer = requests.get(SEC_TEST_URL, headers={"User-Agent": agent}, timeout=SEC_SECONDS, stream=True)
        answer.close()  # the status is the answer; the file itself is not read
    except requests.RequestException as error:
        return "FIX", f"SEC EDGAR did not answer ({type(error).__name__}): check this computer's network."
    if answer.status_code == 200:
        return "ok", "SEC EDGAR answers with SEC_USER_AGENT."
    if answer.status_code == 403:
        return "FIX", "SEC EDGAR refused SEC_USER_AGENT (HTTP 403): write your own name and email in it, in .env."
    return "FIX", f"SEC EDGAR answered HTTP {answer.status_code}: wait a minute and run this check again."


def model_refusal(error: BaseException) -> str:
    """What a failed model check means, in plain words, from the status and the words the error and its causes carry.
    The provider's own message is never printed: some providers repeat part of the key in it."""
    import model_calls
    chain: list[BaseException] = []
    while error is not None and error not in chain:
        chain.append(error)
        error = error.__cause__ or error.__context__
    first = chain[0]
    status = next((model_calls.status_of(cause) for cause in chain if model_calls.status_of(cause)), None)
    if isinstance(first, ImportError):
        return "The agent framework is not installed: install requirements-pipeline.txt in .venv-desk."
    if any(model_calls.no_credit(cause) for cause in chain):
        return "The model key has no credit: add credit to the account that API_KEY belongs to, or use a funded key and its MODEL."
    if isinstance(first, model_calls.TimeLimitPassed):
        return f"The model provider did not answer in {MODEL_SECONDS} seconds: run this check again."
    if status in (401, 403):
        return f"The model provider refused API_KEY (HTTP {status}): paste a valid key."
    if status == 404:
        return "The model provider does not know MODEL, or API_KEY cannot use it (HTTP 404)."
    if status == 429:
        return "The model provider is limiting API_KEY (HTTP 429): wait a minute and run this check again."
    if model_calls.retry_reason(first) == "dropped":
        return f"The model provider did not answer ({type(first).__name__}): check the network, then run this check again."
    return f"The model call failed ({type(first).__name__}" + (f", HTTP {status}" if status else "") + ")."


def model_check(settings: dict) -> tuple[str, str]:
    """One request for at most one output token with API_KEY and MODEL, through the agent team's own client
    (model_calls.one_token_call). It costs a fraction of a cent. The line never holds the key or the reply."""
    import model_calls
    try:
        # What the framework stores goes to a temporary folder that is deleted, as a run's goes to its own folder.
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as scratch, \
                patch.dict(os.environ, {"CREWAI_STORAGE_DIR": scratch}):
            model_calls.one_token_call((settings.get("MODEL") or "").strip(), (settings.get("API_KEY") or "").strip(),
                                       (settings.get("LLM_BASE_URL") or "").strip(), MODEL_SECONDS)
    except Exception as error:
        # An empty answer is still an answer: a model that spends its one token thinking returns no text.
        if type(error).__name__ != "EmptyLLMResponseError":
            return "FIX", model_refusal(error)
    return "ok", "The model key is accepted and has credit: MODEL answered a one-token request."


def lseg_check(settings: dict) -> tuple[str, str]:
    """The closes for the price: the file that LSEG_CLOSES_FILE names, which the desk then reads instead of LSEG, or
    else an LSEG session opened and closed within about 20 seconds, with no price asked. Without either, a run still
    finishes, with its closes "not available": no P/E, and the view "not computed". So this line is a note, not a FIX."""
    named = (settings.get("LSEG_CLOSES_FILE") or "").strip()
    if named:
        path = Path(named).expanduser()
        if (path if path.is_absolute() else ROOT / path).is_file():
            return "ok", "Closes come from the file that LSEG_CLOSES_FILE names; LSEG is not asked."
        return "note", "LSEG_CLOSES_FILE names a file that is not there: closes will be 'not available'."
    import check_lseg
    # check_lseg gives its worker 45 seconds; the preflight gives it LSEG_SECONDS.
    result = check_lseg.check(settings, session=True,
                              runner=lambda command, **options: subprocess.run(command, **{**options, "timeout": LSEG_SECONDS}))
    if result["ok"]:
        return "ok", "LSEG answers: a Workspace session opened and closed, and no price was asked."
    why = f"It did not answer in {LSEG_SECONDS} seconds." if result.get("stage") == "timeout" else result["message"]
    return "note", f"LSEG not reachable: closes will be 'not available'. {why}"


def online() -> int:
    """The preflight: one line for each check, then "ready" or "not ready". A request whose setting is wrong is not
    made. It writes nothing."""
    checks = [python_check()]
    try:
        settings = read_settings()
    except ValueError as error:
        settings, checks = None, checks + [("FIX", str(error))]
    except ImportError:
        settings, checks = None, checks + [("FIX", "Install python-dotenv to read this repository's .env.")]
    if settings is not None:
        problems = settings_problems(settings)
        checks += [("FIX", line) for line in problems] or [
            ("ok", "SEC_USER_AGENT, API_KEY and MODEL are set, and the key and the model are of one provider.")]
        if any(line.startswith("SEC_USER_AGENT") for line in problems):
            checks.append(("FIX", "SEC EDGAR was not asked: fix SEC_USER_AGENT first."))
        else:
            checks.append(sec_check(settings["SEC_USER_AGENT"].strip()))
        if any(line.startswith(("API_KEY", "MODEL")) for line in problems):
            checks.append(("FIX", "The model provider was not asked: fix API_KEY and MODEL first."))
        else:
            checks.append(model_check(settings))
        checks.append(lseg_check(settings))
    for state, text in checks:
        print(f"{state:<6}{text}")
    ready = all(state != "FIX" for state, _ in checks)
    print("ready: the desk can run live now." if ready else
          "not ready: fix each FIX line above, then run python check_pipeline.py --online again.")
    return 0 if ready else 1


def main(argv=None):
    parser = argparse.ArgumentParser(description="The desk's setup check. Without --online it asks no one.")
    parser.add_argument("--online", action="store_true",
                        help="the preflight before the talk or a live run: also ask SEC EDGAR once with SEC_USER_AGENT, "
                             "the model provider for at most one output token with API_KEY and MODEL (it costs a "
                             "fraction of a cent), and LSEG for about 20 seconds (it never waits for a login) unless "
                             "LSEG_CLOSES_FILE names a file. It prints names, never values, and writes nothing.")
    args = parser.parse_args([] if argv is None else argv)
    return online() if args.online else local_checks()


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))

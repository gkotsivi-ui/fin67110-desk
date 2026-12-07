"""The setting that limits a reply's length goes under the name the model's provider takes: model_calls.reply_limit

OpenAI's chat models take max_completion_tokens, and its newer ones refuse max_tokens with HTTP 400. Until 2026-12-06
the worksheet's model call and the preflight's sent max_tokens to every provider. A member's run on an OpenAI key
finished the team's verified report and then stopped in the worksheet, so it had no final report (the member's note
of 2026-12-01 in manual.md). Every other provider's client takes max_tokens, and so does a server of your own that
LLM_BASE_URL names. Here the model client is a stand-in, or CrewAI's own client built and never called: nothing
leaves this computer. The model names are made up, and the key is built from pieces, so this file holds no string
shaped like a key.
Run from the repository folder: python -m unittest discover -s tests
"""
from __future__ import annotations

import sys
import types
import unittest
from unittest.mock import patch

import model_calls

KEY = "sk-" + "a1B2c3D4" * 5
OWN_SERVER = "http://127.0.0.1:9"


class ReplyLimit(unittest.TestCase):
    """The name of the limit, by the model's provider."""

    def test_an_openai_model_takes_max_completion_tokens(self) -> None:
        self.assertEqual(model_calls.reply_limit("openai/a-made-up-model", 4096), {"max_completion_tokens": 4096})

    def test_every_other_provider_takes_max_tokens(self) -> None:
        for model in ("anthropic/a-made-up-model", "gemini/a-made-up-model", "a-made-up-model"):
            with self.subTest(model=model):
                self.assertEqual(model_calls.reply_limit(model, 4096), {"max_tokens": 4096})

    def test_a_server_of_your_own_takes_max_tokens_whatever_the_model_is_called(self) -> None:
        for model in ("openai/a-made-up-model", "a-made-up-model"):
            with self.subTest(model=model):
                self.assertEqual(model_calls.reply_limit(model, 9, OWN_SERVER), {"max_tokens": 9})

    def test_the_provider_is_read_whatever_its_case_and_the_spaces_around_it(self) -> None:
        for model in ("OpenAI/a-made-up-model", "  openai/a-made-up-model ", "OPENAI/A-MADE-UP-MODEL"):
            with self.subTest(model=model):
                self.assertEqual(model_calls.reply_limit(model, 7), {"max_completion_tokens": 7})

    def test_a_model_that_only_holds_the_word_is_not_an_openai_model(self) -> None:
        # The provider is the start of MODEL, as the settings check reads it, not a word somewhere in the name.
        for model in ("gemini/openai-like", "anthropic/an-openai/style", "notopenai/a-model"):
            with self.subTest(model=model):
                self.assertEqual(model_calls.reply_limit(model, 5), {"max_tokens": 5})

    def test_one_name_is_sent_and_never_both(self) -> None:
        for model, base in (("openai/a", ""), ("anthropic/a", ""), ("gemini/a", ""), ("openai/a", OWN_SERVER)):
            with self.subTest(model=model, base=base):
                limit = model_calls.reply_limit(model, 123, base)
                self.assertEqual(len(limit), 1)
                self.assertEqual(list(limit.values()), [123])


class OneTokenRequest(unittest.TestCase):
    """The preflight's request for at most one output token, as the client is built for each provider."""

    def built(self, model: str, base_url: str = "") -> dict:
        made: list[dict] = []

        class LLM:
            def __init__(self, **arguments):
                made.append(arguments)

            def call(self, messages):
                return "ok"
        with patch.dict(sys.modules, {"crewai": types.SimpleNamespace(LLM=LLM)}):
            self.assertEqual(model_calls.one_token_call(model, KEY, base_url), "ok")
        return made[0]

    def test_an_openai_model_is_asked_for_one_completion_token(self) -> None:
        self.assertEqual(self.built("openai/a-made-up-model"),
                         {"model": "openai/a-made-up-model", "api_key": KEY, "timeout": 60, "max_completion_tokens": 1})

    def test_the_other_providers_are_asked_as_before(self) -> None:
        for model in ("anthropic/a-made-up-model", "gemini/a-made-up-model"):
            with self.subTest(model=model):
                self.assertEqual(self.built(model), {"model": model, "api_key": KEY, "timeout": 60, "max_tokens": 1})

    def test_a_server_of_your_own_is_asked_as_before(self) -> None:
        self.assertEqual(self.built("openai/a-made-up-model", OWN_SERVER),
                         {"model": "openai/a-made-up-model", "api_key": KEY, "timeout": 60, "max_tokens": 1,
                          "base_url": OWN_SERVER, "custom_openai": True})


class TheRequestCrewAIBuilds(unittest.TestCase):
    """The installed CrewAI's own client for an OpenAI model, built here and never called: the limit in the body of
    the request it would send. CrewAI renames nothing, so the name the desk gives is the name OpenAI gets."""

    # CrewAI builds its OpenAI client only for a model whose name begins as OpenAI's own names do.
    MODEL = "openai/gpt-a-made-up-model"

    def limit_sent(self, limit: dict) -> dict:
        from crewai import LLM
        client = LLM(model=self.MODEL, api_key=KEY, timeout=60, **limit)
        prepare = getattr(client, "_prepare_completion_params", None)
        if prepare is None:
            self.skipTest("This CrewAI builds the body of its request in another place")
        return {name: value for name, value in prepare([{"role": "user", "content": "x"}]).items() if "token" in name}

    def test_the_desks_limit_reaches_openai_as_max_completion_tokens(self) -> None:
        self.assertEqual(self.limit_sent(model_calls.reply_limit(self.MODEL, 4096)), {"max_completion_tokens": 4096})

    def test_the_name_sent_until_2026_12_06_reached_openai_as_it_was_given(self) -> None:
        # Why the fix is the desk's to make: CrewAI passes max_tokens on, and OpenAI's newer chat models refuse it.
        self.assertEqual(self.limit_sent({"max_tokens": 4096}), {"max_tokens": 4096})


if __name__ == "__main__":
    unittest.main()

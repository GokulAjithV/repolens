"""GeminiLLM with a stub in place of the SDK client: offline, no API key."""

from types import SimpleNamespace

import httpx2
import pytest
from google.genai import errors, types

from app.clients.gemini import GeminiLLM
from app.core.errors import LLMError

pytestmark = pytest.mark.anyio

MAIN, BACKUP = "main-model", "backup-model"


def reply(text: str | None, input_tokens: int = 120, output_tokens: int = 30):
    return types.GenerateContentResponse(
        candidates=[types.Candidate(content=types.Content(parts=[types.Part(text=text)]))],
        usage_metadata=types.GenerateContentResponseUsageMetadata(
            prompt_token_count=input_tokens, candidates_token_count=output_tokens
        ),
    )


def api_error(code: int, status: str) -> errors.APIError:
    error_class = errors.ClientError if code < 500 else errors.ServerError
    return error_class(code, {"error": {"message": status.lower(), "status": status}})


class StubModels:
    """Stands in for `client.aio.models`. `outcomes` maps model name -> reply or exception."""

    def __init__(self, outcomes: dict) -> None:
        self.outcomes = outcomes
        self.calls: list[dict] = []

    async def generate_content(self, *, model, contents, config):
        self.calls.append({"model": model, "contents": contents, "config": config})
        outcome = self.outcomes[model]
        if isinstance(outcome, Exception):
            raise outcome
        return outcome


def make_llm(models: StubModels) -> GeminiLLM:
    client = SimpleNamespace(aio=SimpleNamespace(models=models))
    return GeminiLLM(client=client, model=MAIN, backup_model=BACKUP, temperature=0.2)


async def test_sends_system_prompt_and_temperature_and_returns_text_and_tokens() -> None:
    models = StubModels({MAIN: reply("The score is updated in [1].", 120, 30)})

    result = await make_llm(models).generate(system="Answer from context.", prompt="Q?")

    [call] = models.calls
    assert call["model"] == MAIN
    assert call["contents"] == "Q?"
    assert call["config"].system_instruction == "Answer from context."
    assert call["config"].temperature == 0.2
    assert (result.text, result.input_tokens, result.output_tokens, result.model) == (
        "The score is updated in [1].", 120, 30, MAIN
    )


@pytest.mark.parametrize(
    "main_error",
    [
        api_error(429, "RESOURCE_EXHAUSTED"),  # quota
        api_error(503, "UNAVAILABLE"),  # "high demand" (seen on the real model)
        api_error(504, "DEADLINE_EXCEEDED"),  # too slow (seen on the real model)
        httpx2.ReadTimeout("timed out"),  # our own timeout; the SDK uses httpx2
    ],
)
async def test_busy_or_slow_main_model_falls_back_to_backup(main_error: Exception) -> None:
    models = StubModels({MAIN: main_error, BACKUP: reply("From backup.")})

    result = await make_llm(models).generate(system="s", prompt="p")

    assert [call["model"] for call in models.calls] == [MAIN, BACKUP]
    assert (result.text, result.model) == ("From backup.", BACKUP)


async def test_backup_failing_too_raises_llm_error() -> None:
    models = StubModels({MAIN: api_error(429, "RESOURCE_EXHAUSTED"),
                         BACKUP: api_error(503, "UNAVAILABLE")})

    with pytest.raises(LLMError, match="503"):
        await make_llm(models).generate(system="s", prompt="p")


async def test_bad_request_does_not_try_the_backup() -> None:
    # A 400 is our fault (bad prompt or config): the backup would fail the same way.
    models = StubModels({MAIN: api_error(400, "INVALID_ARGUMENT"), BACKUP: reply("unused")})

    with pytest.raises(LLMError, match="400"):
        await make_llm(models).generate(system="s", prompt="p")

    assert [call["model"] for call in models.calls] == [MAIN]


async def test_empty_answer_raises_llm_error() -> None:
    # e.g. the reply was blocked by a safety filter: no text at all.
    models = StubModels({MAIN: reply(None)})

    with pytest.raises(LLMError):
        await make_llm(models).generate(system="s", prompt="p")


async def test_missing_usage_counts_as_zero_tokens() -> None:
    response = types.GenerateContentResponse(
        candidates=[types.Candidate(content=types.Content(parts=[types.Part(text="ok")]))]
    )

    result = await make_llm(StubModels({MAIN: response})).generate(system="s", prompt="p")

    assert (result.input_tokens, result.output_tokens) == (0, 0)

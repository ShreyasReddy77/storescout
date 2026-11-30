"""Tests for the AI gateway seam: cache, retry and log. A fake provider stands in
for Gemini and Groq, so these tests never touch the network or spend quota."""

import sqlite3
from contextlib import closing
from pathlib import Path

import pytest

from storescout.llm import EmptyReply, Gateway, Messages, ProviderReply, RateLimited

MODEL = "gemini-3.5-flash-lite"
HELLO = [{"role": "user", "content": "Say hello"}]


class FakeProvider:
    """Answers every request with a fixed reply and counts how often it was called."""

    def __init__(self) -> None:
        self.calls = 0

    def __call__(
        self, model: str, messages: Messages, temperature: float, max_tokens: int | None
    ) -> ProviderReply:
        self.calls += 1
        return ProviderReply(text="Hello!", input_tokens=12, output_tokens=3)


def no_wait(seconds: float) -> None:
    pass


def test_two_identical_requests_make_one_provider_call_and_one_cache_hit(tmp_path: Path) -> None:
    provider = FakeProvider()
    gateway = Gateway(db_path=tmp_path / "test.db", provider=provider, sleep=no_wait)

    first = gateway.complete(MODEL, HELLO)
    second = gateway.complete(MODEL, HELLO)

    assert provider.calls == 1
    assert first.text == second.text == "Hello!"
    assert first.cached is False
    assert second.cached is True


class RateLimitedOnce(FakeProvider):
    """Says "too many requests" the first time, then answers normally."""

    def __call__(
        self, model: str, messages: Messages, temperature: float, max_tokens: int | None
    ) -> ProviderReply:
        self.calls += 1
        if self.calls == 1:
            raise RateLimited("429 Too Many Requests")
        return ProviderReply(text="Hello!", input_tokens=12, output_tokens=3)


def test_a_rate_limit_then_success_gives_one_answer_after_a_retry(tmp_path: Path) -> None:
    provider = RateLimitedOnce()
    waits: list[float] = []
    gateway = Gateway(db_path=tmp_path / "test.db", provider=provider, sleep=waits.append)

    result = gateway.complete(MODEL, HELLO)

    assert result.text == "Hello!"
    assert provider.calls == 2
    assert waits == [2.0]


def test_every_call_writes_a_log_row_with_model_tokens_latency_cost_and_cache_status(
    tmp_path: Path,
) -> None:
    gateway = Gateway(db_path=tmp_path / "test.db", provider=FakeProvider(), sleep=no_wait)

    gateway.complete(MODEL, HELLO)
    gateway.complete(MODEL, HELLO)

    fresh, cached = gateway.call_log()
    assert (fresh.model, fresh.input_tokens, fresh.output_tokens) == (MODEL, 12, 3)
    assert (cached.model, cached.input_tokens, cached.output_tokens) == (MODEL, 12, 3)
    assert fresh.cached is False and cached.cached is True
    assert fresh.latency_ms >= 0 and cached.latency_ms >= 0
    assert fresh.cost_usd == 0.0 and cached.cost_usd == 0.0  # both models are on free tiers
    assert fresh.error is None


class AlwaysRateLimited(FakeProvider):
    def __call__(
        self, model: str, messages: Messages, temperature: float, max_tokens: int | None
    ) -> ProviderReply:
        self.calls += 1
        raise RateLimited("429 Too Many Requests")


def test_a_call_that_never_succeeds_still_writes_a_log_row(tmp_path: Path) -> None:
    waits: list[float] = []
    gateway = Gateway(db_path=tmp_path / "test.db", provider=AlwaysRateLimited(), sleep=waits.append)

    with pytest.raises(RateLimited):
        gateway.complete(MODEL, HELLO)

    assert waits == [2.0, 4.0, 8.0, 16.0]
    (row,) = gateway.call_log()
    assert row.attempts == 5
    assert row.error is not None and "429" in row.error


class EchoModelProvider(FakeProvider):
    """Answers with the model's name, so we can tell whose answer came back."""

    def __call__(
        self, model: str, messages: Messages, temperature: float, max_tokens: int | None
    ) -> ProviderReply:
        self.calls += 1
        return ProviderReply(text=f"Hello from {model}", input_tokens=12, output_tokens=3)


def test_the_same_question_to_two_models_is_never_answered_from_the_other_models_cache(
    tmp_path: Path,
) -> None:
    provider = EchoModelProvider()
    gateway = Gateway(db_path=tmp_path / "test.db", provider=provider, sleep=no_wait)

    small = gateway.complete("gemini-3.5-flash-lite", HELLO)
    large = gateway.complete("openai/gpt-oss-120b", HELLO)

    assert provider.calls == 2
    assert small.text == "Hello from gemini-3.5-flash-lite"
    assert large.text == "Hello from openai/gpt-oss-120b"


class AnswerInReasoning:
    """Like Groq's gpt-oss-120b on the reader prompt: empty answer, the JSON at the end of its
    reasoning text."""

    def __init__(self, reasoning: str) -> None:
        self.calls = 0
        self.reasoning = reasoning

    def __call__(
        self, model: str, messages: Messages, temperature: float, max_tokens: int | None
    ) -> ProviderReply:
        self.calls += 1
        return ProviderReply(text="", reasoning=self.reasoning, input_tokens=12, output_tokens=3)


def test_an_empty_answer_with_json_at_the_end_of_the_reasoning_uses_that_json(tmp_path: Path) -> None:
    reasoning = 'Need the FAQ page. Let\'s open.{"action": "open", "url": "https://shop.com/faq"}'
    gateway = Gateway(db_path=tmp_path / "test.db", provider=AnswerInReasoning(reasoning), sleep=no_wait)

    first = gateway.complete("openai/gpt-oss-120b", HELLO)
    second = gateway.complete("openai/gpt-oss-120b", HELLO)

    assert first.text == second.text == '{"action": "open", "url": "https://shop.com/faq"}'
    assert second.cached is True
    assert first.from_reasoning is True and second.from_reasoning is True  # The cache remembers.
    fresh, cached = gateway.call_log()
    assert fresh.from_reasoning is True and fresh.error is None
    assert cached.from_reasoning is True and cached.cached is True


def test_nested_json_at_the_end_of_the_reasoning_is_taken_whole(tmp_path: Path) -> None:
    reasoning = 'Use {"kind"} maybe. Done.{"action": "finish", "signals": [{"kind": "sells"}]}'
    gateway = Gateway(db_path=tmp_path / "test.db", provider=AnswerInReasoning(reasoning), sleep=no_wait)

    result = gateway.complete("openai/gpt-oss-120b", HELLO)

    assert result.text == '{"action": "finish", "signals": [{"kind": "sells"}]}'


def test_an_empty_answer_without_json_at_the_end_of_the_reasoning_is_still_an_empty_reply(
    tmp_path: Path,
) -> None:
    reasoning = 'Maybe {"action": "open"} is right, but let me think more about it'
    gateway = Gateway(db_path=tmp_path / "test.db", provider=AnswerInReasoning(reasoning), sleep=no_wait)

    with pytest.raises(EmptyReply):
        gateway.complete("openai/gpt-oss-120b", HELLO)


def test_reasoning_that_ends_in_a_code_fence_is_not_rescued(tmp_path: Path) -> None:
    # Safe on purpose: only a bare JSON object at the very end counts as the answer.
    reasoning = 'Reply:\n```json\n{"action": "open", "url": "https://shop.com/faq"}\n```'
    gateway = Gateway(db_path=tmp_path / "test.db", provider=AnswerInReasoning(reasoning), sleep=no_wait)

    with pytest.raises(EmptyReply):
        gateway.complete("openai/gpt-oss-120b", HELLO)


def test_a_database_from_before_the_rescue_still_works_and_keeps_its_answers(tmp_path: Path) -> None:
    db_path = tmp_path / "old.db"
    old = Gateway(db_path=db_path, provider=FakeProvider(), sleep=no_wait)
    old.complete(MODEL, HELLO)
    with closing(sqlite3.connect(db_path)) as db, db:  # Back to the tables' shape before 30 Nov.
        db.execute("ALTER TABLE llm_cache DROP COLUMN from_reasoning")
        db.execute("ALTER TABLE llm_calls DROP COLUMN from_reasoning")

    provider = FakeProvider()
    result = Gateway(db_path=db_path, provider=provider, sleep=no_wait).complete(MODEL, HELLO)

    assert result.cached is True and result.from_reasoning is False
    assert provider.calls == 0
